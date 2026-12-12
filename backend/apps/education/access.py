"""Видимость обучения: только по разрешению и только в своих филиалах (OQ-02)."""

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import Enrollment, Group, Student


def _scoped(qs, user, view_perm, branch_lookup):
    scope = get_access_context(user).branches_for(view_perm)
    if scope is None:
        return qs
    return qs.filter(**{f"{branch_lookup}__in": scope})


def students_for(user):
    return _scoped(Student.objects.all(), user, "education.students.view", "branch_id")


def groups_for(user):
    return _scoped(Group.objects.all(), user, "education.groups.view", "branch_id")


def enrollments_for(user):
    qs = Enrollment.objects.all()
    scope = get_access_context(user).branches_for("education.enrollments.view")
    if scope is None:
        return qs
    return qs.filter(group__branch_id__in=scope, student__branch_id__in=scope)


def require_in_branch(user, code, branch_id):
    """Действие над записью: запись видима (иначе 404), но без права в её филиале - 403."""
    ctx = get_access_context(user)
    if not ctx.has_perm_in(code, branch_id=branch_id):
        raise permission_denied()


def get_or_404(qs, pk):
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj
