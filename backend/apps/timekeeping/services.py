"""Бизнес-логика рабочего времени. Все мутации - atomic; табель пересчитывается в той же транзакции."""

import datetime as dt
import hashlib
import secrets

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.notifications.services import department_managers_for_notify, notify
from apps.organizations.models import Holiday, Organization

from . import calc, qr
from .access import require_manage
from .models import (
    ABSENCE_DAY_STATUS,
    SWAP_OPEN,
    AbsenceKind,
    AbsenceRequest,
    AttendanceMark,
    Checkpoint,
    CheckpointKiosk,
    DayStatus,
    MarkKind,
    MarkMethod,
    OvertimeRequest,
    PeriodStatus,
    RequestStatus,
    ScheduleAssignment,
    Shift,
    ShiftSource,
    ShiftStatus,
    ShiftSwap,
    SwapStatus,
    TimesheetDay,
    TimesheetPeriod,
    WorkSchedule,
)

MARK_WINDOW_BEFORE = dt.timedelta(hours=4)
MARK_WINDOW_AFTER = dt.timedelta(hours=8)
DUPLICATE_MARK_SECONDS = 60
MAX_SHIFT = dt.timedelta(hours=24)
MAX_GENERATE_DAYS = 62


# ---------------------------------------------------------------- время и периоды
def org_tz():
    return Organization.objects.get_solo().tz


def user_tz(user):
    """Пояс рабочих суток сотрудника: пояс его филиала, без филиала - пояс организации."""
    profile = getattr(user, "profile", None)
    branch = profile.branch if profile else None
    return branch.tz if branch else org_tz()


def local_date(at, tz=None):
    return at.astimezone(tz or org_tz()).date()


def day_bounds(day, tz=None):
    tz = tz or org_tz()
    start = dt.datetime.combine(day, dt.time(0, 0), tzinfo=tz)
    return start, dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0, 0), tzinfo=tz)


def month_start(day):
    return day.replace(day=1)


def is_period_closed(day):
    return TimesheetPeriod.objects.filter(month=month_start(day), status=PeriodStatus.CLOSED).exists()


def ensure_open(*days):
    for d in {month_start(x) for x in days if x is not None}:
        if TimesheetPeriod.objects.filter(month=d, status=PeriodStatus.CLOSED).exists():
            raise conflict(f"Табель за {d:%m.%Y} закрыт.", code="period_closed")


def _lock_user(user_id):
    return User.staff.select_for_update().get(pk=user_id)


# ---------------------------------------------------------------- точки отметки
@transaction.atomic
def create_checkpoint(actor, data):
    cp = Checkpoint.objects.create(**data)
    audit.log("checkpoint.created", cp, actor, {"name": cp.name, "branch": str(cp.branch_id)})
    return cp


@transaction.atomic
def update_checkpoint(actor, cp, data):
    cp = Checkpoint.objects.select_for_update().get(pk=cp.pk)
    changes = {}
    for k, v in data.items():
        if getattr(cp, k) != v:
            changes[k] = [getattr(cp, k), v]
            setattr(cp, k, v)
    if changes:
        cp.save()
        audit.log("checkpoint.updated", cp, actor, changes)
    return cp


@transaction.atomic
def rotate_checkpoint_secret(actor, cp):
    cp = Checkpoint.objects.select_for_update().get(pk=cp.pk)
    cp.rotate_secret()
    cp.save(update_fields=["qr_secret", "updated_at"])
    audit.log("checkpoint.secret_rotated", cp, actor)
    return cp


# ---------------------------------------------------------------- киоски
KIOSKS_PER_CHECKPOINT = 10
KIOSK_SEEN_EVERY = dt.timedelta(minutes=1)


def _kiosk_hash(key):
    # ключ - 256 случайных бит, поэтому медленный хеш, как для паролей, не нужен
    return hashlib.sha256(key.encode()).hexdigest()


@transaction.atomic
def add_kiosk(actor, cp, name):
    """Возвращает (киоск, ключ). Ключ виден только здесь: в БД остаётся хеш."""
    cp = Checkpoint.objects.select_for_update().get(pk=cp.pk)
    if cp.kiosks.filter(revoked_at__isnull=True).count() >= KIOSKS_PER_CHECKPOINT:
        raise conflict(f"К точке можно подключить не больше {KIOSKS_PER_CHECKPOINT} экранов.")
    key = secrets.token_urlsafe(32)
    kiosk = CheckpointKiosk.objects.create(
        checkpoint=cp, name=name, key_hash=_kiosk_hash(key), created_by=actor
    )
    audit.log("checkpoint.kiosk_added", cp, actor, {"kiosk": str(kiosk.pk), "name": name})
    return kiosk, key


