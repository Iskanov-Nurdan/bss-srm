"""Права обучения учитывают дополнительные назначения с областью: право может действовать только в филиале."""

from apps.accounts.permissions import IsActiveAuthenticated
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import permission_denied


def has_perm_anywhere(user, codename):
    """Право есть у основной роли или хотя бы у одного назначения (в любой области)."""
    ctx = get_access_context(user)
    return ctx.has_perm(codename) or bool(ctx.branches_for(codename) is None or ctx.branches_for(codename))


def HasPerm(codename):  # noqa: N802 - фабрика, как в apps.accounts.permissions
    class _HasPerm(IsActiveAuthenticated):
        def has_permission(self, request, view):
            if not super().has_permission(request, view):
                return False
            if not has_perm_anywhere(request.user, codename):
                raise permission_denied()
            return True

    _HasPerm.__name__ = f"HasPerm_{codename.replace('.', '_')}"
    return _HasPerm
