"""Роли и пользователи."""

from django.db import transaction
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, not_found, permission_denied, validation_error
from apps.common.filters import apply_ordering, parse_bool
from apps.common.pagination import StandardPagination
from apps.common.utils import parse_csv, parse_uuid_list
from apps.notifications import ws

from . import services
from .catalog import PERMISSION_CODES, ROLE_NAME, ROLE_RANK
from .models import Permission, Role, User
from .permissions import HasPerm, IsActiveAuthenticated
from .presenters import user_short
from .scopes import bump_generation, can_act_on_user, get_access_context
from .serializers import (
    AccessSerializer,
    AssignmentSerializer,
    ResetPasswordSerializer,
    SetActiveSerializer,
    UserCreateSerializer,
    UserPatchSerializer,
    user_detail,
    user_list_item,
)


def role_payload(role):
    return {
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "rank": role.rank,
        "permissions": [p for p in PERMISSION_CODES if p in {x.codename for x in role.permissions.all()}],
    }


def user_qs():
    return User.staff.select_related(
        "role",
        "profile__department",
        "profile__company",
        "profile__branch",
        "profile__manager__profile__department",
    )


def get_user_or_404(pk):
    try:
        return user_qs().get(pk=pk)
    except User.DoesNotExist:
        raise not_found()


class RolesView(APIView):
    permission_classes = [HasPerm("users.view")]

    @extend_schema(responses={200: dict})
    def get(self, request):
        roles = Role.objects.prefetch_related("permissions").order_by("-rank")
        perms = Permission.objects.all()
        order = {c: i for i, c in enumerate(PERMISSION_CODES)}
        return Response(
            {
                "roles": [role_payload(r) for r in roles],
                "permissions": [
                    {"codename": p.codename, "name": p.name, "description": p.description}
                    for p in sorted(perms, key=lambda p: order.get(p.codename, 99))
                ],
            }
        )


class RolePermissionsView(APIView):
    permission_classes = [HasPerm("roles.manage")]

    @extend_schema(request=dict, responses={200: dict})
    def put(self, request, code):
        role = Role.objects.filter(code=code).first()
        if role is None:
            raise not_found()
        codes = request.data.get("permissions")
        if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
            raise validation_error({"permissions": ["Ожидался список кодов разрешений."]})
        unknown = [c for c in codes if c not in PERMISSION_CODES]
        if unknown:
            raise validation_error({"permissions": [f"Неизвестные разрешения: {', '.join(unknown)}"]})
        if role.code == "super_admin" and "roles.manage" not in codes:
            raise validation_error({"permissions": ["У super_admin нельзя убрать roles.manage."]})
        with transaction.atomic():
            old = sorted(role.permissions.values_list("codename", flat=True))
            role.permissions.set(Permission.objects.filter(codename__in=codes))
            new = sorted(set(codes))
            audit.log(
                "role.permissions_changed",
                role,
                request.user,
                {"permissions": [old, new]},
                object_id=role.code,
                object_repr=role.name,
            )
            bump_generation()
            user_ids = list(User.staff.filter(role=role, is_active=True).values_list("pk", flat=True))
            transaction.on_commit(lambda: [ws.send_to_user(i, "me.changed", {}) for i in user_ids])
        role = Role.objects.prefetch_related("permissions").get(pk=role.pk)
        return Response(role_payload(role))


class UserFilter:
    @staticmethod
    def apply(qs, params):
        dept = parse_uuid_list(params.get("department"))
        if dept:
            qs = qs.filter(profile__department_id__in=dept)
        company = parse_uuid_list(params.get("company"))
        if company:
            qs = qs.filter(profile__company_id__in=company)
        branch = parse_uuid_list(params.get("branch"))
        if branch:
            qs = qs.filter(profile__branch_id__in=branch)
        role = parse_csv(params.get("role"))
        if role:
            qs = qs.filter(role__code__in=role)
        mgr = params.get("manager")
        if mgr:
            qs = qs.filter(profile__manager_id__in=parse_uuid_list(mgr))
        active = params.get("is_active", "true")
        if active != "all":
            qs = qs.filter(is_active=bool(parse_bool(active)))
        search = (params.get("search") or "").strip()
        if search:
            for word in search.split():
                qs = qs.filter(
                    Q(first_name__icontains=word)
                    | Q(last_name__icontains=word)
                    | Q(middle_name__icontains=word)
                    | Q(email__icontains=word)
                    | Q(profile__position__icontains=word)
                )
        return qs


