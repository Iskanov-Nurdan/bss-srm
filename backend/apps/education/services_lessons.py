"""Расписание и занятия: правила, генерация, проведение, замена, отмена, перенос."""

import datetime as dt

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.notifications.services import notify
from apps.organizations.models import Holiday, Organization

from .access import is_manager, require_in_branch
from .models import (
    Group,
    GroupStatus,
    Lesson,
    LessonSchedule,
    LessonStatus,
    Room,
    Teacher,
)
from .services_people import _soft_delete

TEACHER_EDIT_WINDOW = dt.timedelta(hours=48)
MAX_GENERATE_DAYS = 366
BUSY = {"teacher": "teacher_busy", "room": "room_busy", "group": "group_busy"}
BUSY_TEXT = {
    "teacher": "У преподавателя в это время другое занятие.",
    "room": "Аудитория в это время занята.",
    "group": "У группы в это время другое занятие.",
}
LIVE = [LessonStatus.PLANNED, LessonStatus.HELD]


# ------------------------------------------------------------------ общее
def _group(group_id):
    group = Group.objects.select_related("branch", "course").filter(pk=group_id).first() if group_id else None
    if group is None:
        raise validation_error({"group_id": ["Группа не найдена."]})
    return group


def _open_group(group):
    if group.status not in (GroupStatus.PLANNED, GroupStatus.ACTIVE):
        raise conflict("Группа закрыта: расписание менять нельзя.", code="group_closed")


def _room(room_id, group):
    if room_id is None:
        return None
    room = Room.objects.filter(pk=room_id, is_active=True).first()
    if room is None:
        raise validation_error({"room_id": ["Аудитория не найдена или неактивна."]})
    if room.branch_id != group.branch_id:
        raise validation_error({"room_id": ["Аудитория относится к другому филиалу."]})
    return room


def _teacher(teacher_id, required=True):
    if teacher_id is None:
        if required:
            raise validation_error({"teacher_id": ["Укажите преподавателя."]})
        return None
    teacher = Teacher.objects.filter(pk=teacher_id, is_active=True).select_related("person").first()
    if teacher is None:
        raise validation_error({"teacher_id": ["Преподаватель не найден или неактивен."]})
    return teacher


def _conflict(kind):
    return conflict(BUSY_TEXT[kind], code=BUSY[kind])


# ------------------------------------------------------------------ правила расписания
def _overlapping_schedules(sched_fields, exclude=None):
    """Другие правила, пересекающиеся по дню недели, времени и сроку действия."""
    qs = LessonSchedule.objects.filter(
        weekday=sched_fields["weekday"],
        start_time__lt=sched_fields["end_time"],
        end_time__gt=sched_fields["start_time"],
    )
    far = sched_fields["valid_to"]
    if far is not None:
        qs = qs.filter(valid_from__lte=far)
    qs = qs.exclude(valid_to__lt=sched_fields["valid_from"])  # NULL valid_to - бессрочное
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs


def _check_schedule_conflicts(group, fields, exclude=None):
    others = _overlapping_schedules(fields, exclude)
    if others.filter(group=group).exists():
        raise _conflict("group")
    if fields["teacher"] is not None and others.filter(teacher=fields["teacher"]).exists():
        raise _conflict("teacher")
    if fields["room"] is not None and others.filter(room=fields["room"]).exists():
        raise _conflict("room")


def _schedule_fields(group, data, instance=None):
    def pick(name, default=None):
        return data[name] if name in data else (getattr(instance, name) if instance else default)

    fields = {
        "weekday": pick("weekday"),
        "start_time": pick("start_time"),
        "end_time": pick("end_time"),
        "valid_from": pick("valid_from") or group.start_date or timezone.localdate(),
        "valid_to": pick("valid_to") if ("valid_to" in data or instance) else group.end_date,
    }
    if fields["end_time"] <= fields["start_time"]:
        raise validation_error({"end_time": ["Окончание должно быть позже начала."]})
    if fields["valid_to"] is not None and fields["valid_to"] < fields["valid_from"]:
        raise validation_error({"valid_to": ["Окончание срока раньше начала."]})
    fields["room"] = _room(
        data["room_id"] if "room_id" in data else (instance.room_id if instance else None), group
    )
    teacher_id = data["teacher_id"] if "teacher_id" in data else (instance.teacher_id if instance else None)
    fields["teacher"] = _teacher(teacher_id)
    return fields


