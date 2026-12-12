"""Auth: login, refresh (cookie + CSRF + ротация с grace-окном), logout, me, change-password, ws-ticket."""

import datetime as dt
import secrets

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenBackendError, TokenError
from rest_framework_simplejwt.state import token_backend
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit import services as audit
from apps.common.exceptions import ApiError, csrf_error, validation_error
from apps.common.throttles import (
    LoginIPThrottle,
    PasswordLinkThrottle,
    RefreshThrottle,
    check_email_failures,
    hit,
    register_email_failure,
    reset_email_failures,
)
from apps.common.utils import client_ip, redis_client

from .models import User
from .serializers import MePatchSerializer, build_me
from .services import check_password_strength, revoke_user_tokens, set_password_by_link
from .tasks import send_password_reset_email

DUMMY_HASH = "pbkdf2_sha256$600000$dummy$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


def _access_payload(refresh):
    access = refresh.access_token
    exp = dt.datetime.fromtimestamp(access["exp"], tz=dt.UTC)
    return str(access), exp.strftime("%Y-%m-%dT%H:%M:%SZ")


def set_auth_cookies(request, response, refresh_str):
    secure = settings.AUTH_COOKIE_SECURE
    response.set_cookie(
        settings.AUTH_COOKIE_NAME,
        refresh_str,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path=settings.AUTH_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="Strict",
    )
    req = request._request
    get_token(req)
    secret = req.META.get("CSRF_COOKIE") or ""
    response.set_cookie(
        "csrftoken", secret, max_age=60 * 60 * 24 * 7, path="/", secure=secure, samesite="Strict"
    )


def clear_auth_cookies(response):
    response.delete_cookie(settings.AUTH_COOKIE_NAME, path=settings.AUTH_COOKIE_PATH, samesite="Strict")


def enforce_csrf(request):
    """CSRF для cookie-эндпоинтов (X-CSRFToken == cookie csrftoken, Origin по CSRF_TRUSTED_ORIGINS)."""
    check = CsrfViewMiddleware(lambda r: None)
    req = request._request
    check.process_request(req)
    reason = check.process_view(req, None, (), {})
    if reason is not None:
        raise csrf_error()


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginIPThrottle]

    @extend_schema(request=LoginSerializer, responses={200: dict}, auth=[])
    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        password = ser.validated_data["password"]
        ip = client_ip(request)
        check_email_failures(email, ip)
        user = User.objects.select_related("role", "profile__department").filter(email__iexact=email).first()
        if user is None:
            check_password(password, DUMMY_HASH)
            return self._fail(email)
        if not user.check_password(password):
            return self._fail(email)
        if not user.is_active:
            raise ApiError(401, "account_disabled", "Аккаунт деактивирован.")
        reset_email_failures(email, ip)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        audit.log("auth.login", user, user, {})
        refresh = RefreshToken.for_user(user)
        access, exp = _access_payload(refresh)
        resp = Response({"access": access, "access_expires_at": exp, "user": build_me(user)})
        set_auth_cookies(request, resp, str(refresh))
        return resp

    def _fail(self, email):
        register_email_failure(email, client_ip(self.request))
        audit.log("auth.login_failed", None, None, {"email": email}, object_type="auth")
        raise ApiError(401, "invalid_credentials", "Неверный email или пароль.")


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [RefreshThrottle]

    @extend_schema(request=None, responses={200: dict}, auth=[])
    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_NAME)
        if not raw:
            raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
        try:
            payload = token_backend.decode(raw, verify=True)
        except TokenBackendError:
            raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
        if payload.get("token_type") != "refresh":
            raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
        user = (
            User.objects.select_related("role", "profile__department")
            .filter(pk=payload.get("user_id"))
            .first()
        )
        if user is None:
            raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
        if not user.is_active:
            raise ApiError(401, "account_disabled", "Аккаунт деактивирован.")
        r = redis_client()
        grace_key = f"refresh_grace:{payload['jti']}"
        grace = r.get(grace_key)
        if grace:
            new_str = grace
        else:
            try:
                old = RefreshToken(raw)
            except TokenError:
                raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
            new = RefreshToken.for_user(user)
            old.blacklist()
            if r.set(grace_key, str(new), nx=True, ex=settings.REFRESH_GRACE_SECONDS):
                new_str = str(new)
            else:  # параллельный запрос успел раньше - используем его токен
                new_str = r.get(grace_key) or str(new)
        try:
            refresh_obj = RefreshToken(new_str)
        except TokenError:
            raise ApiError(401, "refresh_invalid", "Сессия истекла. Войдите заново.")
        access, exp = _access_payload(refresh_obj)
        resp = Response({"access": access, "access_expires_at": exp})
        set_auth_cookies(request, resp, new_str)
        return resp


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses={204: None}, auth=[])
    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_NAME)
        actor = None
        if raw:
            try:
                token = RefreshToken(raw)
                actor = User.objects.filter(pk=token.get("user_id")).first()
                token.blacklist()
            except (TokenError, TokenBackendError):
                pass
        if actor is not None:
            audit.log("auth.logout", actor, actor, {})
        resp = Response(status=204)
        clear_auth_cookies(resp)
        return resp


class MeView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response(build_me(request.user))

    @extend_schema(request=MePatchSerializer, responses={200: dict})
    def patch(self, request):
        ser = MePatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        user = request.user
        for f in ("first_name", "last_name", "middle_name", "email_notifications"):
            if f in data:
                setattr(user, f, data[f])
        user.save()
        if "phone" in data:
            user.profile.phone = data["phone"] or ""
            user.profile.save(update_fields=["phone"])
        return Response(build_me(user))


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)


class ChangePasswordView(APIView):
    @extend_schema(request=ChangePasswordSerializer, responses={204: None})
    def post(self, request):
        ser = ChangePasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(ser.validated_data["current_password"]):
            raise validation_error({"current_password": ["Неверный пароль."]})
        check_password_strength(ser.validated_data["new_password"], user, field="new_password")
        user.set_password(ser.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        current_jti = None
        raw = request.COOKIES.get(settings.AUTH_COOKIE_NAME)
        if raw:
            try:
                current_jti = token_backend.decode(raw, verify=True).get("jti")
            except TokenBackendError:
                pass
        revoke_user_tokens(user, except_jti=current_jti)
        audit.log("auth.password_changed", user, user, {})
        return Response(status=204)


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetView(APIView):
    """Ответ одинаков для существующего и несуществующего email."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordLinkThrottle]

    @extend_schema(request=PasswordResetSerializer, responses={202: None}, auth=[])
    def post(self, request):
        ser = PasswordResetSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        allowed, _ = hit("password_reset_email", email)
        if allowed:  # лишние письма на один адрес молча не отправляются
            send_password_reset_email.delay(email, client_ip(request))
        return Response(status=202)


class PasswordLinkSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=100)
    token = serializers.CharField(max_length=100)
    new_password = serializers.CharField(trim_whitespace=False)


class PasswordLinkConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordLinkThrottle]

    @extend_schema(request=PasswordLinkSerializer, responses={204: None}, auth=[])
    def post(self, request):
        ser = PasswordLinkSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        set_password_by_link(d["uid"], d["token"], d["new_password"])
        return Response(status=204)


class WsTicketView(APIView):
    @extend_schema(request=None, responses={201: dict})
    def post(self, request):
        ticket = secrets.token_urlsafe(32)
        redis_client().set(f"ws_ticket:{ticket}", str(request.user.pk), ex=60)
        return Response({"ticket": ticket, "expires_in": 60}, status=201)