@transaction.atomic
def revoke_kiosk(actor, kiosk):
    kiosk = CheckpointKiosk.objects.select_for_update().get(pk=kiosk.pk)
    if kiosk.revoked_at is None:
        kiosk.revoked_at = timezone.now()
        kiosk.save(update_fields=["revoked_at", "updated_at"])
        audit.log(
            "checkpoint.kiosk_revoked",
            kiosk.checkpoint,
            actor,
            {"kiosk": str(kiosk.pk), "name": kiosk.name},
        )
    return kiosk


def kiosk_by_key(key):
    """Действующий киоск по ключу или None."""
    if not key or len(key) > 100:
        return None
    kiosk = (
        CheckpointKiosk.objects.select_related("checkpoint__branch")
        .filter(key_hash=_kiosk_hash(key), revoked_at__isnull=True)
        .first()
    )
    if kiosk is not None:
        now = timezone.now()
        if kiosk.last_seen_at is None or now - kiosk.last_seen_at > KIOSK_SEEN_EVERY:
            CheckpointKiosk.objects.filter(pk=kiosk.pk).update(last_seen_at=now)
    return kiosk


# ---------------------------------------------------------------- графики
def validate_schedule(data, instance=None):
    kind = data.get("kind", getattr(instance, "kind", None))
    weekdays = data.get("weekdays", getattr(instance, "weekdays", []))
    pattern = data.get("cycle_pattern", getattr(instance, "cycle_pattern", []))
    errors = {}
    if kind == "weekly":
        if not weekdays or any(d < 1 or d > 7 for d in weekdays) or len(set(weekdays)) != len(weekdays):
            errors["weekdays"] = ["Укажите дни недели 1–7 без повторов."]
    elif kind == "cycle":
        if not pattern or len(pattern) > 28 or not any(pattern):
            errors["cycle_pattern"] = ["Цикл: от 1 до 28 дней, хотя бы один рабочий."]
    start = data.get("start_time", getattr(instance, "start_time", None))
    end = data.get("end_time", getattr(instance, "end_time", None))
    if start is not None and end is not None and start == end:
        errors["end_time"] = ["Начало и конец смены совпадают."]
    if errors:
        raise validation_error(errors)


@transaction.atomic
def create_schedule(actor, data):
    validate_schedule(data)
    if data["kind"] == "weekly":
        data["cycle_pattern"] = []
    else:
        data["weekdays"] = []
    s = WorkSchedule.objects.create(**data)
    audit.log("schedule.created", s, actor, {"name": s.name, "kind": s.kind})
    return s


@transaction.atomic
def update_schedule(actor, s, data):
    s = WorkSchedule.objects.select_for_update().get(pk=s.pk)
    validate_schedule(data, s)
    changes = {}
    for k, v in data.items():
        if getattr(s, k) != v:
            changes[k] = [getattr(s, k), v]
            setattr(s, k, v)
    if changes:
        s.save()
        audit.log("schedule.updated", s, actor, changes)
    return s


@transaction.atomic
def assign_schedule(actor, data):
    user = data["user"]
    require_manage(actor, user, "schedules.manage")
    _lock_user(user.pk)
    v_from, v_to = data["valid_from"], data.get("valid_to")
    if v_to is not None and v_to < v_from:
        raise validation_error({"valid_to": ["Конец периода раньше начала."]})
    if not data["schedule"].is_active:
        raise validation_error({"schedule_id": ["График неактивен."]})
    overlap = ScheduleAssignment.objects.filter(user=user).filter(
        Q(valid_to__isnull=True) | Q(valid_to__gte=v_from)
    )
    if v_to is not None:
        overlap = overlap.filter(valid_from__lte=v_to)
    if overlap.exists():
        raise conflict("У сотрудника уже есть график на этот период.", code="assignment_overlap")
    a = ScheduleAssignment.objects.create(
        user=user,
        schedule=data["schedule"],
        branch=data.get("branch"),
        valid_from=v_from,
        valid_to=v_to,
        cycle_anchor=data.get("cycle_anchor") or v_from,
        created_by=actor,
    )
    audit.log(
        "schedule.assigned",
        a.schedule,
        actor,
        {"user": str(user.pk), "valid_from": v_from, "valid_to": v_to},
        target_user=user,
    )
    return a


@transaction.atomic
def end_assignment(actor, a, valid_to):
    a = (
        ScheduleAssignment.objects.select_for_update(of=("self",))
        .select_related("user", "schedule")
        .get(pk=a.pk)
    )
    require_manage(actor, a.user, "schedules.manage")
    if valid_to is not None and valid_to < a.valid_from:
        # назначение ещё не началось - удаляем целиком
        audit.log("schedule.unassigned", a.schedule, actor, {"user": str(a.user_id)}, target_user=a.user)
        a.delete()
        return None
    a.valid_to = valid_to
    a.save(update_fields=["valid_to", "updated_at"])
    audit.log(
        "schedule.unassigned",
        a.schedule,
        actor,
        {"user": str(a.user_id), "valid_to": valid_to},
        target_user=a.user,
    )
    return a