@transaction.atomic
def create_schedule(actor, data):
    group = _group(data.get("group_id"))
    group = Group.objects.select_for_update().select_related("branch").get(pk=group.pk)
    require_in_branch(actor, "education.schedules.create", group.branch_id)
    _open_group(group)
    fields = _schedule_fields(group, data)
    _check_schedule_conflicts(group, fields)
    schedule = LessonSchedule.objects.create(group=group, created_by=actor, **fields)
    audit.log(
        "lesson_schedule.created", schedule, actor, {"group": str(group.pk), "weekday": fields["weekday"]}
    )
    return schedule


@transaction.atomic
def update_schedule(actor, schedule, data):
    schedule = LessonSchedule.objects.select_for_update().select_related("group__branch").get(pk=schedule.pk)
    group = Group.objects.select_for_update().select_related("branch").get(pk=schedule.group_id)
    require_in_branch(actor, "education.schedules.update", group.branch_id)
    _open_group(group)
    fields = _schedule_fields(group, data, schedule)
    _check_schedule_conflicts(group, fields, exclude=schedule)
    changes = {}
    for name, value in fields.items():
        current = getattr(schedule, name)
        if current != value:
            changes[name] = [str(getattr(current, "pk", current)), str(getattr(value, "pk", value))]
            setattr(schedule, name, value)
    if changes:
        schedule.save()
        audit.log("lesson_schedule.updated", schedule, actor, changes)
    return schedule


@transaction.atomic
def archive_schedule(actor, schedule):
    schedule = LessonSchedule.objects.select_for_update().select_related("group").get(pk=schedule.pk)
    require_in_branch(actor, "education.schedules.archive", schedule.group.branch_id)
    _soft_delete(schedule, actor)
    audit.log("lesson_schedule.archived", schedule, actor, {})


# ------------------------------------------------------------------ сохранение занятия с защитой БД
def _check_free(starts_at, ends_at, *, teacher, room, group, exclude=None):
    """Дружелюбная проверка до записи; от гонок защищают ограничения исключения в БД."""
    qs = Lesson.objects.filter(status__in=LIVE, starts_at__lt=ends_at, ends_at__gt=starts_at)
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    if qs.filter(teacher=teacher).exists():
        raise _conflict("teacher")
    if room is not None and qs.filter(room=room).exists():
        raise _conflict("room")
    if qs.filter(group=group).exists():
        raise _conflict("group")


def _save_lesson(lesson, **create_fields):
    """Создаёт или сохраняет занятие; нарушение ограничений БД превращается в 409."""
    try:
        with transaction.atomic():
            lesson.save()
    except IntegrityError as exc:
        text = str(exc)
        for kind in BUSY:
            if f"lesson_{kind}_no_overlap" in text:
                raise _conflict(kind) from exc
        if "uniq_lesson_schedule_start" in text:
            raise conflict("Занятие по этому правилу на это время уже есть.", code="lesson_exists") from exc
        raise
    return lesson


def _local_dt(date, time, tz):
    return dt.datetime.combine(date, time, tzinfo=tz)


# ------------------------------------------------------------------ генерация
def _holidays(date_from, date_to):
    org = Organization.objects.get_solo()
    return set(
        Holiday.objects.filter(organization=org, date__range=(date_from, date_to)).values_list(
            "date", flat=True
        )
    )


