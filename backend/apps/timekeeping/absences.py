"""Заявки на отсутствие и остатки отпуска (WORKFORCE §3.7).

Одобренная заявка ставит статус дня табеля (отпуск, больничный, отгул, без содержания, командировка)
за весь период; табель пересчитывается в той же транзакции. Отпуск считается в календарных днях
без праздников и списывается с остатка года, в котором начинается.
"""

import datetime as dt

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.notifications.services import notify
from apps.organizations.models import Holiday

from .access import can_manage_user, require_manage
from .models import ABSENCE_OPEN, AbsenceKind, AbsenceRequest, RequestStatus, VacationBalance
from .services import _lock_user, approvers_for, ensure_open, local_date, recompute_day

PERM = "absences.approve"
DEFAULT_VACATION_DAYS = 28
MAX_ABSENCE_DAYS = 120
MAX_AHEAD_DAYS = 366

KIND_LABEL = {
    AbsenceKind.VACATION: "Отпуск",
    AbsenceKind.SICK: "Больничный",
    AbsenceKind.DAY_OFF: "Отгул",
    AbsenceKind.UNPAID: "Отпуск без содержания",
    AbsenceKind.TRIP: "Командировка",
}


def _dates(start, end):
    d = start
    while d <= end:
        yield d
        d += dt.timedelta(days=1)


def count_days(kind, start, end):
    """Календарные дни; для отпуска праздничные дни не считаются."""
    total = (end - start).days + 1
    if kind == AbsenceKind.VACATION:
        total -= Holiday.objects.filter(date__gte=start, date__lte=end).count()
    return max(0, total)


def _period(r):
    if r.start_date == r.end_date:
        return f"{r.start_date:%d.%m.%Y}"
    return f"{r.start_date:%d.%m.%Y} – {r.end_date:%d.%m.%Y}"


def _recompute_range(user, start, end):
    for d in _dates(start, end):
        recompute_day(user, d)


# ---------------------------------------------------------------- остаток отпуска
def balance(user, year):
    row = VacationBalance.objects.filter(user=user, year=year).first()
    entitled = row.entitled_days if row else DEFAULT_VACATION_DAYS
    qs = AbsenceRequest.objects.filter(user=user, kind=AbsenceKind.VACATION, start_date__year=year)
    used = qs.filter(status=RequestStatus.APPROVED).aggregate(s=Sum("days"))["s"] or 0
    pending = qs.filter(status=RequestStatus.PENDING).aggregate(s=Sum("days"))["s"] or 0
    return {
        "year": year,
        "entitled_days": entitled,
        "is_default": row is None,
        "used_days": used,
        "pending_days": pending,
        "remaining_days": entitled - used,
    }


def balances(users, year):
    """Остатки для списка сотрудников за два запроса к заявкам."""
    users = list(users)
    ids = [u.pk for u in users]
    rows = dict(
        VacationBalance.objects.filter(user_id__in=ids, year=year).values_list("user_id", "entitled_days")
    )
    agg = {}
    for uid, status, days in (
        AbsenceRequest.objects.filter(
            user_id__in=ids, kind=AbsenceKind.VACATION, start_date__year=year, status__in=ABSENCE_OPEN
        )
        .order_by()
        .values("user_id", "status")
        .annotate(s=Sum("days"))
        .values_list("user_id", "status", "s")
    ):
        agg[(uid, status)] = days
    out = []
    for u in users:
        entitled = rows.get(u.pk, DEFAULT_VACATION_DAYS)
        used = agg.get((u.pk, RequestStatus.APPROVED), 0)
        out.append(
            {
                "user": u,
                "year": year,
                "entitled_days": entitled,
                "is_default": u.pk not in rows,
                "used_days": used,
                "pending_days": agg.get((u.pk, RequestStatus.PENDING), 0),
                "remaining_days": entitled - used,
            }
        )
    return out


@transaction.atomic
def set_entitlement(actor, target, year, entitled_days):
    require_manage(actor, target, PERM, allow_self=False)
    row = VacationBalance.objects.select_for_update().filter(user=target, year=year).first()
    old = row.entitled_days if row else DEFAULT_VACATION_DAYS
    if row is None:
        row = VacationBalance(user=target, year=year)
    row.entitled_days = entitled_days
    row.updated_by = actor
    row.save()
    if old != entitled_days:
        audit.log(
            "absence.balance_updated",
            None,
            actor,
            {"year": year, "entitled_days": [old, entitled_days]},
            target_user=target,
            object_type="absence",
            object_id=str(row.pk),
            object_repr=f"{target.email} {year}",
        )
    return balance(target, year)