# ---------------------------------------------------------------- смены
def shift_times(day, start_time, end_time, tz):
    start = dt.datetime.combine(day, start_time, tzinfo=tz)
    end_day = day + dt.timedelta(days=1) if end_time <= start_time else day
    return start, dt.datetime.combine(end_day, end_time, tzinfo=tz)


def _shift_tz(branch):
    return branch.tz if branch is not None else org_tz()


def _validate_shift_times(start_at, end_at):
    if end_at <= start_at:
        raise validation_error({"end_at": ["Конец смены должен быть позже начала."]})
    if end_at - start_at > MAX_SHIFT:
        raise validation_error({"end_at": ["Смена не может быть длиннее 24 часов."]})


def _notify_shift(actor, shift, type_, title):
    notify(
        [shift.user],
        type_,
        title,
        body=f"{shift.date:%d.%m.%Y}, {shift.start_at.astimezone(_shift_tz(shift.branch)):%H:%M}",
        payload={"shift_id": str(shift.pk), "date": shift.date.isoformat()},
        dedup_key=f"{type_}:{shift.pk}:{int(shift.updated_at.timestamp())}",
        actor=actor,
    )


def _save_planned(shift):
    try:
        with transaction.atomic():
            shift.save()
    except IntegrityError:
        raise conflict("У сотрудника уже есть смена в этот день.", code="shift_exists")


@transaction.atomic
def create_shift(actor, data, *, notify_user=True):
    user = data["user"]
    require_manage(actor, user, "schedules.manage")
    ensure_open(data["date"])
    _lock_user(user.pk)
    _validate_shift_times(data["start_at"], data["end_at"])
    shift = Shift(
        user=user,
        branch=data.get("branch"),
        date=data["date"],
        start_at=data["start_at"],
        end_at=data["end_at"],
        break_minutes=data.get("break_minutes", 0),
        grace_minutes=data.get("grace_minutes", 5),
        note=data.get("note", ""),
        source=ShiftSource.MANUAL,
        created_by=actor,
    )
    _save_planned(shift)
    audit.log("shift.created", shift, actor, {"date": shift.date}, target_user=user)
    recompute_day(user, shift.date)
    if notify_user:
        _notify_shift(actor, shift, "shift_assigned", "Вам назначена смена")
    return shift


@transaction.atomic
def update_shift(actor, shift, data, *, notify_user=True):
    shift = Shift.objects.select_for_update(of=("self",)).select_related("user", "branch").get(pk=shift.pk)
    require_manage(actor, shift.user, "schedules.manage")
    if shift.status != ShiftStatus.PLANNED:
        raise conflict("Смена отменена.", code="shift_cancelled")
    old_date = shift.date
    ensure_open(old_date, data.get("date"))
    changes = {}
    for k, v in data.items():
        if getattr(shift, k) != v:
            changes[k] = [getattr(shift, k), v]
            setattr(shift, k, v)
    if not changes:
        return shift
    _validate_shift_times(shift.start_at, shift.end_at)
    _save_planned(shift)
    audit.log("shift.updated", shift, actor, changes, target_user=shift.user)
    recompute_day(shift.user, old_date)
    if shift.date != old_date:
        recompute_day(shift.user, shift.date)
    if notify_user:
        _notify_shift(actor, shift, "shift_changed", "Смена изменена")
    return shift


@transaction.atomic
def cancel_shift(actor, shift, reason=""):
    shift = Shift.objects.select_for_update(of=("self",)).select_related("user", "branch").get(pk=shift.pk)
    require_manage(actor, shift.user, "schedules.manage")
    if shift.status == ShiftStatus.CANCELLED:
        return shift
    ensure_open(shift.date)
    if ShiftSwap.objects.filter(
        Q(requester_shift=shift) | Q(target_shift=shift), status__in=SWAP_OPEN
    ).exists():
        raise conflict("По смене есть открытая заявка на обмен.", code="swap_pending")
    shift.status = ShiftStatus.CANCELLED
    if reason:
        shift.note = reason[:255]
    shift.save()
    audit.log("shift.cancelled", shift, actor, {"reason": reason}, target_user=shift.user)
    recompute_day(shift.user, shift.date)
    _notify_shift(actor, shift, "shift_changed", "Смена отменена")
    return shift


@transaction.atomic
def generate_shifts(actor, start, end, users):
    """Создаёт плановые смены по назначенным графикам. Существующие смены (в т.ч. отменённые) не трогает."""
    if end < start:
        raise validation_error({"end": ["Конец периода раньше начала."]})
    if (end - start).days + 1 > MAX_GENERATE_DAYS:
        raise validation_error({"end": [f"Период не больше {MAX_GENERATE_DAYS} дней."]})
    users = list(users)
    for u in users:
        require_manage(actor, u, "schedules.manage")
    closed = set(
        TimesheetPeriod.objects.filter(
            status=PeriodStatus.CLOSED, month__gte=month_start(start), month__lte=end
        ).values_list("month", flat=True)
    )
    holidays = set(Holiday.objects.filter(date__gte=start, date__lte=end).values_list("date", flat=True))
    assignments = (
        ScheduleAssignment.objects.filter(user__in=users, valid_from__lte=end, schedule__is_active=True)
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=start))
        .select_related("schedule", "branch", "user")
    )
    existing = set(
        Shift.objects.filter(user__in=users, date__gte=start, date__lte=end).values_list("user_id", "date")
    )
    # дни одобренных отсутствий не заполняем сменами
    for uid, a_start, a_end in AbsenceRequest.objects.filter(
        user__in=users, status=RequestStatus.APPROVED, start_date__lte=end, end_date__gte=start
    ).values_list("user_id", "start_date", "end_date"):
        d = max(a_start, start)
        while d <= min(a_end, end):
            existing.add((uid, d))
            d += dt.timedelta(days=1)
    created, skipped = [], 0
    for a in assignments:
        s = a.schedule
        tz = _shift_tz(a.branch)
        day = max(start, a.valid_from)
        last = min(end, a.valid_to) if a.valid_to else end
        while day <= last:
            if s.works_on(day, a.cycle_anchor) and not (s.kind == "weekly" and day in holidays):
                if (a.user_id, day) in existing or month_start(day) in closed:
                    skipped += 1
                else:
                    st, en = shift_times(day, s.start_time, s.end_time, tz)
                    created.append(
                        Shift(
                            user=a.user,
                            branch=a.branch,
                            date=day,
                            start_at=st,
                            end_at=en,
                            break_minutes=s.break_minutes,
                            grace_minutes=s.grace_minutes,
                            source=ShiftSource.SCHEDULE,
                            schedule=s,
                            created_by=actor,
                        )
                    )
                    existing.add((a.user_id, day))
            day += dt.timedelta(days=1)
    Shift.objects.bulk_create(created)
    audit.log(
        "shift.generated",
        None,
        actor,
        {"start": start, "end": end, "created": len(created), "skipped": skipped, "users": len(users)},
        object_type="shift",
    )
    today = local_date(timezone.now())
    for sh in created:
        if sh.date <= today:
            recompute_day(sh.user, sh.date)
    return {"created": len(created), "skipped": skipped}


# ---------------------------------------------------------------- отметки и табель
def _candidate_shifts(user, day):
    return list(
        Shift.objects.filter(
            user=user,
            status=ShiftStatus.PLANNED,
            date__gte=day - dt.timedelta(days=1),
            date__lte=day + dt.timedelta(days=1),
        )
    )


def _distance(shift, at):
    if shift.start_at <= at <= shift.end_at:
        return dt.timedelta(0)
    return shift.start_at - at if at < shift.start_at else at - shift.end_at


def workday_for(at, shifts, tz):
    """Рабочие сутки отметки: смена, в окно которой она попала (ближайшая), иначе календарная дата."""
    best = None
    for s in shifts:
        if s.start_at - MARK_WINDOW_BEFORE <= at <= s.end_at + MARK_WINDOW_AFTER:
            if best is None or _distance(s, at) < _distance(best, at):
                best = s
    return (best.date, best) if best else (local_date(at, tz), None)