@transaction.atomic
def generate_lessons(actor, group, date_from=None, date_to=None):
    """Создаёт запланированные занятия по правилам группы. Повторный запуск идемпотентен и не трогает
    существующие занятия (проведённые, отменённые, перенесённые): новые появляются только на свободные даты."""
    group = Group.objects.select_for_update().select_related("branch").get(pk=group.pk)
    require_in_branch(actor, "education.schedules.create", group.branch_id)
    _open_group(group)
    start = date_from or max(timezone.localdate(), group.start_date or dt.date.min)
    end = date_to or group.end_date
    if end is None:
        raise validation_error({"date_to": ["Укажите дату окончания: у группы её нет."]})
    if end < start:
        raise validation_error({"date_to": ["Окончание раньше начала."]})
    if (end - start).days > MAX_GENERATE_DAYS:
        raise validation_error({"date_to": [f"Период не больше {MAX_GENERATE_DAYS} дней."]})
    if group.start_date:
        start = max(start, group.start_date)
    if group.end_date:
        end = min(end, group.end_date)
    tz = group.branch.tz
    holidays = _holidays(start, end)
    schedules = list(LessonSchedule.objects.filter(group=group).select_related("teacher", "room"))
    existing = set(Lesson.objects.filter(schedule__in=schedules).values_list("schedule_id", "starts_at"))
    created, skipped_holidays, conflicts = 0, 0, []
    day = start
    while day <= end:
        for sch in schedules:
            if sch.weekday != day.weekday() or day < sch.valid_from or (sch.valid_to and day > sch.valid_to):
                continue
            if day in holidays:
                skipped_holidays += 1
                continue
            starts_at = _local_dt(day, sch.start_time, tz)
            if (sch.pk, starts_at) in existing:
                continue
            if sch.teacher is None or not sch.teacher.is_active:
                conflicts.append({"date": day, "schedule_id": sch.pk, "code": "teacher_required"})
                continue
            lesson = Lesson(
                group=group,
                schedule=sch,
                starts_at=starts_at,
                ends_at=_local_dt(day, sch.end_time, tz),
                room=sch.room if sch.room and sch.room.is_active else None,
                teacher=sch.teacher,
                created_by=actor,
            )
            try:
                _check_free(
                    lesson.starts_at, lesson.ends_at, teacher=lesson.teacher, room=lesson.room, group=group
                )
                _save_lesson(lesson)
                created += 1
            except Exception as exc:  # noqa: BLE001 - конфликт даты не должен срывать остальные занятия
                code = getattr(exc, "code", None)
                if code not in BUSY.values() and code != "lesson_exists":
                    raise
                conflicts.append({"date": day, "schedule_id": sch.pk, "code": code})
        day += dt.timedelta(days=1)
    result = {
        "created": created,
        "skipped_holidays": skipped_holidays,
        "conflicts": conflicts,
        "date_from": start,
        "date_to": end,
    }
    audit.log("lesson.generated", group, actor, {"created": created, "conflicts": len(conflicts)})
    return result


# ------------------------------------------------------------------ права на занятие
def _is_own(actor, lesson):
    return lesson.teacher.employee_id is not None and lesson.teacher.employee_id == actor.pk


def authorize_lesson(actor, lesson, *, manager_only=False):
    """Менеджер филиала - всегда; преподаватель занятия - в течение 48 ч после окончания (ASSUMPTION)."""
    if is_manager(actor, lesson.group.branch_id):
        return
    if manager_only or not _is_own(actor, lesson):
        raise permission_denied()
    if timezone.now() > lesson.ends_at + TEACHER_EDIT_WINDOW:
        raise permission_denied(
            "Срок правки занятия преподавателем (48 часов) истёк: обратитесь к менеджеру."
        )


def _lock(lesson):
    return (
        Lesson.objects.select_for_update(of=("self",))  # nullable-связи не блокируются
        .select_related("group__branch", "group__curator", "teacher__employee")
        .get(pk=lesson.pk)
    )


def _staff_recipients(lesson, extra=()):
    users = [lesson.teacher.employee, lesson.group.curator, *extra]
    return [u for u in users if u is not None]


