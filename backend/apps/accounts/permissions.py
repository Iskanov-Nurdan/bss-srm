from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.common.exceptions import ApiError, permission_denied

from .scopes import get_access_context

# Пока must_change_password=true разрешены только эти маршруты (ARCHITECTURE §13)
PASSWORD_CHANGE_WHITELIST = {
    "auth-refresh",
    "auth-logout",
    "auth-me",
    "auth-change-password",
    "auth-ws-ticket",
    "organization",
    "health",
    "user-avatar",
}


class IsActiveAuthenticated(BasePermission):
    """Аутентифицированный активный пользователь + шлюз must_change_password."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.must_change_password:
            match = getattr(request, "resolver_match", None) or getattr(
                request._request, "resolver_match", None
            )
            name = match.url_name if match else None
            allowed = name in PASSWORD_CHANGE_WHITELIST
            if name in ("organization", "user-avatar") and request.method not in SAFE_METHODS:
                allowed = False
            if not allowed:
                raise ApiError(403, "password_change_required", "Необходимо сменить временный пароль.")
        return True


def HasPerm(codename):
    """Фабрика permission-класса: роль даёт codename."""

    class _HasPerm(IsActiveAuthenticated):
        def has_permission(self, request, view):
            if not super().has_permission(request, view):
                return False
            if not get_access_context(request.user).has_perm(codename):
                raise permission_denied()
            return True

    _HasPerm.__name__ = f"HasPerm_{codename.replace('.', '_')}"
    return _HasPerm
