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
    """Публичный health-check. Деталей ошибок не отдаёт (SEC-10): только статус компонентов; причина - в логах."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(responses={200: dict}, auth=[])
    def get(self, request):
        result = {"status": "ok", "db": "ok", "redis": "ok", "outbox": "ok", "outbox_stuck": 0}
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
        except Exception:  # noqa: BLE001
            logger.exception("health: db")
            result.update(status="degraded", db="error", outbox="error")
        else:
            try:
                from apps.platform_events.services import stuck_count

                stuck = stuck_count()
                result["outbox_stuck"] = stuck
                if stuck:
                    # Не «degraded»: 503 перезапускал бы контейнер, а проблема в обработчиках/воркере.
                    result["outbox"] = "stuck"
            except Exception:  # noqa: BLE001
                logger.exception("health: outbox")
                result["outbox"] = "error"
        try:
            redis_client().ping()
        except Exception:  # noqa: BLE001
            logger.exception("health: redis")
            result.update(status="degraded", redis="error")
        return Response(result, status=200 if result["status"] == "ok" else 503)
