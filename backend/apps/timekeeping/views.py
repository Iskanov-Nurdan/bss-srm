"""API рабочего времени (контракт §16). Views тонкие: права и мутации - в services/access."""

import calendar
import datetime as dt

from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import HasPerm, IsActiveAuthenticated
from apps.accounts.presenters import user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import ApiError, not_found, permission_denied, validation_error
from apps.common.filters import parse_bool
from apps.common.limits import TRUNCATED_HEADER, capped_response
from apps.common.throttles import ScopedThrottle
from apps.common.utils import parse_csv, parse_uuid_list
from apps.organizations.models import Branch, Holiday

from . import excel, qr, services
from .access import can_manage_user, get_user_or_404, users_in_scope
from .models import (
    AttendanceMark,
    Checkpoint,
    DayStatus,
    MarkKind,
    OvertimeRequest,
    PeriodStatus,
    RequestStatus,
    ScheduleAssignment,
    Shift,
    ShiftStatus,
    ShiftSwap,
    SwapStatus,
    TimesheetDay,
    TimesheetPeriod,
    WorkSchedule,
)

ASSIGNMENTS_LIMIT = 500
SHIFTS_LIMIT = 3000
EXPORT_LIMIT = 5000
MARKS_LIMIT = 1000
TIMESHEET_LIMIT = 500
REQUESTS_LIMIT = 300


USER_REL = ("profile__department",)
MAX_RANGE_DAYS = 62


# ---------------------------------------------------------------- представления
def branch_short(b):
    return {"id": b.pk, "name": b.name} if b is not None else None


def checkpoint_payload(cp):
    return {
        "id": cp.pk,
        "name": cp.name,
        "branch": branch_short(cp.branch),
        "latitude": float(cp.latitude) if cp.latitude is not None else None,
        "longitude": float(cp.longitude) if cp.longitude is not None else None,
        "radius_m": cp.radius_m,
        "is_active": cp.is_active,
        "created_at": cp.created_at,
    }


def schedule_payload(s, assignments_count=None):
    return {
        "id": s.pk,
        "name": s.name,
        "kind": s.kind,
        "weekdays": list(s.weekdays),
        "cycle_pattern": list(s.cycle_pattern),
        "start_time": s.start_time.strftime("%H:%M"),
        "end_time": s.end_time.strftime("%H:%M"),
        "overnight": s.overnight,
        "break_minutes": s.break_minutes,
        "grace_minutes": s.grace_minutes,
        "is_active": s.is_active,
        "assignments_count": assignments_count,
        "created_at": s.created_at,
    }


def assignment_payload(a):
    return {
        "id": a.pk,
        "user": user_short(a.user),
        "schedule": {"id": a.schedule_id, "name": a.schedule.name},
        "branch": branch_short(a.branch),
        "valid_from": a.valid_from,
        "valid_to": a.valid_to,
        "cycle_anchor": a.cycle_anchor,
    }


def shift_payload(s, actor=None, can_edit=None):
    if can_edit is None and actor is not None:
        can_edit = s.status == ShiftStatus.PLANNED and can_manage_user(actor, s.user, "schedules.manage")
    return {
        "id": s.pk,
        "user": user_short(s.user),
        "branch": branch_short(s.branch),
        "date": s.date,
        "start_at": s.start_at,
        "end_at": s.end_at,
        "break_minutes": s.break_minutes,
        "grace_minutes": s.grace_minutes,
        "status": s.status,
        "source": s.source,
        "schedule": {"id": s.schedule_id, "name": s.schedule.name} if s.schedule_id else None,
        "note": s.note,
        "can_edit": bool(can_edit),
    }


def shift_brief(s):
    if s is None:
        return None
    return {"id": s.pk, "date": s.date, "start_at": s.start_at, "end_at": s.end_at, "status": s.status}


def mark_payload(m):
    return {
        "id": m.id,
        "kind": m.kind,
        "at": m.at,
        "method": m.method,
        "checkpoint": {"id": m.checkpoint_id, "name": m.checkpoint.name} if m.checkpoint_id else None,
        "created_by": user_short(m.created_by) if m.created_by_id else None,
        "note": m.note,
    }


def day_payload(d):
    return {
        "date": d.date,
        "status": d.status,
        "planned_minutes": d.planned_minutes,
        "worked_minutes": d.worked_minutes,
        "late_minutes": d.late_minutes,
        "early_leave_minutes": d.early_leave_minutes,
        "overtime_minutes": d.overtime_minutes,
        "actual_overtime_minutes": d.actual_overtime_minutes,
        "first_in": d.first_in,
        "last_out": d.last_out,
        "is_adjusted": d.is_adjusted,
        "adjust_reason": d.adjust_reason,
    }


