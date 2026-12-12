"""Рабочее время: графики, смены, точки отметки, отметки, табель, сверхурочные, обмен сменами (WORKFORCE §3)."""

import datetime as dt
import secrets
import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from apps.common.models import ImmutableModel, TimeStampedModel

USER = settings.AUTH_USER_MODEL


def _secret():
    return secrets.token_hex(32)


class ScheduleKind(models.TextChoices):
    WEEKLY = "weekly"
    CYCLE = "cycle"


class WorkSchedule(TimeStampedModel):
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=10, choices=ScheduleKind.choices)
    weekdays = ArrayField(models.PositiveSmallIntegerField(), default=list, blank=True)
    cycle_pattern = ArrayField(models.BooleanField(), default=list, blank=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    break_minutes = models.PositiveSmallIntegerField(default=60)
    grace_minutes = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["weekly", "cycle"]), name="schedule_kind_valid"),
            models.CheckConstraint(condition=Q(break_minutes__lte=240), name="schedule_break_le_240"),
            models.CheckConstraint(condition=Q(grace_minutes__lte=60), name="schedule_grace_le_60"),
        ]

    def __str__(self):
        return self.name

    @property
    def overnight(self):
        return self.end_time <= self.start_time

    def works_on(self, day: dt.date, anchor: dt.date) -> bool:
        if self.kind == ScheduleKind.WEEKLY:
            return day.isoweekday() in self.weekdays
        if not self.cycle_pattern:
            return False
        return bool(self.cycle_pattern[(day - anchor).days % len(self.cycle_pattern)])


class ScheduleAssignment(TimeStampedModel):
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="schedule_assignments")
    schedule = models.ForeignKey(WorkSchedule, on_delete=models.PROTECT, related_name="assignments")
    branch = models.ForeignKey("organizations.Branch", null=True, blank=True, on_delete=models.PROTECT)
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    cycle_anchor = models.DateField()
    created_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-valid_from"]
        indexes = [models.Index(fields=["user", "valid_from"], name="sched_assign_user_from_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_to__isnull=True) | Q(valid_to__gte=models.F("valid_from")),
                name="sched_assign_period_valid",
            )
        ]

    def active_on(self, day):
        return self.valid_from <= day and (self.valid_to is None or day <= self.valid_to)


class ShiftStatus(models.TextChoices):
    PLANNED = "planned"
    CANCELLED = "cancelled"


class ShiftSource(models.TextChoices):
    SCHEDULE = "schedule"
    MANUAL = "manual"
    SWAP = "swap"


class Shift(TimeStampedModel):
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="shifts")
    branch = models.ForeignKey("organizations.Branch", null=True, blank=True, on_delete=models.PROTECT)
    date = models.DateField()
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    break_minutes = models.PositiveSmallIntegerField(default=0)
    grace_minutes = models.PositiveSmallIntegerField(default=5)
    status = models.CharField(max_length=10, choices=ShiftStatus.choices, default=ShiftStatus.PLANNED)
    source = models.CharField(max_length=10, choices=ShiftSource.choices, default=ShiftSource.MANUAL)
    schedule = models.ForeignKey(WorkSchedule, null=True, blank=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["date", "start_at"]
        indexes = [
            models.Index(fields=["date", "status"], name="shift_date_status_idx"),
            models.Index(fields=["user", "date"], name="shift_user_date_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"], condition=Q(status="planned"), name="uniq_planned_shift_per_day"
            ),
            models.CheckConstraint(
                condition=Q(end_at__gt=models.F("start_at")), name="shift_end_after_start"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["planned", "cancelled"]), name="shift_status_valid"
            ),
            models.CheckConstraint(
                condition=Q(source__in=["schedule", "manual", "swap"]), name="shift_source_valid"
            ),
        ]

    def __str__(self):
        return f"shift:{self.user_id}:{self.date}"


class Checkpoint(TimeStampedModel):
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="checkpoints")
    name = models.CharField(max_length=150)
    qr_secret = models.CharField(max_length=64, default=_secret, editable=False)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    radius_m = models.PositiveSmallIntegerField(default=150)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def rotate_secret(self):
        self.qr_secret = _secret()


class CheckpointKiosk(TimeStampedModel):
    """Экран у входа: единственный получатель QR своей точки. Хранится только хеш ключа."""

    checkpoint = models.ForeignKey(Checkpoint, on_delete=models.PROTECT, related_name="kiosks")
    name = models.CharField(max_length=100)
    key_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    last_seen_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.checkpoint}: {self.name}"


class MarkKind(models.TextChoices):
    IN = "in"
    OUT = "out"


class MarkMethod(models.TextChoices):
    QR = "qr"
    TELEGRAM = "telegram"
    MANUAL = "manual"


class AttendanceMark(ImmutableModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="attendance_marks")
    kind = models.CharField(max_length=3, choices=MarkKind.choices)
    at = models.DateTimeField()
    method = models.CharField(max_length=10, choices=MarkMethod.choices)
    checkpoint = models.ForeignKey(Checkpoint, null=True, blank=True, on_delete=models.PROTECT)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.SET_NULL, related_name="marks")
    created_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at"]
        indexes = [models.Index(fields=["user", "at"], name="mark_user_at_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["in", "out"]), name="mark_kind_valid"),
            models.CheckConstraint(
                condition=Q(method__in=["qr", "telegram", "manual"]), name="mark_method_valid"
            ),
        ]


class DayStatus(models.TextChoices):
    SCHEDULED = "scheduled"
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    DAY_OFF = "day_off"
    HOLIDAY = "holiday"
    INCOMPLETE = "incomplete"
    SICK = "sick"
    VACATION = "vacation"
    EXCUSED = "excused"
    UNPAID = "unpaid"
    TRIP = "trip"


MANUAL_ONLY_STATUSES = {
    DayStatus.SICK,
    DayStatus.VACATION,
    DayStatus.EXCUSED,
    DayStatus.UNPAID,
    DayStatus.TRIP,
}


class TimesheetDay(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="timesheet_days")
    date = models.DateField()
    shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=12, choices=DayStatus.choices)
    planned_minutes = models.PositiveIntegerField(default=0)
    worked_minutes = models.PositiveIntegerField(default=0)
    late_minutes = models.PositiveIntegerField(default=0)
    early_leave_minutes = models.PositiveIntegerField(default=0)
    overtime_minutes = models.PositiveIntegerField(default=0)
    actual_overtime_minutes = models.PositiveIntegerField(default=0)
    first_in = models.DateTimeField(null=True, blank=True)
    last_out = models.DateTimeField(null=True, blank=True)
    is_adjusted = models.BooleanField(default=False)
    adjusted_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    adjusted_at = models.DateTimeField(null=True, blank=True)
    adjust_reason = models.CharField(max_length=255, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="uniq_timesheet_user_date"),
            models.CheckConstraint(
                condition=Q(status__in=[c for c, _ in DayStatus.choices]), name="timesheet_status_valid"
            ),
        ]
        indexes = [models.Index(fields=["date"], name="timesheet_date_idx")]


class PeriodStatus(models.TextChoices):
    OPEN = "open"
    CLOSED = "closed"


class TimesheetPeriod(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    month = models.DateField(unique=True)
    status = models.CharField(max_length=6, choices=PeriodStatus.choices, default=PeriodStatus.OPEN)
    closed_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-month"]
        constraints = [
            models.CheckConstraint(condition=Q(month__day=1), name="period_month_first_day"),
            models.CheckConstraint(condition=Q(status__in=["open", "closed"]), name="period_status_valid"),
        ]


class RequestStatus(models.TextChoices):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class OvertimeRequest(TimeStampedModel):
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="overtime_requests")
    date = models.DateField()
    minutes = models.PositiveSmallIntegerField()
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=10, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    decided_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_comment = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "date"], name="overtime_user_date_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(minutes__gte=15) & Q(minutes__lte=720), name="overtime_minutes_range"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["pending", "approved", "rejected", "cancelled"]),
                name="overtime_status_valid",
            ),
        ]


class SwapStatus(models.TextChoices):
    PENDING_PEER = "pending_peer"
    PENDING_MANAGER = "pending_manager"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


SWAP_OPEN = (SwapStatus.PENDING_PEER, SwapStatus.PENDING_MANAGER)


class ShiftSwap(TimeStampedModel):
    requester = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="swaps_requested")
    requester_shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="+")
    target_user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="swaps_received")
    target_shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=16, choices=SwapStatus.choices, default=SwapStatus.PENDING_PEER)
    comment = models.CharField(max_length=500, blank=True, default="")
    peer_decided_at = models.DateTimeField(null=True, blank=True)
    manager = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    manager_decided_at = models.DateTimeField(null=True, blank=True)
    decision_comment = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=[c for c, _ in SwapStatus.choices]), name="swap_status_valid"
            ),
            models.CheckConstraint(condition=~Q(requester=models.F("target_user")), name="swap_not_self"),
        ]


# ---------------------------------------------------------------- заявки на отсутствие (WORKFORCE §3.7)
class AbsenceKind(models.TextChoices):
    VACATION = "vacation"  # ежегодный оплачиваемый отпуск, списывает остаток
    SICK = "sick"
    DAY_OFF = "day_off"  # отгул
    UNPAID = "unpaid"  # отпуск без сохранения заработной платы
    TRIP = "trip"  # командировка


# статус дня табеля, который ставит одобренная заявка
ABSENCE_DAY_STATUS = {
    AbsenceKind.VACATION: DayStatus.VACATION,
    AbsenceKind.SICK: DayStatus.SICK,
    AbsenceKind.DAY_OFF: DayStatus.EXCUSED,
    AbsenceKind.UNPAID: DayStatus.UNPAID,
    AbsenceKind.TRIP: DayStatus.TRIP,
}

ABSENCE_OPEN = ("pending", "approved")


class AbsenceRequest(TimeStampedModel):
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="absence_requests")
    kind = models.CharField(max_length=10, choices=AbsenceKind.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=10, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    created_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    decided_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_comment = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-start_date", "-created_at"]
        indexes = [
            models.Index(fields=["user", "start_date"], name="absence_user_start_idx"),
            models.Index(fields=["status", "start_date"], name="absence_status_start_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")), name="absence_range_valid"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=["vacation", "sick", "day_off", "unpaid", "trip"]),
                name="absence_kind_valid",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["pending", "approved", "rejected", "cancelled"]),
                name="absence_status_valid",
            ),
        ]


class VacationBalance(models.Model):
    """Положено дней отпуска на год. Нет строки - действует значение по умолчанию."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="vacation_balances")
    year = models.PositiveSmallIntegerField()
    entitled_days = models.PositiveSmallIntegerField()
    updated_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "year"], name="uniq_vacation_balance_user_year"),
            models.CheckConstraint(condition=Q(entitled_days__lte=366), name="vacation_entitled_range"),
        ]
