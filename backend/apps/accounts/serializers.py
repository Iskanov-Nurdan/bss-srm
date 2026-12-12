from rest_framework import serializers

from apps.organizations.models import Organization

from .catalog import PERMISSION_CODES, ROLE_NAME
from .presenters import avatar_url, dept_short, org_payload, user_department, user_short
from .scopes import can_act_on_user, get_access_context


class MePatchSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
    email_notifications = serializers.BooleanField(required=False)

    def validate_middle_name(self, v):
        return v or ""


def build_me(user):
    ctx = get_access_context(user)
    profile = getattr(user, "profile", None)
    org = Organization.objects.get_solo()
    perms = [p for p in PERMISSION_CODES if p in ctx.permissions]
    return {
        "id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "middle_name": user.middle_name or None,
        "full_name": user.full_name,
        "avatar_url": avatar_url(user),
        "position": profile.position if profile else "",
        "department": user_department(user),
        "role": (
            {"code": "portal", "name": "Портал"}
            if user.is_portal
            else {"code": user.role.code, "name": user.role.name}
        ),
        "permissions": perms,
        "scoped_permissions": sorted(ctx.scoped_permissions),
        "role_rank": ctx.rank,
        "managed_department_ids": sorted(ctx.managed, key=str),
        "supervised_department_ids": sorted(ctx.supervised, key=str),
        "visible_department_ids": sorted(ctx.visible, key=str),
        "email_notifications": user.email_notifications,
        "must_change_password": user.must_change_password,
        "organization": org_payload(org),
    }


def can_see_sensitive(viewer, target):
    if viewer.pk == target.pk:
        return True
    ctx = get_access_context(viewer)
    if ctx.has_perm("users.manage"):
        return True
    dept = getattr(getattr(target, "profile", None), "department_id", None)
    return dept is not None and dept in ctx.managed


def user_list_item(u):
    data = user_short(u)
    data["role"] = {"code": u.role.code, "name": u.role.name}
    p = getattr(u, "profile", None)
    data["manager"] = user_short(p.manager) if p and p.manager_id else None
    return data


def _ref(obj):
    return {"id": obj.pk, "name": obj.name} if obj else None


def user_detail(viewer, u, supervised=None):
    p = getattr(u, "profile", None)
    ctx = get_access_context(viewer)
    sensitive = can_see_sensitive(viewer, u)
    if supervised is None:
        supervised = [s.department for s in u.scopes.select_related("department")]
    can_edit = ctx.has_perm("users.manage") and can_act_on_user(viewer, u)
    can_access = ctx.has_perm("roles.manage") and can_act_on_user(viewer, u)
    return {
        "id": u.pk,
        "email": u.email,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "middle_name": u.middle_name or None,
        "full_name": u.full_name_with_middle,
        "avatar_url": avatar_url(u),
        "position": p.position if p else "",
        "department": user_department(u),
        "company": _ref(p.company if p else None),
        "branch": _ref(p.branch if p else None),
        "manager": user_short(p.manager) if p and p.manager_id else None,
        "role": {"code": u.role.code, "name": ROLE_NAME.get(u.role.code, u.role.name), "rank": u.role.rank},
        "supervised_departments": [dept_short(d) for d in supervised],
        "is_active": u.is_active,
        "phone": (p.phone or None) if (p and sensitive) else None,
        "hire_date": p.hire_date if (p and sensitive) else None,
        "email_notifications": u.email_notifications,
        "last_login": u.last_login,
        "date_joined": u.date_joined,
        "deactivated_at": u.deactivated_at,
        "can_edit": can_edit,
        "invite_pending": bool(can_edit and u.is_active and not u.has_usable_password()),
        "can_manage_access": can_access,
    }


class UserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    position = serializers.CharField(max_length=150, required=False, allow_blank=True, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    company_id = serializers.UUIDField(required=False, allow_null=True)
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    manager_id = serializers.UUIDField(required=False, allow_null=True)
    role = serializers.CharField()
    supervised_department_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
    hire_date = serializers.DateField(required=False, allow_null=True)
    # без пароля сотрудник получает приглашение по почте и задаёт пароль сам
    password = serializers.CharField(trim_whitespace=False, required=False, allow_null=True)


class UserPatchSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, required=False)
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    position = serializers.CharField(max_length=150, required=False, allow_blank=True, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    company_id = serializers.UUIDField(required=False, allow_null=True)
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    manager_id = serializers.UUIDField(required=False, allow_null=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
    hire_date = serializers.DateField(required=False, allow_null=True)


class AssignmentSerializer(serializers.Serializer):
    role = serializers.CharField()
    scope_type = serializers.ChoiceField(choices=["organization", "company", "branch", "department"])
    scope_id = serializers.UUIDField(required=False, allow_null=True)
    valid_from = serializers.DateField(required=False, allow_null=True)
    valid_to = serializers.DateField(required=False, allow_null=True)


class SetActiveSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class ResetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(trim_whitespace=False)


class AccessSerializer(serializers.Serializer):
    role = serializers.CharField()
    supervised_department_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list
    )