def overtime_payload(r, actor):
    return {
        "id": r.pk,
        "user": user_short(r.user),
        "date": r.date,
        "minutes": r.minutes,
        "reason": r.reason,
        "status": r.status,
        "decided_by": user_short(r.decided_by) if r.decided_by_id else None,
        "decided_at": r.decided_at,
        "decision_comment": r.decision_comment,
        "created_at": r.created_at,
        "can_decide": r.status == RequestStatus.PENDING
        and can_manage_user(actor, r.user, "overtime.approve", allow_self=False),
        "can_cancel": r.status == RequestStatus.PENDING and r.user_id == actor.pk,
    }


def swap_payload(s, actor):
    return {
        "id": s.pk,
        "requester": user_short(s.requester),
        "requester_shift": shift_brief(s.requester_shift),
        "target_user": user_short(s.target_user),
        "target_shift": shift_brief(s.target_shift),
        "status": s.status,
        "comment": s.comment,
        "manager": user_short(s.manager) if s.manager_id else None,
        "decision_comment": s.decision_comment,
        "created_at": s.created_at,
        "can_respond": s.status == SwapStatus.PENDING_PEER and s.target_user_id == actor.pk,
        "can_decide": s.status == SwapStatus.PENDING_MANAGER and services.can_decide_swap(actor, s),
        "can_cancel": s.status in (SwapStatus.PENDING_PEER, SwapStatus.PENDING_MANAGER)
        and s.requester_id == actor.pk,
    }


# ---------------------------------------------------------------- утилиты параметров
def _date(value, field):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise validation_error({field: ["Дата в формате ГГГГ-ММ-ДД."]})


def _range(params, max_days=MAX_RANGE_DAYS):
    if not params.get("start") or not params.get("end"):
        raise validation_error({"start": ["Обязательный параметр."], "end": ["Обязательный параметр."]})
    start, end = _date(params["start"], "start"), _date(params["end"], "end")
    if end < start:
        raise validation_error({"end": ["end раньше start."]})
    if (end - start).days + 1 > max_days:
        raise validation_error({"end": [f"Интервал не больше {max_days} дней."]})
    return start, end


def _month(value):
    try:
        y, m = value.split("-")
        return dt.date(int(y), int(m), 1)
    except (AttributeError, ValueError):
        raise validation_error({"month": ["Месяц в формате ГГГГ-ММ."]})


def _filter_users(qs, params, actor, prefix="user__"):
    users = [
        actor.pk if x == "me" else x for x in parse_csv(params.get("user")) if x == "me" or parse_uuid_list(x)
    ]
    if users:
        qs = qs.filter(**{f"{prefix}pk__in": users} if prefix else {"pk__in": users})
    depts = parse_uuid_list(params.get("department"))
    if depts:
        qs = qs.filter(**{f"{prefix}profile__department_id__in": depts})
    branches = parse_uuid_list(params.get("branch"))
    if branches:
        qs = qs.filter(**{f"{prefix}profile__branch_id__in": branches})
    return qs


class ScanThrottle(ScopedThrottle):
    scope = "attendance_scan"

    def get_ident(self, request):
        return f"u:{request.user.pk}"


# ---------------------------------------------------------------- точки отметки
class CheckpointWriteSerializer(serializers.Serializer):
    branch_id = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all(), source="branch")
    name = serializers.CharField(max_length=150)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True, min_value=-90, max_value=90
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True, min_value=-180, max_value=180
    )
    radius_m = serializers.IntegerField(min_value=20, max_value=5000, required=False)
    is_active = serializers.BooleanField(required=False)


class CheckpointsView(APIView):
    permission_classes = [HasPerm("checkpoints.manage")]

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = Checkpoint.objects.select_related("branch")
        active = parse_bool(request.query_params.get("is_active"))
        if active is not None:
            qs = qs.filter(is_active=active)
        if request.query_params.get("branch"):
            qs = qs.filter(branch_id__in=parse_uuid_list(request.query_params["branch"]))
        return Response([checkpoint_payload(c) for c in qs])

    @extend_schema(request=CheckpointWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = CheckpointWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            checkpoint_payload(services.create_checkpoint(request.user, ser.validated_data)), status=201
        )


def _checkpoint(pk):
    cp = Checkpoint.objects.select_related("branch").filter(pk=pk).first()
    if cp is None:
        raise not_found()
    return cp


class CheckpointDetailView(APIView):
    permission_classes = [HasPerm("checkpoints.manage")]

    @extend_schema(request=CheckpointWriteSerializer, responses={200: dict})
    def patch(self, request, pk):
        cp = _checkpoint(pk)
        ser = CheckpointWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(checkpoint_payload(services.update_checkpoint(request.user, cp, ser.validated_data)))


