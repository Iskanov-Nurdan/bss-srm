from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, IsActiveAuthenticated
from apps.accounts.presenters import org_payload, org_settings_payload, user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found
from apps.common.filters import parse_bool

from . import services
from .models import Department, Holiday, Organization


class OrganizationPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False)
    timezone = serializers.CharField(max_length=64, required=False)
    working_days = serializers.ListField(child=serializers.IntegerField(), required=False)
    workday_start = serializers.TimeField(required=False)
    workday_end = serializers.TimeField(required=False)


class OrganizationView(APIView):
    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("org.manage")()]

    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response(org_settings_payload(Organization.objects.get_solo()))

    @extend_schema(request=OrganizationPatchSerializer, responses={200: dict})
    def patch(self, request):
        ser = OrganizationPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        org = services.update_organization(request.user, ser.validated_data)
        return Response(org_settings_payload(org))


class HolidayItemSerializer(serializers.Serializer):
    date = serializers.DateField()
    name = serializers.CharField(max_length=150)


class HolidaysPutSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    holidays = HolidayItemSerializer(many=True)


def holiday_payload(h):
    return {"id": h.pk, "date": h.date.isoformat(), "name": h.name}


class HolidaysView(APIView):
    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("org.manage")()]

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = Holiday.objects.filter(organization=Organization.objects.get_solo())
        year = request.query_params.get("year")
        if year and year.isdigit():
            qs = qs.filter(date__year=int(year))
        return Response([holiday_payload(h) for h in qs])

    @extend_schema(request=HolidaysPutSerializer, responses={200: list})
    def put(self, request):
        ser = HolidaysPutSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        qs = services.replace_holidays(
            request.user, ser.validated_data["year"], ser.validated_data["holidays"]
        )
        return Response([holiday_payload(h) for h in qs])


def _counts(dept_ids):
    from django.utils import timezone

    from apps.accounts.models import User
    from apps.tasks.models import ACTIVE_STATUSES, Task
    from apps.tasks.selectors import overdue_q

    emp = dict(
        User.objects.filter(is_active=True, profile__department_id__in=dept_ids)
        .values_list("profile__department_id")
        .annotate(c=Count("id"))
    )
    active = dict(
        Task.objects.filter(department_id__in=dept_ids, status__in=ACTIVE_STATUSES)
        .values_list("department_id")
        .annotate(c=Count("id"))
    )
    overdue = dict(
        Task.objects.filter(department_id__in=dept_ids)
        .filter(overdue_q(timezone.now()))
        .values_list("department_id")
        .annotate(c=Count("id"))
    )
    return emp, active, overdue


def department_payloads(request_user, depts):
    ctx = get_access_context(request_user)
    visible = [d.pk for d in depts if d.pk in ctx.visible]
    emp, active, overdue = _counts(visible) if visible else ({}, {}, {})
    out = []
    for d in depts:
        see = d.pk in ctx.visible
        out.append(
            {
                "id": d.pk,
                "name": d.name,
                "code": d.code,
                "is_active": d.is_active,
                "head": user_short(d.head) if d.head_id else None,
                "employees_count": emp.get(d.pk, 0) if see else None,
                "active_tasks_count": active.get(d.pk, 0) if see else None,
                "overdue_tasks_count": overdue.get(d.pk, 0) if see else None,
                "created_at": d.created_at,
            }
        )
    return out


def dept_qs():
    return Department.objects.select_related("head__profile__department")


class DepartmentCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    code = serializers.SlugField(max_length=50)
    head_id = serializers.UUIDField(required=False, allow_null=True)


class DepartmentPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    head_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class DepartmentsView(APIView):
    def get_permissions(self):
        return (
            [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("departments.manage")()]
        )

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = dept_qs()
        active = parse_bool(request.query_params.get("is_active"))
        if active is not None:
            qs = qs.filter(is_active=active)
        return Response(department_payloads(request.user, list(qs)))

    @extend_schema(request=DepartmentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = DepartmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        dept = services.create_department(request.user, ser.validated_data)
        return Response(department_payloads(request.user, [dept_qs().get(pk=dept.pk)])[0], status=201)


class DepartmentDetailView(APIView):
    def get_permissions(self):
        return (
            [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("departments.manage")()]
        )

    def _get(self, pk):
        try:
            return dept_qs().get(pk=pk)
        except Department.DoesNotExist:
            raise not_found()

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        dept = self._get(pk)
        data = department_payloads(request.user, [dept])[0]
        from apps.accounts.models import User

        members = User.objects.filter(is_active=True, profile__department=dept).select_related(
            "profile__department"
        )
        data["members"] = [user_short(u) for u in members.order_by("last_name", "first_name")]
        return Response(data)

    @extend_schema(request=DepartmentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        dept = self._get(pk)
        ser = DepartmentPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_department(request.user, dept, ser.validated_data)
        return Response(department_payloads(request.user, [self._get(pk)])[0])


__all__ = ["org_payload"]


# ---------------------------------------------------------------- компании и филиалы (контракт §16.1)
from .models import Branch, Company  # noqa: E402


def company_payload(c, branches_count=None):
    return {
        "id": c.pk,
        "name": c.name,
        "legal_name": c.legal_name,
        "inn": c.inn,
        "is_active": c.is_active,
        "branches_count": branches_count if branches_count is not None else c.branches.count(),
        "created_at": c.created_at,
    }


def branch_payload(b, employees_count=None):
    return {
        "id": b.pk,
        "name": b.name,
        "address": b.address,
        "timezone": b.timezone,
        "is_active": b.is_active,
        "company": {"id": b.company_id, "name": b.company.name},
        "employees_count": employees_count,
        "created_at": b.created_at,
    }


class CompanyWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    inn = serializers.CharField(max_length=14, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class CompaniesView(APIView):
    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("companies.manage")()]

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = Company.objects.annotate(n=Count("branches"))
        active = parse_bool(request.query_params.get("is_active"))
        if active is not None:
            qs = qs.filter(is_active=active)
        return Response([company_payload(c, c.n) for c in qs])

    @extend_schema(request=CompanyWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = CompanyWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        c = services.create_company(request.user, ser.validated_data)
        return Response(company_payload(c, 0), status=201)


class CompanyDetailView(APIView):
    permission_classes = [HasPerm("companies.manage")]

    @extend_schema(request=CompanyWriteSerializer, responses={200: dict})
    def patch(self, request, pk):
        c = Company.objects.filter(pk=pk).first()
        if c is None:
            raise not_found()
        ser = CompanyWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(company_payload(services.update_company(request.user, c, ser.validated_data)))


class BranchWriteSerializer(serializers.Serializer):
    company_id = serializers.PrimaryKeyRelatedField(
        queryset=Company.objects.all(), source="company", required=True
    )
    name = serializers.CharField(max_length=150)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    timezone = serializers.CharField(max_length=64, required=False, allow_null=True, allow_blank=True)
    is_active = serializers.BooleanField(required=False)

    def validate_timezone(self, v):
        return v or None


def _branch_counts(ids):
    from apps.accounts.models import User

    return dict(
        User.objects.filter(is_active=True, profile__branch_id__in=ids)
        .values_list("profile__branch_id")
        .annotate(c=Count("id"))
    )


class BranchesView(APIView):
    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("companies.manage")()]

    @extend_schema(responses={200: list})
    def get(self, request):
        qs = Branch.objects.select_related("company")
        p = request.query_params
        active = parse_bool(p.get("is_active"))
        if active is not None:
            qs = qs.filter(is_active=active)
        if p.get("company"):
            qs = qs.filter(company_id=p["company"])
        items = list(qs)
        counts = _branch_counts([b.pk for b in items])
        return Response([branch_payload(b, counts.get(b.pk, 0)) for b in items])

    @extend_schema(request=BranchWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = BranchWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        b = services.create_branch(request.user, ser.validated_data)
        return Response(branch_payload(b, 0), status=201)


class BranchDetailView(APIView):
    permission_classes = [HasPerm("companies.manage")]

    @extend_schema(request=BranchWriteSerializer, responses={200: dict})
    def patch(self, request, pk):
        b = Branch.objects.select_related("company").filter(pk=pk).first()
        if b is None:
            raise not_found()
        ser = BranchWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        b = services.update_branch(request.user, b, ser.validated_data)
        return Response(branch_payload(b, _branch_counts([b.pk]).get(b.pk, 0)))
