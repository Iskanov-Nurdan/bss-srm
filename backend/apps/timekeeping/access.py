"""Область действия для рабочего времени (WORKFORCE §3.4). Видимость строится по отделам через accounts.scopes."""

from django.db.models import Q

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied


def _dept_q(ctx, ids):
    q = Q(profile__department_id__in=ids)
    if ctx.is_org_wide:
        q |= Q(profile__department__isnull=True)
    return q


def managed_users_q(actor):
    ctx = get_access_context(actor)
    return _dept_q(ctx, ctx.managed)


def visible_users_q(actor):
    ctx = get_access_context(actor)
    return _dept_q(ctx, ctx.visible | ctx.managed)


def users_in_scope(actor, perm):
    """Пользователи, над которыми actor может действовать с правом perm (плюс он сам для чтения)."""
    ctx = get_access_context(actor)
    if not ctx.has_perm(perm):
        return User.objects.filter(pk=actor.pk)
    q = visible_users_q(actor) if perm == "timesheet.view" else managed_users_q(actor)
    return User.objects.filter(q | Q(pk=actor.pk))


def can_read_user(actor, target):
    if actor.pk == target.pk:
        return True
    ctx = get_access_context(actor)
    for perm in (
        "timesheet.view",
        "schedules.manage",
        "timesheet.manage",
        "overtime.approve",
        "absences.approve",
    ):
        if ctx.has_perm(perm) and users_in_scope(actor, perm).filter(pk=target.pk).exists():
            return True
    return False


def can_manage_user(actor, target, perm, *, allow_self=True):
    ctx = get_access_context(actor)
    if not ctx.has_perm(perm):
        return False
    if target.pk == actor.pk:
        return allow_self
    return User.objects.filter(managed_users_q(actor), pk=target.pk).exists()


def require_manage(actor, target, perm, *, allow_self=True):
    """Невидимый пользователь -> 404, видимый без права -> 403."""
    if can_manage_user(actor, target, perm, allow_self=allow_self):
        return
    if can_read_user(actor, target):
        raise permission_denied()
    raise not_found()


def get_user_or_404(actor, user_id):
    u = User.objects.select_related("profile__department", "role").filter(pk=user_id).first()
    if u is None or not can_read_user(actor, u):
        raise not_found("Сотрудник не найден.")
    return u
