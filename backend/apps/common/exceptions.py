"""Единый формат ошибок: {"error": {"code", "message", "details"}}."""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions as drf_exc
from rest_framework import status
from rest_framework.response import Response

logger = logging.getLogger(__name__)


class ApiError(drf_exc.APIException):
    """Ошибка API с машинным кодом. details - плоский {путь: [сообщения]}."""

    def __init__(self, status_code, code, message, details=None, headers=None):
        super().__init__(message, code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        self.headers = headers or {}


def not_found(message="Не найдено."):
    return ApiError(404, "not_found", message)


def permission_denied(message="Недостаточно прав для этого действия."):
    return ApiError(403, "permission_denied", message)


def validation_error(details, message="Проверьте введённые данные"):
    if isinstance(details, str):
        details = {"non_field_errors": [details]}
    return ApiError(400, "validation_error", message, details)


def conflict(message, code="conflict", details=None):
    return ApiError(409, code, message, details)


def _messages(value):
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return [str(value)]


def flatten_errors(detail, prefix=""):
    """Приводит вложенные ошибки DRF к плоским точечным путям (grants.0.level)."""
    out = {}

    def add(path, msgs):
        out.setdefault(path or "non_field_errors", []).extend(msgs)

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "non_field_errors":
                    sub = path
                else:
                    sub = f"{path}.{key}" if path else str(key)
                if key == "non_field_errors":
                    add(sub, _messages(value))
                else:
                    walk(value, sub)
        elif isinstance(node, (list, tuple)):
            if all(not isinstance(i, (dict, list, tuple)) for i in node):
                add(path, [str(i) for i in node])
            else:
                for idx, item in enumerate(node):
                    sub = f"{path}.{idx}" if path else str(idx)
                    if isinstance(item, (dict, list, tuple)):
                        if not item:
                            continue
                        walk(item, sub)
                    else:
                        add(sub, [str(item)])
        else:
            add(path, [str(node)])

    walk(detail, prefix)
    return out


def error_response(status_code, code, message, details=None, headers=None):
    resp = Response(
        {"error": {"code": code, "message": message, "details": details or {}}}, status=status_code
    )
    for k, v in (headers or {}).items():
        resp[k] = v
    return resp


def api_exception_handler(exc, context):
    if isinstance(exc, ApiError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details, exc.headers)
    if isinstance(exc, (Http404, drf_exc.NotFound)):
        return error_response(404, "not_found", "Не найдено.")
    if isinstance(exc, DjangoValidationError):
        # ORM отвергает значение неверного типа (например, `?company=abc`): это ошибка клиента, а не 500.
        return error_response(
            400, "validation_error", "Проверьте введённые данные", {"query": ["Некорректное значение."]}
        )
    if isinstance(exc, drf_exc.ValidationError):
        return error_response(
            400, "validation_error", "Проверьте введённые данные", flatten_errors(exc.detail)
        )
    if isinstance(exc, drf_exc.Throttled):
        retry = int(exc.wait or 1)
        return error_response(
            429,
            "throttled",
            "Слишком много запросов. Повторите позже.",
            {"retry_after": retry},
            {"Retry-After": str(retry)},
        )
    if isinstance(exc, drf_exc.NotAuthenticated):
        return error_response(401, "not_authenticated", "Требуется авторизация.")
    if isinstance(exc, drf_exc.AuthenticationFailed):
        code = getattr(exc.detail, "code", None)
        if code in ("account_disabled", "invalid_credentials", "refresh_invalid", "token_invalid"):
            msg = {
                "account_disabled": "Аккаунт деактивирован.",
                "invalid_credentials": "Неверный email или пароль.",
                "refresh_invalid": "Сессия истекла. Войдите заново.",
                "token_invalid": "Токен недействителен или истёк.",
            }[code]
            return error_response(401, code, msg)
        return error_response(401, "token_invalid", "Токен недействителен или истёк.")
    if isinstance(exc, (drf_exc.PermissionDenied, DjangoPermissionDenied)):
        return error_response(403, "permission_denied", "Недостаточно прав для этого действия.")
    if isinstance(exc, drf_exc.MethodNotAllowed):
        return error_response(405, "method_not_allowed", "Метод не поддерживается.")
    if isinstance(exc, (drf_exc.ParseError, drf_exc.UnsupportedMediaType)):
        return error_response(
            400,
            "validation_error",
            "Проверьте введённые данные",
            {"non_field_errors": ["Некорректное тело запроса."]},
        )
    if isinstance(exc, drf_exc.APIException):
        return error_response(exc.status_code, "error", str(exc.detail))
    return None


def csrf_error():
    return ApiError(status.HTTP_403_FORBIDDEN, "csrf_failed", "CSRF-проверка не пройдена.")