# ---------------------------------------------------------------- заявки
def _validate(user, kind, start, end, *, exclude_pk=None):
    if end < start:
        raise validation_error({"end_date": ["Дата окончания раньше начала."]})
    if (end - start).days + 1 > MAX_ABSENCE_DAYS:
        raise validation_error({"end_date": [f"Не больше {MAX_ABSENCE_DAYS} дней в одной заявке."]})
    if start > local_date(timezone.now()) + dt.timedelta(days=MAX_AHEAD_DAYS):
        raise validation_error({"start_date": ["Не дальше чем на год вперёд."]})
    ensure_open(*_month_days(start, end))
    days = count_days(kind, start, end)
    if days == 0:
        raise validation_error({"end_date": ["В периоде только праздничные дни."]})
    overlap = AbsenceRequest.objects.filter(
        user=user, status__in=ABSENCE_OPEN, start_date__lte=end, end_date__gte=start
    )
    if exclude_pk:
        overlap = overlap.exclude(pk=exclude_pk)
    other = overlap.first()
    if other is not None:
        raise conflict(
            f"На эти даты уже есть заявка: {KIND_LABEL[other.kind].lower()}, {_period(other)}.",
            code="absence_overlap",
        )
    if kind == AbsenceKind.VACATION:
        b = balance(user, start.year)
        pending = b["pending_days"]
        if exclude_pk:
            pending -= (
                AbsenceRequest.objects.filter(
                    pk=exclude_pk, status=RequestStatus.PENDING, kind=kind, start_date__year=start.year
                )
                .values_list("days", flat=True)
                .first()
                or 0
            )
        free = b["remaining_days"] - pending
        if days > free:
            raise validation_error(
                {"end_date": [f"Недостаточно дней отпуска: доступно {max(free, 0)}, в заявке {days}."]}
            )
    return days


def _month_days(start, end):
    """По одной дате на каждый месяц периода - для проверки закрытых месяцев."""
    out, d = [start], start.replace(day=1)
    while True:
        d = (d + dt.timedelta(days=32)).replace(day=1)
        if d > end:
            return out
        out.append(d)


@transaction.atomic
def create_absence(actor, data):
    """Сотрудник подаёт заявку за себя (на согласование). Руководитель с правом absences.approve
    может оформить отсутствие за подчинённого - оно сразу одобрено."""
    target = data.get("user") or actor
    on_behalf = target.pk != actor.pk
    if on_behalf:
        require_manage(actor, target, PERM, allow_self=False)
    _lock_user(target.pk)
    kind, start, end = data["kind"], data["start_date"], data["end_date"]
    days = _validate(target, kind, start, end)
    r = AbsenceRequest.objects.create(
        user=target,
        kind=kind,
        start_date=start,
        end_date=end,
        days=days,
        comment=data.get("comment", "")[:500],
        created_by=actor,
        status=RequestStatus.APPROVED if on_behalf else RequestStatus.PENDING,
        decided_by=actor if on_behalf else None,
        decided_at=timezone.now() if on_behalf else None,
    )
    label = KIND_LABEL[kind]
    if on_behalf:
        audit.log(
            "absence.created",
            None,
            actor,
            {"kind": kind, "start_date": start, "end_date": end, "days": days},
            target_user=target,
            object_type="absence",
            object_id=str(r.pk),
            object_repr=f"{target.email} {_period(r)}",
        )
        _recompute_range(target, start, end)
        notify(
            [target],
            "absence_decided",
            f"Оформлено: {label.lower()}",
            body=f"{_period(r)}, {days} дн. Оформил(а) {actor.full_name}.",
            payload={"absence_id": str(r.pk), "status": r.status},
            dedup_key=f"absence_decided:{r.pk}",
            actor=actor,
        )
    else:
        notify(
            approvers_for(target),
            "absence_requested",
            f"{label}: {target.full_name}",
            body=f"{_period(r)}, {days} дн. {r.comment}".strip(),
            payload={"absence_id": str(r.pk)},
            dedup_key=f"absence_requested:{r.pk}",
            actor=actor,
        )
    return r


def _lock(r):
    return AbsenceRequest.objects.select_for_update(of=("self",)).select_related("user__profile").get(pk=r.pk)