# ------------------------------------------------------------------ занятия
@transaction.atomic
def create_lesson(actor, data):
    group = _group(data.get("group_id"))
    group = Group.objects.select_for_update().select_related("branch").get(pk=group.pk)
    require_in_branch(actor, "education.lessons.create", group.branch_id)
    _open_group(group)
    starts_at, ends_at = data["starts_at"], data["ends_at"]
    if ends_at <= starts_at:
        raise validation_error({"ends_at": ["Окончание должно быть позже начала."]})
    teacher, room = _teacher(data.get("teacher_id")), _room(data.get("room_id"), group)
    _check_free(starts_at, ends_at, teacher=teacher, room=room, group=group)
    lesson = _save_lesson(
        Lesson(
            group=group,
            starts_at=starts_at,
            ends_at=ends_at,
            room=room,
            teacher=teacher,
            topic=data.get("topic") or "",
            created_by=actor,
        )
    )
    audit.log("lesson.created", lesson, actor, {"group": str(group.pk), "starts_at": starts_at})
    return lesson


@transaction.atomic
def update_lesson(actor, lesson, data):
    """Тема (преподаватель занятия или менеджер); аудитория и замена преподавателя - менеджер."""
    lesson = _lock(lesson)
    authorize_lesson(actor, lesson, manager_only=bool(set(data) & {"room_id", "teacher_id"}))
    if lesson.status in (LessonStatus.CANCELLED, LessonStatus.RESCHEDULED):
        raise conflict("Занятие отменено или перенесено, изменять его нельзя.", code="invalid_state")
    changes = {}
    if "topic" in data and (data["topic"] or "") != lesson.topic:
        changes["topic"] = [lesson.topic, data["topic"] or ""]
        lesson.topic = data["topic"] or ""
    substituted_from = None
    if lesson.status == LessonStatus.PLANNED:
        room, teacher = lesson.room, lesson.teacher
        if "room_id" in data:
            room = _room(data["room_id"], lesson.group)
            if room != lesson.room:
                changes["room_id"] = [str(lesson.room_id), str(room.pk if room else None)]
        if "teacher_id" in data:
            teacher = _teacher(data["teacher_id"])
            if teacher.pk != lesson.teacher_id:
                original = lesson.substitute_for or lesson.teacher
                substituted_from = lesson.teacher
                lesson.substitute_for = None if teacher.pk == original.pk else original
                changes["teacher_id"] = [str(lesson.teacher_id), str(teacher.pk)]
        if room != lesson.room or teacher != lesson.teacher:
            _check_free(
                lesson.starts_at,
                lesson.ends_at,
                teacher=teacher,
                room=room,
                group=lesson.group,
                exclude=lesson,
            )
            lesson.room, lesson.teacher = room, teacher
    elif set(data) & {"room_id", "teacher_id"}:
        raise conflict("Проведённое занятие: менять можно только тему.", code="invalid_state")
    if changes:
        _save_lesson(lesson)
        action = "lesson.substituted" if substituted_from else "lesson.updated"
        audit.log(action, lesson, actor, changes)
        if substituted_from:
            lesson = _lock(lesson)
            notify(
                [u for u in (lesson.teacher.employee, substituted_from.employee) if u],
                "lesson_substituted",
                "Замена преподавателя",
                f"Занятие группы «{lesson.group.name}» {_when(lesson)}: преподаватель {lesson.teacher.person}.",
                payload={"lesson_id": str(lesson.pk), "group_id": str(lesson.group_id)},
                dedup_key=f"lesson_substituted:{lesson.pk}:{lesson.teacher_id}",
                actor=actor,
            )
    return lesson


def _when(lesson):
    return lesson.starts_at.astimezone(lesson.group.branch.tz).strftime("%d.%m.%Y %H:%M")