def recompute_day(user, day, *, now=None):
    """Пересчитывает строку табеля. Ручные корректировки (is_adjusted) не перезаписывает."""
    tz = user_tz(user)
    now = now or timezone.now()
    shifts = _candidate_shifts(user, day)
    shift = next((s for s in shifts if s.date == day), None)
    lo, _ = day_bounds(day - dt.timedelta(days=1), tz)
    _, hi = day_bounds(day + dt.timedelta(days=1), tz)
    marks = [
        m
        for m in AttendanceMark.objects.filter(user=user, at__gte=lo, at__lt=hi)
        if workday_for(m.at, shifts, tz)[0] == day
    ]
    overtime = (
        OvertimeRequest.objects.filter(user=user, date=day, status=RequestStatus.APPROVED).aggregate(
            s=Sum("minutes")
        )["s"]
        or 0
    )
    is_holiday = Holiday.objects.filter(date=day).exists()
    res = calc.compute_day(
        shift=calc.ShiftIn(shift.start_at, shift.end_at, shift.break_minutes, shift.grace_minutes)
        if shift
        else None,
        marks=[calc.MarkIn(m.kind, m.at) for m in marks],
        now=now,
        is_holiday=is_holiday,
        approved_overtime=overtime,
    )
    # одобренное отсутствие задаёт статус дня; праздник внутри отпуска остаётся праздником
    absence = (
        AbsenceRequest.objects.filter(
            user=user, status=RequestStatus.APPROVED, start_date__lte=day, end_date__gte=day
        )
        .only("kind")
        .first()
    )
    if absence is not None and not (absence.kind == AbsenceKind.VACATION and is_holiday):
        res.status = ABSENCE_DAY_STATUS[absence.kind]
    row = TimesheetDay.objects.select_for_update().filter(user=user, date=day).first()
    if row is not None and row.is_adjusted:
        if row.overtime_minutes != overtime:
            row.overtime_minutes = overtime
            row.save(update_fields=["overtime_minutes", "updated_at"])
        return row
    values = {
        "shift": shift,
        "status": res.status,
        "planned_minutes": res.planned_minutes,
        "worked_minutes": res.worked_minutes,
        "late_minutes": res.late_minutes,
        "early_leave_minutes": res.early_leave_minutes,
        "overtime_minutes": res.overtime_minutes,
        "actual_overtime_minutes": res.actual_overtime_minutes,
        "first_in": res.first_in,
        "last_out": res.last_out,
    }
    if row is None:
        if res.status == DayStatus.DAY_OFF and not marks and shift is None and absence is None:
            return None  # пустой выходной не храним
        return TimesheetDay.objects.create(user=user, date=day, **values)
    for k, v in values.items():
        setattr(row, k, v)
    row.save()
    return row


def _create_mark(user, kind, at, method, *, checkpoint=None, created_by=None, note="", lat=None, lon=None):
    tz = user_tz(user)
    day = local_date(at, tz)
    shifts = _candidate_shifts(user, day)
    workday, shift = workday_for(at, shifts, tz)
    ensure_open(workday)
    mark = AttendanceMark.objects.create(
        user=user,
        kind=kind,
        at=at,
        method=method,
        checkpoint=checkpoint,
        shift=shift,
        created_by=created_by,
        note=note,
        latitude=lat,
        longitude=lon,
    )
    recompute_day(user, workday)
    return mark, workday


def next_kind(user, at):
    """in, если за рабочие сутки последней отметкой был не in, иначе out."""
    tz = user_tz(user)
    shifts = _candidate_shifts(user, local_date(at, tz))
    workday, _ = workday_for(at, shifts, tz)
    lo, _ = day_bounds(workday - dt.timedelta(days=1), tz)
    recent = [
        m
        for m in AttendanceMark.objects.filter(user=user, at__gte=lo, at__lte=at).order_by("at")
        if workday_for(m.at, shifts, tz)[0] == workday
    ]
    return MarkKind.OUT if recent and recent[-1].kind == MarkKind.IN else MarkKind.IN


@transaction.atomic
def scan(user, checkpoint_id, token):
    cp = Checkpoint.objects.select_related("branch").filter(pk=checkpoint_id, is_active=True).first()
    if cp is None or not cp.branch.is_active:
        raise validation_error({"checkpoint_id": ["Точка отметки не найдена или отключена."]})
    if not qr.verify(cp, token):
        raise validation_error(
            {"token": ["QR-код устарел. Отсканируйте его ещё раз."]}, message="QR-код устарел"
        )
    _lock_user(user.pk)
    now = timezone.now()
    last = AttendanceMark.objects.filter(user=user).order_by("-at").first()
    if last is not None and (now - last.at).total_seconds() < DUPLICATE_MARK_SECONDS and last.at <= now:
        raise conflict("Отметка уже сделана меньше минуты назад.", code="duplicate_mark")
    kind = next_kind(user, now)
    return _create_mark(user, kind, now, MarkMethod.QR, checkpoint=cp)


@transaction.atomic
def manual_mark(actor, target, kind, at, note):
    require_manage(actor, target, "timesheet.manage", allow_self=False)
    if at > timezone.now() + dt.timedelta(minutes=5):
        raise validation_error({"at": ["Нельзя отметить будущее время."]})
    _lock_user(target.pk)
    mark, day = _create_mark(target, kind, at, MarkMethod.MANUAL, created_by=actor, note=note)
    audit.log(
        "attendance.manual_mark",
        None,
        actor,
        {"kind": kind, "at": at, "note": note, "date": day},
        target_user=target,
        object_type="attendance",
        object_id=str(mark.pk),
        object_repr=f"{target.email} {kind} {at:%Y-%m-%d %H:%M}",
    )
    return mark, day


ADJUSTABLE = (
    "status",
    "worked_minutes",
    "late_minutes",
    "early_leave_minutes",
)


