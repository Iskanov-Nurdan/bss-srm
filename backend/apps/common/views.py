import logging

from django.db import connection
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .utils import redis_client

logger = logging.getLogger(__name__)


def _json_error(status, code, message, details=None):
    return JsonResponse(
        {"error": {"code": code, "message": message, "details": details or {}}}, status=status
    )


def csrf_failure(request, reason=""):
    return _json_error(403, "csrf_failed", "CSRF-проверка не пройдена.")


def not_found_view(request, exception=None):
    return _json_error(404, "not_found", "Не найдено.")


def server_error_view(request):
    return _json_error(500, "server_error", "Внутренняя ошибка сервера")


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(responses={200: dict}, auth=[])
    def get(self, request):
        result = {"status": "ok", "db": "ok", "redis": "ok"}
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
        except Exception as e:  # noqa: BLE001
            logger.exception("health: db")
            result.update(status="degraded", db="error", error=f"db: {type(e).__name__}")
        try:
            redis_client().ping()
        except Exception as e:  # noqa: BLE001
            logger.exception("health: redis")
            result.update(status="degraded", redis="error")
            result.setdefault("error", f"redis: {type(e).__name__}")
        return Response(result, status=200 if result["status"] == "ok" else 503)