class CheckpointRotateView(APIView):
    permission_classes = [HasPerm("checkpoints.manage")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        return Response(checkpoint_payload(services.rotate_checkpoint_secret(request.user, _checkpoint(pk))))


class KioskWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)


def kiosk_payload(k):
    return {"id": k.pk, "name": k.name, "last_seen_at": k.last_seen_at, "created_at": k.created_at}


class CheckpointKiosksView(APIView):
    permission_classes = [HasPerm("checkpoints.manage")]

    @extend_schema(responses={200: list})
    def get(self, request, pk):
        return Response([kiosk_payload(k) for k in _checkpoint(pk).kiosks.filter(revoked_at__isnull=True)])

    @extend_schema(request=KioskWriteSerializer, responses={201: dict})
    def post(self, request, pk):
        cp = _checkpoint(pk)
        ser = KioskWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        kiosk, key = services.add_kiosk(request.user, cp, ser.validated_data["name"])
        return Response({**kiosk_payload(kiosk), "key": key}, status=201)


class CheckpointKioskDetailView(APIView):
    permission_classes = [HasPerm("checkpoints.manage")]

    @extend_schema(responses={204: None})
    def delete(self, request, pk, kiosk_id):
        kiosk = _checkpoint(pk).kiosks.filter(pk=kiosk_id, revoked_at__isnull=True).first()
        if kiosk is None:
            raise not_found()
        services.revoke_kiosk(request.user, kiosk)
        return Response(status=204)


class KioskQrView(APIView):
    """QR только для экрана, привязанного к точке (SEC-03). Учётная запись сотрудника сюда не подходит."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request):
        scheme, _, key = request.headers.get("Authorization", "").partition(" ")
        kiosk = services.kiosk_by_key(key.strip()) if scheme.lower() == "kiosk" else None
        if kiosk is None:
            raise ApiError(401, "kiosk_invalid", "Экран не подключён или отключён администратором.")
        cp = kiosk.checkpoint
        if not cp.is_active or not cp.branch.is_active:
            raise validation_error({"checkpoint_id": ["Точка отметки отключена."]})
        token = qr.token_for(cp)
        res = Response(
            {
                "checkpoint": {"id": cp.pk, "name": cp.name},
                "path": f"/checkin?c={cp.pk}&t={token}",
                "expires_in": qr.expires_in(),
                "server_time": timezone.now(),
            }
        )
        res["Cache-Control"] = "no-store"
        return res


# ---------------------------------------------------------------- графики
class ScheduleWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    kind = serializers.ChoiceField(choices=["weekly", "cycle"])
    weekdays = serializers.ListField(child=serializers.IntegerField(), required=False)
    cycle_pattern = serializers.ListField(child=serializers.BooleanField(), required=False)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    break_minutes = serializers.IntegerField(min_value=0, max_value=240, required=False)
    grace_minutes = serializers.IntegerField(min_value=0, max_value=60, required=False)
    is_active = serializers.BooleanField(required=False)


def _schedule_perm(request):
    if request.method == "GET":
        return [IsActiveAuthenticated()]
    return [HasPerm("schedules.manage")()]


class SchedulesView(APIView):
    def get_permissions(self):
        return _schedule_perm(self.request)

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = WorkSchedule.objects.annotate(
            n=Count(
                "assignments",
                filter=Q(assignments__valid_to__isnull=True)
                | Q(assignments__valid_to__gte=services.local_date(timezone.now())),
            )
        )
        active = parse_bool(request.query_params.get("is_active"))
        if active is not None:
            qs = qs.filter(is_active=active)
        return Response([schedule_payload(s, s.n) for s in qs])

    @extend_schema(request=ScheduleWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = ScheduleWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            schedule_payload(services.create_schedule(request.user, ser.validated_data), 0), status=201
        )


class ScheduleDetailView(APIView):
    def get_permissions(self):
        return _schedule_perm(self.request)

    def _get(self, pk):
        s = WorkSchedule.objects.filter(pk=pk).first()
        if s is None:
            raise not_found()
        return s

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        s = self._get(pk)
        return Response(schedule_payload(s, s.assignments.count()))

    @extend_schema(request=ScheduleWriteSerializer, responses={200: dict})
    def patch(self, request, pk):
        ser = ScheduleWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        s = services.update_schedule(request.user, self._get(pk), ser.validated_data)
        return Response(schedule_payload(s, s.assignments.count()))


class AssignmentCreateSerializer(serializers.Serializer):
    user_id = serializers.PrimaryKeyRelatedField(queryset=User.staff.filter(is_active=True), source="user")
    schedule_id = serializers.PrimaryKeyRelatedField(queryset=WorkSchedule.objects.all(), source="schedule")
    branch_id = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.filter(is_active=True), source="branch", required=False, allow_null=True
    )
    valid_from = serializers.DateField()
    valid_to = serializers.DateField(required=False, allow_null=True)
    cycle_anchor = serializers.DateField(required=False, allow_null=True)


ASSIGN_QS = ScheduleAssignment.objects.select_related("user__profile__department", "schedule", "branch")


class AssignmentsView(APIView):
    def get_permissions(self):
        return _schedule_perm(self.request)

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = ASSIGN_QS.filter(user__in=users_in_scope(request.user, "schedules.manage"))
        p = request.query_params
        qs = _filter_users(qs, p, request.user)
        if p.get("schedule"):
            qs = qs.filter(schedule_id__in=parse_uuid_list(p["schedule"]))
        if parse_bool(p.get("current")):
            today = services.local_date(timezone.now())
            qs = qs.filter(valid_from__lte=today).filter(Q(valid_to__isnull=True) | Q(valid_to__gte=today))
        return capped_response(qs, ASSIGNMENTS_LIMIT, assignment_payload)

    @extend_schema(request=AssignmentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = AssignmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        a = services.assign_schedule(request.user, ser.validated_data)
        return Response(assignment_payload(ASSIGN_QS.get(pk=a.pk)), status=201)


class AssignmentEndSerializer(serializers.Serializer):
    valid_to = serializers.DateField(allow_null=True)


class AssignmentDetailView(APIView):
    permission_classes = [HasPerm("schedules.manage")]

    @extend_schema(request=AssignmentEndSerializer, responses={200: dict})
    def patch(self, request, pk):
        a = ASSIGN_QS.filter(pk=pk, user__in=users_in_scope(request.user, "schedules.manage")).first()
        if a is None:
            raise not_found()
        ser = AssignmentEndSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        res = services.end_assignment(request.user, a, ser.validated_data["valid_to"])
        if res is None:
            return Response(status=204)
        return Response(assignment_payload(ASSIGN_QS.get(pk=res.pk)))


# ---------------------------------------------------------------- смены
SHIFT_QS = Shift.objects.select_related("user__profile__department", "branch", "schedule")


class ShiftCreateSerializer(serializers.Serializer):
    user_id = serializers.PrimaryKeyRelatedField(queryset=User.staff.filter(is_active=True), source="user")
    branch_id = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.filter(is_active=True), source="branch", required=False, allow_null=True
    )
    date = serializers.DateField()
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    break_minutes = serializers.IntegerField(min_value=0, max_value=240, required=False)
    grace_minutes = serializers.IntegerField(min_value=0, max_value=60, required=False)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class ShiftPatchSerializer(ShiftCreateSerializer):
    user_id = None


def _visible_shifts(request, start, end):
    """Смены, видимые пользователю: свои + коллеги своего отдела (командный график, нужен для обмена)
    + область прав schedules.manage / timesheet.view. Фильтры user/department/branch/include_cancelled."""
    p = request.query_params
    ctx = get_access_context(request.user)
    dept_id = getattr(getattr(request.user, "profile", None), "department_id", None)
    team = Q(profile__department_id=dept_id) if dept_id else Q(pk__in=[])
    scope = User.staff.filter(Q(pk=request.user.pk) | team)
    for perm in ("schedules.manage", "timesheet.view"):
        if ctx.has_perm(perm):
            scope = scope | users_in_scope(request.user, perm)
    qs = SHIFT_QS.filter(user__in=scope, date__gte=start, date__lte=end)
    qs = _filter_users(qs, p, request.user)
    if not parse_bool(p.get("include_cancelled")):
        qs = qs.filter(status=ShiftStatus.PLANNED)
    return qs, ctx


class ShiftsView(APIView):
    def get_permissions(self):
        return _schedule_perm(self.request)

    @extend_schema(responses={200: list})
    def get(self, request):
        start, end = _range(request.query_params)
        qs, ctx = _visible_shifts(request, start, end)
        managed = (
            set(users_in_scope(request.user, "schedules.manage").values_list("pk", flat=True))
            if ctx.has_perm("schedules.manage")
            else set()
        )
        return capped_response(
            qs.order_by("date", "start_at"),
            SHIFTS_LIMIT,
            lambda s: shift_payload(s, can_edit=s.status == ShiftStatus.PLANNED and s.user_id in managed),
        )

    @extend_schema(request=ShiftCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = ShiftCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        s = services.create_shift(request.user, ser.validated_data)
        return Response(shift_payload(SHIFT_QS.get(pk=s.pk), request.user), status=201)


class ShiftExportView(APIView):
    @extend_schema(responses={(200, excel.XLSX): bytes})
    def get(self, request):
        start, end = _range(request.query_params)
        qs, _ctx = _visible_shifts(request, start, end)
        if qs.count() > EXPORT_LIMIT:
            raise validation_error(
                {"end": [f"Больше {EXPORT_LIMIT} смен: сузьте период или выберите отдел."]}
            )
        return excel.export_shifts(
            request.user, qs.order_by("user__last_name", "user__first_name", "date"), start, end
        )


class ShiftImportTemplateView(APIView):
    permission_classes = [HasPerm("schedules.manage")]

    @extend_schema(responses={(200, excel.XLSX): bytes})
    def get(self, request):
        return excel.shift_template()


class ShiftImportView(APIView):
    permission_classes = [HasPerm("schedules.manage")]

    @extend_schema(responses={200: dict})
    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise validation_error({"file": ["Прикрепите файл Excel (.xlsx)."]})
        dry_run = parse_bool(request.data.get("dry_run")) is not False
        return Response(excel.import_shifts(request.user, upload, dry_run=dry_run))


def _shift_for(user, pk):
    s = SHIFT_QS.filter(pk=pk).first()
    if s is None or not (s.user_id == user.pk or get_user_or_404(user, s.user_id)):
        raise not_found()
    return s


class ShiftDetailView(APIView):
    def get_permissions(self):
        return _schedule_perm(self.request)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(shift_payload(_shift_for(request.user, pk), request.user))

    @extend_schema(request=ShiftPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        s = _shift_for(request.user, pk)
        ser = ShiftPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        s = services.update_shift(request.user, s, ser.validated_data)
        return Response(shift_payload(SHIFT_QS.get(pk=s.pk), request.user))


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class ShiftCancelView(APIView):
    permission_classes = [HasPerm("schedules.manage")]

    @extend_schema(request=ReasonSerializer, responses={200: dict})
    def post(self, request, pk):
        s = _shift_for(request.user, pk)
        ser = ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        s = services.cancel_shift(request.user, s, ser.validated_data.get("reason", ""))
        return Response(shift_payload(SHIFT_QS.get(pk=s.pk), request.user))


class GenerateSerializer(serializers.Serializer):
    start = serializers.DateField()
    end = serializers.DateField()
    user_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    department_id = serializers.UUIDField(required=False, allow_null=True)


class ShiftGenerateView(APIView):
    permission_classes = [HasPerm("schedules.manage")]

    @extend_schema(request=GenerateSerializer, responses={200: dict})
    def post(self, request):
        ser = GenerateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        users = users_in_scope(request.user, "schedules.manage").filter(is_active=True)
        if d.get("user_ids"):
            ids = set(d["user_ids"])
            users = users.filter(pk__in=ids)
            if users.count() != len(ids):
                raise validation_error({"user_ids": ["Есть сотрудники вне вашей области."]})
        if d.get("department_id"):
            users = users.filter(profile__department_id=d["department_id"])
        return Response(services.generate_shifts(request.user, d["start"], d["end"], users))


# ---------------------------------------------------------------- отметки
class ScanSerializer(serializers.Serializer):
    checkpoint_id = serializers.UUIDField()
    token = serializers.CharField(max_length=32)


def _today_payload(user):
    tz = services.user_tz(user)
    now = timezone.now()
    today = services.local_date(now, tz)
    shifts = services._candidate_shifts(user, today)
    workday, shift = services.workday_for(now, shifts, tz)
    if shift is None:
        shift = next((s for s in shifts if s.date == today), None)
    lo, _ = services.day_bounds(workday - dt.timedelta(days=1), tz)
    _, hi = services.day_bounds(workday + dt.timedelta(days=1), tz)
    marks = [
        m
        for m in AttendanceMark.objects.filter(user=user, at__gte=lo, at__lt=hi).select_related(
            "checkpoint", "created_by__profile__department"
        )
        if services.workday_for(m.at, shifts, tz)[0] == workday
    ]
    day = TimesheetDay.objects.filter(user=user, date=workday).first()
    return {
        "date": workday,
        "shift": shift_payload(SHIFT_QS.get(pk=shift.pk), can_edit=False) if shift else None,
        "marks": [mark_payload(m) for m in marks],
        "next_kind": MarkKind.OUT if marks and marks[-1].kind == MarkKind.IN else MarkKind.IN,
        "day": day_payload(day) if day else None,
    }


class ScanView(APIView):
    throttle_classes = [ScanThrottle]

    @extend_schema(request=ScanSerializer, responses={201: dict})
    def post(self, request):
        ser = ScanSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        mark, _ = services.scan(request.user, d["checkpoint_id"], d["token"])
        mark = AttendanceMark.objects.select_related("checkpoint").get(pk=mark.pk)
        return Response({"mark": mark_payload(mark), "today": _today_payload(request.user)}, status=201)


class TodayView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response(_today_payload(request.user))


class ManualMarkSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["in", "out"])
    at = serializers.DateTimeField()
    note = serializers.CharField(max_length=255)


class ManualMarkView(APIView):
    permission_classes = [HasPerm("timesheet.manage")]

    @extend_schema(request=ManualMarkSerializer, responses={201: dict})
    def post(self, request):
        ser = ManualMarkSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        target = get_user_or_404(request.user, d["user_id"])
        mark, _ = services.manual_mark(request.user, target, d["kind"], d["at"], d["note"])
        mark = AttendanceMark.objects.select_related("checkpoint", "created_by__profile__department").get(
            pk=mark.pk
        )
        return Response(mark_payload(mark), status=201)


class MarksView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        start, end = _range(p, 31)
        tz = services.org_tz()
        lo, _ = services.day_bounds(start, tz)
        _, hi = services.day_bounds(end, tz)
        qs = AttendanceMark.objects.filter(
            user__in=users_in_scope(request.user, "timesheet.view")
            | users_in_scope(request.user, "timesheet.manage"),
            at__gte=lo,
            at__lt=hi,
        ).select_related("checkpoint", "created_by__profile__department", "user__profile__department")
        qs = _filter_users(qs, p, request.user)
        return capped_response(
            qs.order_by("-at"), MARKS_LIMIT, lambda m: {**mark_payload(m), "user": user_short(m.user)}
        )


# ---------------------------------------------------------------- табель
def build_timesheet(actor, p):
    """Табель за месяц в области прав actor (payload GET /timesheet/, он же источник экспорта)."""
    month = _month(p.get("month") or services.local_date(timezone.now()).strftime("%Y-%m"))
    days_in = calendar.monthrange(month.year, month.month)[1]
    last = month.replace(day=days_in)
    users = (users_in_scope(actor, "timesheet.view") | users_in_scope(actor, "timesheet.manage")).filter(
        Q(is_active=True) | Q(timesheet_days__date__gte=month, timesheet_days__date__lte=last)
    )
    users = _filter_users(users.distinct(), p, actor, prefix="")
    users = list(
        users.select_related("profile__department").order_by("last_name", "first_name")[: TIMESHEET_LIMIT + 1]
    )
    truncated = len(users) > TIMESHEET_LIMIT
    users = users[:TIMESHEET_LIMIT]
    rows = {u.pk: {} for u in users}
    for d in TimesheetDay.objects.filter(user__in=users, date__gte=month, date__lte=last):
        rows[d.user_id][d.date.isoformat()] = day_payload(d)
    holidays = {
        h.isoformat()
        for h in Holiday.objects.filter(date__gte=month, date__lte=last).values_list("date", flat=True)
    }
    period = TimesheetPeriod.objects.filter(month=month).first()
    ctx = get_access_context(actor)
    manageable = (
        set(users_in_scope(actor, "timesheet.manage").values_list("pk", flat=True)) - {actor.pk}
        if ctx.has_perm("timesheet.manage")
        else set()
    )
    out_rows = []
    for u in users:
        cells = rows[u.pk]
        vals = list(cells.values())
        out_rows.append(
            {
                "user": user_short(u),
                "days": cells,
                "can_adjust": u.pk in manageable,
                "totals": {
                    "planned_minutes": sum(v["planned_minutes"] for v in vals),
                    "worked_minutes": sum(v["worked_minutes"] for v in vals),
                    "late_minutes": sum(v["late_minutes"] for v in vals),
                    "overtime_minutes": sum(v["overtime_minutes"] for v in vals),
                    "days_present": sum(1 for v in vals if v["status"] in ("present", "late", "incomplete")),
                    "days_late": sum(1 for v in vals if v["status"] == "late"),
                    "days_absent": sum(1 for v in vals if v["status"] == "absent"),
                },
            }
        )
    return {
        "month": month.strftime("%Y-%m"),
        "dates": [(month + dt.timedelta(days=i)).isoformat() for i in range(days_in)],
        "holidays": sorted(holidays),
        "period": {
            "status": period.status if period else PeriodStatus.OPEN,
            "closed_at": period.closed_at if period else None,
            "closed_by": user_short(period.closed_by) if period and period.closed_by_id else None,
        },
        "can_close": ctx.has_perm("timesheet.manage") and ctx.is_org_wide,
        "rows": out_rows,
        "truncated": truncated,
    }


class TimesheetView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        data = build_timesheet(request.user, request.query_params)
        response = Response(data)
        if data["truncated"]:
            response[TRUNCATED_HEADER] = str(TIMESHEET_LIMIT)
        return response


class TimesheetExportView(APIView):
    @extend_schema(responses={(200, excel.XLSX): bytes})
    def get(self, request):
        data = build_timesheet(request.user, request.query_params)
        if data["truncated"]:
            raise validation_error({"department": [f"Больше {TIMESHEET_LIMIT} человек: выберите отдел."]})
        return excel.export_timesheet(request.user, data)


class AdjustSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[c for c, _ in DayStatus.choices], required=False)
    worked_minutes = serializers.IntegerField(min_value=0, max_value=1440, required=False)
    late_minutes = serializers.IntegerField(min_value=0, max_value=1440, required=False)
    early_leave_minutes = serializers.IntegerField(min_value=0, max_value=1440, required=False)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
    reset = serializers.BooleanField(required=False)


class TimesheetDayView(APIView):
    def _target(self, request, user_id):
        return get_user_or_404(request.user, user_id)

    @extend_schema(responses={200: dict})
    def get(self, request, user_id, day):
        target = self._target(request, user_id)
        day = _date(day, "date")
        tz = services.user_tz(target)
        shifts = services._candidate_shifts(target, day)
        shift = next((s for s in shifts if s.date == day), None)
        lo, _ = services.day_bounds(day - dt.timedelta(days=1), tz)
        _, hi = services.day_bounds(day + dt.timedelta(days=1), tz)
        marks = [
            m
            for m in AttendanceMark.objects.filter(user=target, at__gte=lo, at__lt=hi).select_related(
                "checkpoint", "created_by__profile__department"
            )
            if services.workday_for(m.at, shifts, tz)[0] == day
        ]
        row = (
            TimesheetDay.objects.select_related("adjusted_by__profile__department")
            .filter(user=target, date=day)
            .first()
        )
        overtime = OvertimeRequest.objects.filter(user=target, date=day).select_related(
            "user__profile__department", "decided_by__profile__department"
        )
        return Response(
            {
                "user": user_short(target),
                "date": day,
                "day": day_payload(row) if row else None,
                "adjusted_by": user_short(row.adjusted_by) if row and row.adjusted_by_id else None,
                "adjusted_at": row.adjusted_at if row else None,
                "shift": shift_payload(SHIFT_QS.get(pk=shift.pk), request.user) if shift else None,
                "marks": [mark_payload(m) for m in marks],
                "overtime": [overtime_payload(o, request.user) for o in overtime],
                "period_closed": services.is_period_closed(day),
                "can_adjust": can_manage_user(request.user, target, "timesheet.manage", allow_self=False),
            }
        )

    @extend_schema(request=AdjustSerializer, responses={200: dict})
    def patch(self, request, user_id, day):
        target = self._target(request, user_id)
        day = _date(day, "date")
        ser = AdjustSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        row = services.adjust_day(request.user, target, day, dict(ser.validated_data))
        return Response({"date": day, "day": day_payload(row) if row else None})


class PeriodsView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        qs = TimesheetPeriod.objects.select_related("closed_by__profile__department")
        year = request.query_params.get("year")
        if year and year.isdigit():
            qs = qs.filter(month__year=int(year))
        return Response(
            [
                {
                    "month": p.month.strftime("%Y-%m"),
                    "status": p.status,
                    "closed_at": p.closed_at,
                    "closed_by": user_short(p.closed_by) if p.closed_by_id else None,
                }
                for p in qs
            ]
        )


class PeriodActionView(APIView):
    permission_classes = [HasPerm("timesheet.manage")]
    status = None

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, month):
        p = services.set_period_status(request.user, _month(month), self.status)
        return Response({"month": p.month.strftime("%Y-%m"), "status": p.status, "closed_at": p.closed_at})


class RecomputeSerializer(serializers.Serializer):
    month = serializers.RegexField(r"^\d{4}-\d{2}$")
    user_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class RecomputeView(APIView):
    permission_classes = [HasPerm("timesheet.manage")]

    @extend_schema(request=RecomputeSerializer, responses={200: dict})
    def post(self, request):
        from django.db import transaction

        ser = RecomputeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        month = _month(ser.validated_data["month"])
        services.ensure_open(month)
        today = services.local_date(timezone.now())
        last = min(month.replace(day=calendar.monthrange(month.year, month.month)[1]), today)
        users = users_in_scope(request.user, "timesheet.manage").filter(is_active=True)
        if ser.validated_data.get("user_ids"):
            users = users.filter(pk__in=ser.validated_data["user_ids"])
        n = 0
        with transaction.atomic():
            for u in users:
                day = month
                while day <= last:
                    services.recompute_day(u, day)
                    day += dt.timedelta(days=1)
                    n += 1
        return Response({"recomputed_days": n})


# ---------------------------------------------------------------- сверхурочные
class OvertimeCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    minutes = serializers.IntegerField(min_value=15, max_value=720)
    reason = serializers.CharField(max_length=500)


OT_QS = OvertimeRequest.objects.select_related("user__profile__department", "decided_by__profile__department")


class OvertimeListView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        scope = p.get("scope", "mine")
        if scope == "approvals":
            if not get_access_context(request.user).has_perm("overtime.approve"):
                raise permission_denied()
            qs = OT_QS.filter(user__in=users_in_scope(request.user, "overtime.approve")).exclude(
                user=request.user
            )
        elif scope == "mine":
            qs = OT_QS.filter(user=request.user)
        else:
            raise validation_error({"scope": ["mine или approvals."]})
        if p.get("status"):
            qs = qs.filter(status__in=parse_csv(p["status"]))
        qs = _filter_users(qs, p, request.user)
        return capped_response(qs, REQUESTS_LIMIT, lambda r: overtime_payload(r, request.user))

    @extend_schema(request=OvertimeCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = OvertimeCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        r = services.request_overtime(request.user, ser.validated_data)
        return Response(overtime_payload(OT_QS.get(pk=r.pk), request.user), status=201)


class DecideSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


def _overtime_visible(user, pk):
    r = OT_QS.filter(pk=pk).first()
    if r is None or not (r.user_id == user.pk or can_manage_user(user, r.user, "overtime.approve")):
        raise not_found()
    return r


class OvertimeDecideView(APIView):
    permission_classes = [HasPerm("overtime.approve")]

    @extend_schema(request=DecideSerializer, responses={200: dict})
    def post(self, request, pk):
        r = _overtime_visible(request.user, pk)
        ser = DecideSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        r = services.decide_overtime(request.user, r, d["approve"], d.get("comment", ""))
        return Response(overtime_payload(OT_QS.get(pk=r.pk), request.user))


class OvertimeCancelView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        r = _overtime_visible(request.user, pk)
        r = services.cancel_overtime(request.user, r)
        return Response(overtime_payload(OT_QS.get(pk=r.pk), request.user))


# ---------------------------------------------------------------- обмен сменами
SWAP_QS = ShiftSwap.objects.select_related(
    "requester__profile__department",
    "target_user__profile__department",
    "manager__profile__department",
    "requester_shift",
    "target_shift",
)


class SwapCreateSerializer(serializers.Serializer):
    requester_shift_id = serializers.PrimaryKeyRelatedField(
        queryset=Shift.objects.all(), source="requester_shift"
    )
    target_user_id = serializers.PrimaryKeyRelatedField(queryset=User.staff.all(), source="target_user")
    target_shift_id = serializers.PrimaryKeyRelatedField(
        queryset=Shift.objects.all(), source="target_shift", required=False, allow_null=True
    )
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class SwapsView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        scope = p.get("scope", "mine")
        if scope == "approvals":
            if not get_access_context(request.user).has_perm("overtime.approve"):
                raise permission_denied()
            managed = users_in_scope(request.user, "overtime.approve").exclude(pk=request.user.pk)
            qs = SWAP_QS.filter(Q(requester__in=managed) | Q(target_user__in=managed)).exclude(
                Q(requester=request.user) | Q(target_user=request.user)
            )
        elif scope == "mine":
            qs = SWAP_QS.filter(Q(requester=request.user) | Q(target_user=request.user))
        else:
            raise validation_error({"scope": ["mine или approvals."]})
        if p.get("status"):
            qs = qs.filter(status__in=parse_csv(p["status"]))
        return capped_response(qs, REQUESTS_LIMIT, lambda s: swap_payload(s, request.user))

    @extend_schema(request=SwapCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = SwapCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        s = services.create_swap(request.user, ser.validated_data)
        return Response(swap_payload(SWAP_QS.get(pk=s.pk), request.user), status=201)


def _swap_visible(user, pk):
    s = SWAP_QS.filter(pk=pk).first()
    if s is None:
        raise not_found()
    if user.pk in (s.requester_id, s.target_user_id):
        return s
    if can_manage_user(user, s.requester, "overtime.approve") or can_manage_user(
        user, s.target_user, "overtime.approve"
    ):
        return s
    raise not_found()


class RespondSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class SwapRespondView(APIView):
    @extend_schema(request=RespondSerializer, responses={200: dict})
    def post(self, request, pk):
        s = _swap_visible(request.user, pk)
        ser = RespondSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        s = services.respond_swap(request.user, s, ser.validated_data["accept"])
        return Response(swap_payload(SWAP_QS.get(pk=s.pk), request.user))


class SwapDecideView(APIView):
    permission_classes = [HasPerm("overtime.approve")]

    @extend_schema(request=DecideSerializer, responses={200: dict})
    def post(self, request, pk):
        s = _swap_visible(request.user, pk)
        ser = DecideSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        s = services.decide_swap(request.user, s, d["approve"], d.get("comment", ""))
        return Response(swap_payload(SWAP_QS.get(pk=s.pk), request.user))


class SwapCancelView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        s = services.cancel_swap(request.user, _swap_visible(request.user, pk))
        return Response(swap_payload(SWAP_QS.get(pk=s.pk), request.user))