@transaction.atomic
def adjust_day(actor, target, day, data):
    require_manage(actor, target, "timesheet.manage", allow_self=False)
    ensure_open(day)
    _lock_user(target.pk)
    reason = data.pop("reason", "")
    if data.pop("reset", False):
        row = TimesheetDay.objects.select_for_update().filter(user=target, date=day).first()
        if row is not None and row.is_adjusted:
            row.is_adjusted = False
            row.adjusted_by = None
            row.adjusted_at = None
            row.adjust_reason = ""
            row.save()
            audit.log(
                "timesheet.adjusted",
                None,
                actor,
                {"date": day, "reset": True},
                target_user=target,
                object_type="timesheet",
                object_id=str(row.pk),
                object_repr=f"{target.email} {day}",
            )
        return recompute_day(target, day)
    if not reason.strip():
        raise validation_error({"reason": ["Укажите причину корректировки."]})
    row = recompute_day(target, day)
    if row is None:
        row = TimesheetDay.objects.create(user=target, date=day, status=DayStatus.DAY_OFF)
    row = TimesheetDay.objects.select_for_update().get(pk=row.pk)
    changes = {}
    for k in ADJUSTABLE:
        if k in data and getattr(row, k) != data[k]:
            changes[k] = [getattr(row, k), data[k]]
            setattr(row, k, data[k])
    row.is_adjusted = True
    row.adjusted_by = actor
    row.adjusted_at = timezone.now()
    row.adjust_reason = reason[:255]
    row.save()
    audit.log(
        "timesheet.adjusted",
        None,
        actor,
        {"date": day, "reason": reason, **changes},
        target_user=target,
        object_type="timesheet",
        object_id=str(row.pk),
        object_repr=f"{target.email} {day}",
    )
    return row


def _require_period_manager(actor):
    ctx = get_access_context(actor)
    if not (ctx.has_perm("timesheet.manage") and ctx.is_org_wide):
        raise permission_denied("Закрывать и открывать месяц может только руководство организации.")


@transaction.atomic
def set_period_status(actor, month, status):
    _require_period_manager(actor)
    month = month_start(month)
    period, _ = TimesheetPeriod.objects.select_for_update().get_or_create(month=month)
    if period.status == status:
        return period
    if status == PeriodStatus.CLOSED:
        # перед закрытием - финальный пересчёт по сотрудникам со сменами или отметками в месяце
        tz = org_tz()
        nxt = (month + dt.timedelta(days=32)).replace(day=1)
        # запас в сутки: рабочая дата отметки зависит от пояса филиала сотрудника
        lo, _ = day_bounds(month - dt.timedelta(days=1), tz)
        hi, _ = day_bounds(nxt + dt.timedelta(days=1), tz)
        pairs = set(Shift.objects.filter(date__gte=month, date__lt=nxt).values_list("user_id", "date"))
        marks = list(AttendanceMark.objects.filter(at__gte=lo, at__lt=hi).values_list("user_id", "at"))
        users = User.staff.select_related("profile__branch").in_bulk(
            {u for u, _ in pairs} | {u for u, _ in marks}
        )
        zones = {uid: user_tz(u) for uid, u in users.items()}
        pairs |= {(uid, local_date(at, zones[uid])) for uid, at in marks}
        for uid, day in sorted(pairs, key=lambda p: (str(p[0]), p[1])):
            if month <= day < nxt:
                recompute_day(users[uid], day)
        period.closed_by = actor
        period.closed_at = timezone.now()
    else:
        period.closed_by = None
        period.closed_at = None
    period.status = status
    period.save()
    audit.log(
        "timesheet.period_closed" if status == PeriodStatus.CLOSED else "timesheet.period_reopened",
        None,
        actor,
        {"month": month.strftime("%Y-%m")},
        object_type="timesheet",
        object_id=str(period.pk),
        object_repr=month.strftime("%Y-%m"),
    )
    return period


# ---------------------------------------------------------------- согласующие
def approvers_for(user):
    dept_id = user.profile.department_id if hasattr(user, "profile") else None
    people = list(department_managers_for_notify(dept_id)) if dept_id else []
    people = [p for p in people if p.pk != user.pk]
    if not people:
        people = list(User.staff.filter(is_active=True, role__code="director").exclude(pk=user.pk))
    return people


# ---------------------------------------------------------------- сверхурочные
@transaction.atomic
def request_overtime(user, data):
    ensure_open(data["date"])
    if data["date"] > local_date(timezone.now()) + dt.timedelta(days=31):
        raise validation_error({"date": ["Не дальше чем на месяц вперёд."]})
    req = OvertimeRequest.objects.create(user=user, **data)
    notify(
        approvers_for(user),
        "overtime_requested",
        f"Заявка на сверхурочные: {user.full_name}",
        body=f"{req.date:%d.%m.%Y}, {req.minutes} мин. {req.reason}",
        payload={"overtime_id": str(req.pk)},
        dedup_key=f"overtime_requested:{req.pk}",
        actor=user,
    )
    return req