@transaction.atomic
def decide_absence(actor, r, approve, comment=""):
    r = _lock(r)
    require_manage(actor, r.user, PERM, allow_self=False)
    if r.status != RequestStatus.PENDING:
        raise conflict("Заявка уже рассмотрена.", code="invalid_state")
    if approve:
        # за время рассмотрения могли закрыть месяц или исчерпать остаток - проверяем заново
        r.days = _validate(r.user, r.kind, r.start_date, r.end_date, exclude_pk=r.pk)
    if not approve and not comment.strip():
        raise validation_error({"comment": ["Укажите причину отказа."]})
    r.status = RequestStatus.APPROVED if approve else RequestStatus.REJECTED
    r.decided_by = actor
    r.decided_at = timezone.now()
    r.decision_comment = comment[:500]
    r.save()
    audit.log(
        "absence.decided",
        None,
        actor,
        {
            "status": r.status,
            "kind": r.kind,
            "start_date": r.start_date,
            "end_date": r.end_date,
            "comment": comment,
        },
        target_user=r.user,
        object_type="absence",
        object_id=str(r.pk),
        object_repr=f"{r.user.email} {_period(r)}",
    )
    if approve:
        _recompute_range(r.user, r.start_date, r.end_date)
    label = KIND_LABEL[r.kind]
    notify(
        [r.user],
        "absence_decided",
        f"{label}: одобрено" if approve else f"{label}: отказано",
        body=f"{_period(r)}. {comment}".strip(),
        payload={"absence_id": str(r.pk), "status": r.status},
        dedup_key=f"absence_decided:{r.pk}",
        actor=actor,
    )
    return r


def can_cancel(actor, r, *, today=None):
    """Сотрудник отменяет свою заявку на рассмотрении или одобренную, ещё не начавшуюся.
    Руководитель может отменить одобренную заявку подчинённого (в открытом месяце)."""
    if r.status == RequestStatus.PENDING:
        return r.user_id == actor.pk
    if r.status != RequestStatus.APPROVED:
        return False
    today = today or local_date(timezone.now())
    if r.user_id == actor.pk and r.start_date > today:
        return True
    return r.user_id != actor.pk and can_manage_user(actor, r.user, PERM, allow_self=False)


@transaction.atomic
def cancel_absence(actor, r, comment=""):
    r = _lock(r)
    if not can_cancel(actor, r):
        if r.status not in ABSENCE_OPEN:
            raise conflict("Заявка уже закрыта.", code="invalid_state")
        raise permission_denied("Эту заявку отменить нельзя.")
    was_approved = r.status == RequestStatus.APPROVED
    by_manager = r.user_id != actor.pk
    if by_manager and not comment.strip():
        raise validation_error({"comment": ["Укажите причину отмены."]})
    if was_approved:
        ensure_open(*_month_days(r.start_date, r.end_date))
    r.status = RequestStatus.CANCELLED
    if by_manager:
        r.decided_by = actor
        r.decided_at = timezone.now()
        r.decision_comment = comment[:500]
    r.save()
    if was_approved:
        audit.log(
            "absence.cancelled",
            None,
            actor,
            {"kind": r.kind, "start_date": r.start_date, "end_date": r.end_date, "comment": comment},
            target_user=r.user,
            object_type="absence",
            object_id=str(r.pk),
            object_repr=f"{r.user.email} {_period(r)}",
        )
        _recompute_range(r.user, r.start_date, r.end_date)
        label = KIND_LABEL[r.kind]
        if by_manager:
            recipients = [r.user]
            title = f"{label} отменён(а) руководителем"
        else:
            recipients = approvers_for(r.user)
            title = f"{r.user.full_name} отменил(а): {label.lower()}"
        payload = {"absence_id": str(r.pk), "status": r.status}
        if not by_manager:
            payload["approver"] = True
        notify(
            recipients,
            "absence_cancelled",
            title,
            body=f"{_period(r)}. {comment}".strip(),
            payload=payload,
            dedup_key=f"absence_cancelled:{r.pk}",
            actor=actor,
        )
    return r


def absent_user_ids(day):
    return set(
        AbsenceRequest.objects.filter(
            status=RequestStatus.APPROVED, start_date__lte=day, end_date__gte=day
        ).values_list("user_id", flat=True)
    )


def users_for_approvals(actor):
    from .access import users_in_scope

    if not get_access_context(actor).has_perm(PERM):
        return User.objects.none()
    return users_in_scope(actor, PERM).exclude(pk=actor.pk)