class UsersView(APIView):
    def get_permissions(self):
        return [HasPerm("users.view")()] if self.request.method == "GET" else [HasPerm("users.manage")()]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = UserFilter.apply(user_qs(), request.query_params)
        qs = apply_ordering(
            qs,
            request.query_params.get("ordering"),
            {
                "last_name": (["last_name", "first_name", "id"], ["-last_name", "-first_name", "id"]),
                "department": (
                    ["profile__department__name", "last_name", "id"],
                    ["-profile__department__name", "last_name", "id"],
                ),
                "date_joined": (["date_joined", "id"], ["-date_joined", "id"]),
            },
            "last_name",
        )
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([user_list_item(u) for u in page])

    @extend_schema(request=UserCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = UserCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = services.create_user(request.user, ser.validated_data)
        return Response(user_detail(request.user, get_user_or_404(user.pk)), status=201)


class UserLookupView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        search = (p.get("search") or "").strip()
        dept = parse_uuid_list(p.get("department"))
        ids = parse_uuid_list(p.get("ids"))
        if not (search or dept or ids):
            raise validation_error({"search": ["Нужен хотя бы один из параметров: search, department, ids."]})
        if search and len(search) < 2:
            raise validation_error({"search": ["Минимум 2 символа."]})
        try:
            limit = min(max(int(p.get("limit", 20)), 1), 50)
        except ValueError:
            limit = 20
        qs = User.staff.filter(is_active=True).select_related("profile__department")
        if ids:
            qs = qs.filter(pk__in=ids)
        if dept:
            qs = qs.filter(profile__department_id__in=dept)
        if search:
            for word in search.split():
                qs = qs.filter(
                    Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(email__icontains=word)
                )
        qs = qs.order_by("last_name", "first_name", "id")[:limit]
        return Response([user_short(u) for u in qs])


class UserDetailView(APIView):
    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("users.manage")()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        user = get_user_or_404(pk)
        if user.pk != request.user.pk and not get_access_context(request.user).has_perm("users.view"):
            raise permission_denied()
        return Response(user_detail(request.user, user))

    @extend_schema(request=UserPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        ser = UserPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        _, warnings = services.update_user(request.user, target, ser.validated_data)
        data = user_detail(request.user, get_user_or_404(pk))
        if warnings:
            data["warnings"] = warnings
        return Response(data)


def assignment_payload(a):
    return {
        "id": a.pk,
        "role": {"code": a.role.code, "name": ROLE_NAME.get(a.role.code, a.role.name)},
        "scope_type": a.scope_type,
        "scope_id": a.scope_id,
        "valid_from": a.valid_from,
        "valid_to": a.valid_to,
        "created_at": a.created_at,
    }


class UserAssignmentsView(APIView):
    """Дополнительные роли пользователя с областью действия (ADR-004)."""

    def get_permissions(self):
        return [IsActiveAuthenticated()] if self.request.method == "GET" else [HasPerm("roles.manage")()]

    @extend_schema(responses={200: list})
    def get(self, request, pk):
        target = get_user_or_404(pk)
        if target.pk != request.user.pk and not get_access_context(request.user).has_perm("roles.manage"):
            raise permission_denied()
        qs = target.assignments.select_related("role")
        return Response([assignment_payload(a) for a in qs])

    @extend_schema(request=AssignmentSerializer, responses={201: dict})
    def post(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        ser = AssignmentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        a = services.add_assignment(request.user, target, ser.validated_data)
        return Response(assignment_payload(a), status=201)


class UserAssignmentDetailView(APIView):
    permission_classes = [HasPerm("roles.manage")]

    @extend_schema(responses={204: None})
    def delete(self, request, pk, assignment_id):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        a = target.assignments.select_related("role").filter(pk=assignment_id).first()
        if a is None:
            raise not_found()
        services.remove_assignment(request.user, target, a)
        return Response(status=204)


class UserSetActiveView(APIView):
    permission_classes = [HasPerm("users.manage")]

    @extend_schema(request=SetActiveSerializer, responses={200: dict})
    def post(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        ser = SetActiveSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        _, warnings, open_tasks = services.set_active(
            request.user, target, ser.validated_data["is_active"], ser.validated_data.get("reason", "")
        )
        data = user_detail(request.user, get_user_or_404(pk))
        if not ser.validated_data["is_active"]:
            data["open_tasks_count"] = open_tasks if open_tasks is not None else 0
        data["warnings"] = warnings
        return Response(data)


class UserResetPasswordView(APIView):
    permission_classes = [HasPerm("users.manage")]

    @extend_schema(request=ResetPasswordSerializer, responses={204: None})
    def post(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        ser = ResetPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.reset_password(request.user, target, ser.validated_data["new_password"])
        return Response(status=204)


class UserInviteView(APIView):
    permission_classes = [HasPerm("users.manage")]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        services.invite_user(request.user, target)
        return Response(status=204)


class UserAccessView(APIView):
    permission_classes = [HasPerm("roles.manage")]

    @extend_schema(request=AccessSerializer, responses={200: dict})
    def put(self, request, pk):
        target = get_user_or_404(pk)
        if not can_act_on_user(request.user, target):
            raise permission_denied()
        ser = AccessSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        _, warnings = services.change_access(
            request.user, target, ser.validated_data["role"], ser.validated_data["supervised_department_ids"]
        )
        data = user_detail(request.user, get_user_or_404(pk))
        if warnings:
            data["warnings"] = warnings
        return Response(data)


__all__ = ["ApiError", "conflict", "ROLE_RANK"]