@transaction.atomic
def decide_overtime(actor, req, approve, comment=""):
    req = (
        OvertimeRequest.objects.select_for_update(of=("self",)).select_related("user__profile").get(pk=req.pk)
    )
    require_manage(actor, req.user, "overtime.approve", allow_self=False)
    if req.status != RequestStatus.PENDING:
        raise conflict("Заявка уже рассмотрена.", code="invalid_state")
    ensure_open(req.date)
    req.status = RequestStatus.APPROVED if approve else RequestStatus.REJECTED
    req.decided_by = actor
    req.decided_at = timezone.now()
    req.decision_comment = comment[:500]
    req.save()
    audit.log(
        "overtime.decided",
        None,
        actor,
        {"status": req.status, "minutes": req.minutes, "date": req.date, "comment": comment},
        target_user=req.user,
        object_type="overtime",
        object_id=str(req.pk),
        object_repr=f"{req.user.email} {req.date}",
    )
    recompute_day(req.user, req.date)
    notify(
        [req.user],
        "overtime_decided",
        "Сверхурочные одобрены" if approve else "Сверхурочные отклонены",
        body=f"{req.date:%d.%m.%Y}, {req.minutes} мин. {comment}".strip(),
        payload={"overtime_id": str(req.pk), "status": req.status},
        dedup_key=f"overtime_decided:{req.pk}",
        actor=actor,
    )
    return req


@transaction.atomic
def cancel_overtime(user, req):
    req = OvertimeRequest.objects.select_for_update().get(pk=req.pk)
    if req.user_id != user.pk:
        raise permission_denied()
    if req.status != RequestStatus.PENDING:
        raise conflict("Отменить можно только заявку на рассмотрении.", code="invalid_state")
    req.status = RequestStatus.CANCELLED
    req.save(update_fields=["status", "updated_at"])
    return req


# ---------------------------------------------------------------- обмен сменами
def _check_swap_shift(shift, owner, field):
    if shift.user_id != owner.pk:
        raise validation_error({field: ["Смена принадлежит другому сотруднику."]})
    if shift.status != ShiftStatus.PLANNED or shift.start_at <= timezone.now():
        raise validation_error({field: ["Обменять можно только будущую плановую смену."]})


@transaction.atomic
def create_swap(user, data):
    req_shift = Shift.objects.select_for_update().get(pk=data["requester_shift"].pk)
    target_user = data["target_user"]
    target_shift = data.get("target_shift")
    if target_user.pk == user.pk:
        raise validation_error({"target_user_id": ["Нельзя обменяться с самим собой."]})
    if not target_user.is_active:
        raise validation_error({"target_user_id": ["Сотрудник неактивен."]})
    _check_swap_shift(req_shift, user, "requester_shift_id")
    if target_shift is not None:
        target_shift = Shift.objects.select_for_update().get(pk=target_shift.pk)
        _check_swap_shift(target_shift, target_user, "target_shift_id")
    ensure_open(req_shift.date, target_shift.date if target_shift else None)
    busy = ShiftSwap.objects.filter(status__in=SWAP_OPEN).filter(
        Q(requester_shift=req_shift) | Q(target_shift=req_shift)
    )
    if target_shift is not None:
        busy = busy | ShiftSwap.objects.filter(status__in=SWAP_OPEN).filter(
            Q(requester_shift=target_shift) | Q(target_shift=target_shift)
        )
    if busy.exists():
        raise conflict("По одной из смен уже есть открытая заявка.", code="swap_pending")
    swap = ShiftSwap.objects.create(
        requester=user,
        requester_shift=req_shift,
        target_user=target_user,
        target_shift=target_shift,
        comment=data.get("comment", ""),
    )
    notify(
        [target_user],
        "swap_requested",
        f"{user.full_name} предлагает обмен сменами",
        body=f"Смена {req_shift.date:%d.%m.%Y}"
        + (f" ↔ ваша {target_shift.date:%d.%m.%Y}" if target_shift else ""),
        payload={"swap_id": str(swap.pk)},
        dedup_key=f"swap_requested:{swap.pk}",
        actor=user,
    )
    return swap


def _lock_swap(swap):
    return (
        ShiftSwap.objects.select_for_update(of=("self",))
        .select_related("requester__profile", "target_user__profile", "requester_shift", "target_shift")
        .get(pk=swap.pk)
    )


