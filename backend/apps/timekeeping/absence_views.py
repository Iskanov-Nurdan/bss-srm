"""API заявок на отсутствие и остатков отпуска (контракт §16.10)."""

import datetime as dt

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import HasPerm
from apps.accounts.presenters import user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied, validation_error
from apps.common.limits import TRUNCATED_HEADER, capped_response
from apps.common.utils import parse_csv

from . import absences as svc
from .access import can_manage_user, get_user_or_404
from .models import AbsenceKind, AbsenceRequest, RequestStatus
from .services import local_date
from .views import _filter_users

REQUESTS_LIMIT = 300
BALANCES_LIMIT = 500


QS = AbsenceRequest.objects.select_related(
    "user__profile__department", "decided_by__profile__department", "created_by__profile__department"
)
KINDS = [c for c, _ in AbsenceKind.choices]
STATUSES = [c for c, _ in RequestStatus.choices]


def absence_payload(r, actor, today):
    return {
        "id": r.pk,
        "user": user_short(r.user),
        "kind": r.kind,
        "start_date": r.start_date,
        "end_date": r.end_date,
        "days": r.days,
        "comment": r.comment,
        "status": r.status,
        "created_by": user_short(r.created_by) if r.created_by_id and r.created_by_id != r.user_id else None,
        "decided_by": user_short(r.decided_by) if r.decided_by_id else None,
        "decided_at": r.decided_at,
        "decision_comment": r.decision_comment,
        "created_at": r.created_at,
        "can_decide": r.status == RequestStatus.PENDING
        and can_manage_user(actor, r.user, svc.PERM, allow_self=False),
        "can_cancel": svc.can_cancel(actor, r, today=today),
    }


def balance_payload(b):
    out = {k: v for k, v in b.items() if k != "user"}
    if "user" in b:
        out["user"] = user_short(b["user"])
    return out


def _date_param(p, name):
    v = p.get(name)
    if not v:
        return None
    try:
        return dt.date.fromisoformat(v)
    except ValueError:
        raise validation_error({name: ["Дата в формате YYYY-MM-DD."]}) from None


def _year_param(p):
    v = p.get("year")
    if not v:
        return local_date(timezone.now()).year
    if not v.isdigit() or not 2000 <= int(v) <= 2100:
        raise validation_error({"year": ["Год от 2000 до 2100."]})
    return int(v)


class AbsenceCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=KINDS)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)
    user_id = serializers.UUIDField(required=False, allow_null=True)


class AbsencesView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        scope = p.get("scope", "mine")
        if scope == "mine":
            qs = QS.filter(user=request.user)
        elif scope == "approvals":
            if not get_access_context(request.user).has_perm(svc.PERM):
                raise permission_denied()
            qs = QS.filter(user__in=svc.users_for_approvals(request.user))
        else:
            raise validation_error({"scope": ["mine или approvals."]})
        statuses = parse_csv(p.get("status"))
        if statuses:
            if set(statuses) - set(STATUSES):
                raise validation_error({"status": ["Неизвестный статус."]})
            qs = qs.filter(status__in=statuses)
        kinds = parse_csv(p.get("kind"))
        if kinds:
            if set(kinds) - set(KINDS):
                raise validation_error({"kind": ["Неизвестный тип."]})
            qs = qs.filter(kind__in=kinds)
        start, end = _date_param(p, "from"), _date_param(p, "to")
        if start:
            qs = qs.filter(end_date__gte=start)
        if end:
            qs = qs.filter(start_date__lte=end)
        qs = _filter_users(qs, p, request.user)
        today = local_date(timezone.now())
        return capped_response(qs, REQUESTS_LIMIT, lambda r: absence_payload(r, request.user, today))

    @extend_schema(request=AbsenceCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = AbsenceCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        uid = data.pop("user_id", None)
        if uid and uid != request.user.pk:
            data["user"] = get_user_or_404(request.user, uid)
        r = svc.create_absence(request.user, data)
        today = local_date(timezone.now())
        return Response(absence_payload(QS.get(pk=r.pk), request.user, today), status=201)


def _visible(user, pk):
    r = QS.filter(pk=pk).first()
    if r is None or not (r.user_id == user.pk or can_manage_user(user, r.user, svc.PERM)):
        raise not_found("Заявка не найдена.")
    return r


class DecideSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class CancelSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class AbsenceDecideView(APIView):
    permission_classes = [HasPerm(svc.PERM)]

    @extend_schema(request=DecideSerializer, responses={200: dict})
    def post(self, request, pk):
        r = _visible(request.user, pk)
        ser = DecideSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        r = svc.decide_absence(request.user, r, d["approve"], d.get("comment", ""))
        return Response(absence_payload(QS.get(pk=r.pk), request.user, local_date(timezone.now())))


class AbsenceCancelView(APIView):
    @extend_schema(request=CancelSerializer, responses={200: dict})
    def post(self, request, pk):
        r = _visible(request.user, pk)
        ser = CancelSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        r = svc.cancel_absence(request.user, r, ser.validated_data.get("comment", ""))
        return Response(absence_payload(QS.get(pk=r.pk), request.user, local_date(timezone.now())))


class MyBalanceView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        p = request.query_params
        year = _year_param(p)
        uid = p.get("user")
        target = request.user if not uid or uid == "me" else get_user_or_404(request.user, uid)
        if target.pk != request.user.pk and not can_manage_user(request.user, target, svc.PERM):
            raise not_found("Сотрудник не найден.")
        return Response(svc.balance(target, year))


class BalancesView(APIView):
    permission_classes = [HasPerm(svc.PERM)]

    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        year = _year_param(p)
        users = (
            User.objects.filter(is_active=True, pk__in=svc.users_for_approvals(request.user))
            .select_related("profile__department")
            .order_by("last_name", "first_name")
        )
        users = _filter_users(users, p, request.user, prefix="")
        rows = list(users[: BALANCES_LIMIT + 1])
        response = Response([balance_payload(b) for b in svc.balances(rows[:BALANCES_LIMIT], year)])
        if len(rows) > BALANCES_LIMIT:
            response[TRUNCATED_HEADER] = str(BALANCES_LIMIT)
        return response


class EntitlementSerializer(serializers.Serializer):
    entitled_days = serializers.IntegerField(min_value=0, max_value=366)


class BalanceDetailView(APIView):
    permission_classes = [HasPerm(svc.PERM)]

    @extend_schema(request=EntitlementSerializer, responses={200: dict})
    def put(self, request, user_id, year):
        if not 2000 <= year <= 2100:
            raise validation_error({"year": ["Год от 2000 до 2100."]})
        target = get_user_or_404(request.user, user_id)
        ser = EntitlementSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(svc.set_entitlement(request.user, target, year, ser.validated_data["entitled_days"]))