@transaction.atomic
def hold_lesson(actor, lesson, topic=None):
    lesson = _lock(lesson)
    authorize_lesson(actor, lesson)
    if lesson.status != LessonStatus.PLANNED:
        raise conflict("Провести можно только запланированное занятие.", code="invalid_state")
    if lesson.starts_at > timezone.now():
        raise conflict("Занятие ещё не началось: проведённым его отметить нельзя.", code="invalid_state")
    topic = (topic if topic is not None else lesson.topic).strip()
    if not topic:
        raise validation_error({"topic": ["Укажите тему занятия."]})
    lesson.topic, lesson.status = topic, LessonStatus.HELD
    lesson.held_at, lesson.held_by = timezone.now(), actor
    lesson.save(update_fields=["topic", "status", "held_at", "held_by", "updated_at"])
    audit.log("lesson.held", lesson, actor, {"topic": topic})
    return lesson


@transaction.atomic
def cancel_lesson(actor, lesson, reason):
    lesson = _lock(lesson)
    authorize_lesson(actor, lesson)
    if lesson.status != LessonStatus.PLANNED:
        raise conflict("Отменить можно только запланированное занятие.", code="invalid_state")
    lesson.status, lesson.cancel_reason = LessonStatus.CANCELLED, reason
    lesson.save(update_fields=["status", "cancel_reason", "updated_at"])
    audit.log("lesson.cancelled", lesson, actor, {"reason": reason})
    notify(
        _staff_recipients(lesson),
        "lesson_cancelled",
        "Занятие отменено",
        f"Группа «{lesson.group.name}», {_when(lesson)}. Причина: {reason}",
        payload={"lesson_id": str(lesson.pk), "group_id": str(lesson.group_id)},
        dedup_key=f"lesson_cancelled:{lesson.pk}",
        actor=actor,
    )
    return lesson


@transaction.atomic
def reschedule_lesson(actor, lesson, data):
    """Старое занятие получает статус «перенесено», на новое время создаётся новое (rescheduled_from)."""
    lesson = _lock(lesson)
    authorize_lesson(actor, lesson)
    if lesson.status != LessonStatus.PLANNED:
        raise conflict("Перенести можно только запланированное занятие.", code="invalid_state")
    starts_at, ends_at = data["starts_at"], data["ends_at"]
    if ends_at <= starts_at:
        raise validation_error({"ends_at": ["Окончание должно быть позже начала."]})
    room = _room(data["room_id"], lesson.group) if "room_id" in data else lesson.room
    if "teacher_id" in data:
        if not is_manager(actor, lesson.group.branch_id):
            raise permission_denied()
        teacher = _teacher(data["teacher_id"])
    else:
        teacher = lesson.teacher
    lesson.status, lesson.cancel_reason = LessonStatus.RESCHEDULED, data.get("reason") or ""
    lesson.save(update_fields=["status", "cancel_reason", "updated_at"])  # освобождает старый слот
    _check_free(starts_at, ends_at, teacher=teacher, room=room, group=lesson.group)
    new = _save_lesson(
        Lesson(
            group=lesson.group,
            starts_at=starts_at,
            ends_at=ends_at,
            room=room,
            teacher=teacher,
            topic=lesson.topic,
            rescheduled_from=lesson,
            created_by=actor,
        )
    )
    audit.log("lesson.rescheduled", lesson, actor, {"to": str(new.pk), "starts_at": starts_at})
    new = _lock(new)
    notify(
        _staff_recipients(new, extra=[lesson.teacher.employee]),
        "lesson_rescheduled",
        "Занятие перенесено",
        f"Группа «{new.group.name}»: с {_when(lesson)} на {_when(new)}.",
        payload={"lesson_id": str(new.pk), "from_lesson_id": str(lesson.pk), "group_id": str(new.group_id)},
        dedup_key=f"lesson_rescheduled:{lesson.pk}",
        actor=actor,
    )
    return new


@transaction.atomic
def archive_lesson(actor, lesson):
    lesson = _lock(lesson)
    require_in_branch(actor, "education.lessons.archive", lesson.group.branch_id)
    if lesson.status != LessonStatus.PLANNED or lesson.attendance.exists():
        raise conflict("Архивировать можно только запланированное занятие без отметок.", code="invalid_state")
    _soft_delete(lesson, actor)
    audit.log("lesson.archived", lesson, actor, {})