@transaction.atomic
def respond_swap(user, swap, accept):
    swap = _lock_swap(swap)
    if swap.target_user_id != user.pk:
        raise permission_denied()
    if swap.status != SwapStatus.PENDING_PEER:
        raise conflict("Заявка уже не ожидает вашего ответа.", code="invalid_state")
    swap.peer_decided_at = timezone.now()
    swap.status = SwapStatus.PENDING_MANAGER if accept else SwapStatus.REJECTED
    swap.save()
    if accept:
        people = {p.pk: p for p in approvers_for(swap.requester) + approvers_for(swap.target_user)}
        people.pop(swap.requester_id, None)
        people.pop(swap.target_user_id, None)
        notify(
            list(people.values()),
            "swap_peer_accepted",
            f"Обмен сменами ждёт решения: {swap.requester.full_name} ↔ {swap.target_user.full_name}",
            payload={"swap_id": str(swap.pk)},
            dedup_key=f"swap_peer_accepted:{swap.pk}",
            actor=user,
        )
    else:
        _notify_swap_decided(user, swap)
    return swap


def _notify_swap_decided(actor, swap):
    ok = swap.status == SwapStatus.APPROVED
    notify(
        [swap.requester, swap.target_user],
        "swap_decided",
        "Обмен сменами одобрен" if ok else "Обмен сменами отклонён",
        body=f"Смена {swap.requester_shift.date:%d.%m.%Y}",
        payload={"swap_id": str(swap.pk), "status": swap.status},
        dedup_key=f"swap_decided:{swap.pk}",
        actor=actor,
    )


def can_decide_swap(actor, swap):
    from .access import can_manage_user

    return all(
        can_manage_user(actor, u, "overtime.approve", allow_self=False)
        for u in (swap.requester, swap.target_user)
    )


@transaction.atomic
def decide_swap(actor, swap, approve, comment=""):
    swap = _lock_swap(swap)
    require_manage(actor, swap.requester, "overtime.approve", allow_self=False)
    require_manage(actor, swap.target_user, "overtime.approve", allow_self=False)
    if swap.status != SwapStatus.PENDING_MANAGER:
        raise conflict("Заявка не ожидает решения руководителя.", code="invalid_state")
    a = Shift.objects.select_for_update().get(pk=swap.requester_shift_id)
    b = Shift.objects.select_for_update().get(pk=swap.target_shift_id) if swap.target_shift_id else None
    if approve:
        _check_swap_shift(a, swap.requester, "requester_shift_id")
        if b is not None:
            _check_swap_shift(b, swap.target_user, "target_shift_id")
        ensure_open(a.date, b.date if b else None)
        # меняем владельцев через временную отмену, чтобы не упереться в unique(user, date)
        a_date_owner, b_date_owner = swap.target_user, swap.requester
        taken = Shift.objects.filter(user=a_date_owner, date=a.date, status=ShiftStatus.PLANNED)
        if b is not None:
            taken = taken.exclude(pk=b.pk)
        if taken.exists():
            raise conflict("У сотрудника уже есть смена в этот день.", code="shift_exists")
        if b is not None:
            taken = Shift.objects.filter(user=b_date_owner, date=b.date, status=ShiftStatus.PLANNED).exclude(
                pk=a.pk
            )
            if taken.exists():
                raise conflict("У сотрудника уже есть смена в этот день.", code="shift_exists")
        a.status = ShiftStatus.CANCELLED
        a.save(update_fields=["status"])
        if b is not None:
            b.user = b_date_owner
            b.source = ShiftSource.SWAP
            b.save()
        a.user = a_date_owner
        a.status = ShiftStatus.PLANNED
        a.source = ShiftSource.SWAP
        a.save()
        for u, d in {(swap.requester, a.date), (swap.target_user, a.date)} | (
            {(swap.requester, b.date), (swap.target_user, b.date)} if b else set()
        ):
            recompute_day(u, d)
    swap.status = SwapStatus.APPROVED if approve else SwapStatus.REJECTED
    swap.manager = actor
    swap.manager_decided_at = timezone.now()
    swap.decision_comment = comment[:500]
    swap.save()
    audit.log(
        "swap.decided",
        None,
        actor,
        {"status": swap.status, "requester": str(swap.requester_id), "target": str(swap.target_user_id)},
        object_type="swap",
        object_id=str(swap.pk),
        object_repr=f"{swap.requester.email} ↔ {swap.target_user.email}",
    )
    _notify_swap_decided(actor, swap)
    return swap


@transaction.atomic
def cancel_swap(user, swap):
    swap = _lock_swap(swap)
    if swap.requester_id != user.pk:
        raise permission_denied()
    if swap.status not in SWAP_OPEN:
        raise conflict("Заявка уже закрыта.", code="invalid_state")
    swap.status = SwapStatus.CANCELLED
    swap.save(update_fields=["status", "updated_at"])
    return swap
