from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from apps.common.exceptions import ApiError

PORTAL_PREFIX = "/api/v1/portal/"
PORTAL_ALLOWED_ROUTES = {"auth-me", "auth-change-password"}


def _portal_allowed(request):
    if request.path.startswith(PORTAL_PREFIX):
        return True
    match = request._request.resolver_match
    return match is not None and match.url_name in PORTAL_ALLOWED_ROUTES


class CrmJWTAuthentication(JWTAuthentication):
    """Bearer access. Деактивированный пользователь отклоняется на каждом запросе (account_disabled)."""

    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None and result[0].is_portal and not _portal_allowed(request):
            # запрет по умолчанию: новый внутренний маршрут закрыт для портала без доработок
            raise ApiError(403, "portal_forbidden", "Раздел недоступен для этой учётной записи.")
        return result

    def get_validated_token(self, raw_token):
        try:
            return super().get_validated_token(raw_token)
        except InvalidToken:
            raise exceptions.AuthenticationFailed("Токен недействителен", code="token_invalid")

    def get_user(self, validated_token):
        from .models import User

        try:
            user_id = validated_token["user_id"]
        except KeyError:
            raise exceptions.AuthenticationFailed("Токен недействителен", code="token_invalid")
        try:
            user = User.objects.select_related("role", "profile__department").get(pk=user_id)
        except (User.DoesNotExist, ValueError, TokenError):
            raise exceptions.AuthenticationFailed("Токен недействителен", code="token_invalid")
        if not user.is_active:
            raise exceptions.AuthenticationFailed("Аккаунт деактивирован", code="account_disabled")
        return user
