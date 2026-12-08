import datetime as dt

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied, validation_error
from apps.notifications.services import notify
from apps.organizations.models import Department, Organization

from .models import CalendarEvent, EventParticipant, EventVisibility


def can_edit_event(user, event):
    ctx = get_access_context(user)
    return event.organizer_id == user.pk or (
        event.department_id is not None and event.department_id in ctx.managed
    )


def to_local_midnight(day, org=None):
    org = org or Organization.objects.get_solo()
    return dt.datetime.combine(day, dt.time.min, tzinfo=org.tz).astimezone(dt.UTC)


def resolve_times(data):
    """Возвращает (start_at, end_at, all_day) в UTC. Для all_day значения - даты YYYY-MM-DD."""
    all_day = data.get("all_day", False)
    org = Organization.objects.get_solo()
    errors = {}

    def conv(key):
        v = data.get(key)
        if v is None:
            return None
        if all_day:
            if isinstance(v, dt.datetime):
                v = v.astimezone(org.tz).date()
            return to_local_midnight(v, org)
        if isinstance(v, dt.date) and not isinstance(v, dt.datetime):
            errors[key] = ["Для события не на весь день нужно время."]
            return None
        return v

    start, end = conv("start_at"), conv("end_at")
    if errors:
        raise validation_error(errors)
    if start is None or end is None:
        raise validation_error(
            {
                k: ["Обязательное поле."]
                for k in ("start_at", "end_at")
                if (start if k == "start_at" else end) is None
            }
            or errors
        )
    if errors:
        raise validation_error(errors)
    if all_day and end <= start:
        raise validation_error(
            {"end_at": ["Для события на весь день конец должен быть позже начала (эксклюзивно)."]}
        )
    if end < start:
        raise validation_error({"end_at": ["Конец не может быть раньше начала."]})
    return start, end, all_day


def check_visibility_rules(actor, visibility, department_id):
    ctx = get_access_context(actor)
    if visibility == EventVisibility.ORGANIZATION and not ctx.has_perm("calendar.org_events"):
        raise permission_denied("Нет права создавать события для всей организации.")
    if visibility == EventVisibility.DEPARTMENT:
        if not department_id:
            raise validation_error({"department_id": ["Для видимости «отдел» нужен отдел."]})
        if department_id != ctx.department_id and department_id not in ctx.managed:
            raise permission_denied("Нельзя создавать события для чужого отдела.")


def _participants(ids):
    ids = list(dict.fromkeys(ids or []))
    users = {u.pk: u for u in User.objects.filter(pk__in=ids, is_active=True)}
    errors = {
        f"participant_ids.{i}": ["Пользователь не найден или неактивен."]
        for i, p in enumerate(ids)
        if p not in users
    }
    if errors:
        raise validation_error(errors)
    return [users[i] for i in ids]


def _department(department_id):
    if not department_id:
        return None
    d = Department.objects.filter(pk=department_id).first()
    if d is None:
        raise validation_error({"department_id": ["Отдел не найден."]})
    return d


def create_event(actor, data):
    visibility = data.get("visibility") or EventVisibility.PARTICIPANTS
    check_visibility_rules(actor, visibility, data.get("department_id"))
    department = _department(data.get("department_id"))
    start, end, all_day = resolve_times(data)
    participants = _participants(data.get("participant_ids"))
    with transaction.atomic():
        ev = CalendarEvent.objects.create(
            title=data["title"],
            description=data.get("description") or "",
            event_type=data.get("event_type") or "meeting",
            start_at=start,
            end_at=end,
            all_day=all_day,
            location=data.get("location") or "",
            organizer=actor,
            department=department,
            visibility=visibility,
            remind_minutes_before=data.get("remind_minutes_before", 30),
        )
        EventParticipant.objects.bulk_create([EventParticipant(event=ev, user=u) for u in participants])
        _invite(ev, participants, actor)
    return ev


def _invite(ev, users, actor):
    notify(
        users,
        "event_invited",
        f"Приглашение: {ev.title}",
        f"{actor.full_name} приглашает вас на событие",
        {"event_id": str(ev.pk), "start_at": ev.start_at.strftime("%Y-%m-%dT%H:%M:%SZ")},
        actor=actor,
    )


def update_event(actor, event_id, data):
    with transaction.atomic():
        ev = CalendarEvent.objects.select_for_update(of=("self",)).filter(pk=event_id).first()
        if ev is None:
            raise not_found()
        if not can_edit_event(actor, ev):
            raise permission_denied()
        visibility = data.get("visibility", ev.visibility)
        dept_id = data["department_id"] if "department_id" in data else ev.department_id
        if "visibility" in data or "department_id" in data:
            check_visibility_rules(actor, visibility, dept_id)
        if "department_id" in data:
            ev.department = _department(data["department_id"])
        ev.visibility = visibility
        for f in ("title", "description", "event_type", "location", "remind_minutes_before"):
            if f in data:
                setattr(ev, f, data[f] if data[f] is not None or f == "remind_minutes_before" else "")
        if any(k in data for k in ("start_at", "end_at", "all_day")):
            start, end, all_day = resolve_times(_times_input(ev, data))
            ev.start_at, ev.end_at, ev.all_day = start, end, all_day
        ev.save()
        if "participant_ids" in data:
            users = _participants(data["participant_ids"])
            existing = set(ev.participants.values_list("user_id", flat=True))
            wanted = {u.pk for u in users}
            ev.participants.exclude(user_id__in=wanted).delete()
            new_users = [u for u in users if u.pk not in existing]
            EventParticipant.objects.bulk_create([EventParticipant(event=ev, user=u) for u in new_users])
            _invite(ev, new_users, actor)
    return ev


def _times_input(ev, data):
    """Собирает вход для resolve_times из текущих значений события и переданных полей."""
    org = Organization.objects.get_solo()
    all_day = data.get("all_day", ev.all_day)
    out = {"all_day": all_day}
    for key, cur in (("start_at", ev.start_at), ("end_at", ev.end_at)):
        if key in data:
            out[key] = data[key]
        else:
            out[key] = cur.astimezone(org.tz).date() if all_day else cur
    return out


def delete_event(actor, event_id):
    with transaction.atomic():
        ev = CalendarEvent.objects.select_for_update(of=("self",)).filter(pk=event_id).first()
        if ev is None:
            raise not_found()
        if not can_edit_event(actor, ev):
            raise permission_denied()
        ev.soft_delete(actor)


__all__ = ["timezone"]
