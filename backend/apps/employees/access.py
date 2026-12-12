"""Видимость кадровых данных. HR-менеджер и директор видят всю организацию; начальник отдела - свой отдел;
остальные (сотрудник) - только свои чек-листы. Невидимое - 404, видимое без права на действие - 403."""

from django.db.models import Q

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import ChecklistKind, ChecklistRun, ChecklistTemplate, Position

HR_MANAGER = "hr_manager"
HEAD = "department_head"


def _org_wide(ctx, code):
    return ctx.is_org_wide or ctx.role_code == HR_MANAGER or ctx.branches_for(code) is None


def _departments(ctx, code):
    """Отделы, где у пользователя есть право: управляемые начальником и отделы назначений."""
    out = set(ctx.managed) if ctx.role_code == HEAD else set()
    for g in ctx.grants:
        if code in g.permissions and g.organization is False and ctx.role_code == HEAD:
            out |= set(g.departments)
    return out


def positions_for(user):
    ctx = get_access_context(user)
    code = "hr.positions.view"
    if not ctx.has_perm(code):
        return Position.objects.none()
    if _org_wide(ctx, code):
        return Position.objects.all()
    return Position.objects.filter(department_id__in=_departments(ctx, code))


def templates_for(user):
    ctx = get_access_context(user)
    kinds = [k for k in ChecklistKind.values if ctx.has_perm(f"hr.{k}.view") and _org_wide(ctx, f"hr.{k}.view")]
    return ChecklistTemplate.objects.filter(kind__in=kinds)


def view_code(kind):
    return f"hr.{kind}.view"


def runs_for(user):
    """Чек-листы, видимые пользователю: по каждому виду - своя область."""
    ctx = get_access_context(user)
    q = Q(pk__in=[])
    for kind in ChecklistKind.values:
        code = view_code(kind)
        if not ctx.has_perm(code):
            continue
        if _org_wide(ctx, code):
            q |= Q(kind=kind)
        elif ctx.role_code == HEAD:
            q |= Q(kind=kind, user__profile__department_id__in=_departments(ctx, code))
        elif kind == ChecklistKind.ONBOARDING:
            q |= Q(kind=kind, user_id=user.pk)
    return ChecklistRun.objects.filter(q)


def can_act_on_run(user, code, run):
    """Право на действие над видимым чек-листом: в организации, либо начальник - над своим отделом."""
    ctx = get_access_context(user)
    if not ctx.has_perm(code):
        return False
    if _org_wide(ctx, code):
        return True
    if ctx.role_code == HEAD:
        dept = getattr(getattr(run.user, "profile", None), "department_id", None)
        return dept in _departments(ctx, code)
    return False


def require_run(user, action, run):
    if not can_act_on_run(user, f"hr.{run.kind}.{action}", run):
        raise permission_denied()


def require_org(user, code):
    """Действия без привязки к отделу (должности, шаблоны) - только в области всей организации."""
    ctx = get_access_context(user)
    if not (ctx.has_perm(code) and _org_wide(ctx, code)):
        raise permission_denied()


def get_or_404(qs, pk):
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj
