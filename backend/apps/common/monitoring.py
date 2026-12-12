"""Трекинг ошибок (Sentry-совместимый, например GlitchTip). Включается только при заданном SENTRY_DSN.

Правила: без ПДн (send_default_pii=False, тело запроса/cookie/заголовки/query вырезаются), DSN только из env,
без SDK или без DSN приложение работает как раньше.
"""

import logging

logger = logging.getLogger(__name__)

_DROP_REQUEST_KEYS = ("data", "cookies", "headers", "query_string", "env")
_DROP_USER_KEYS = ("email", "username", "ip_address")


def scrub_event(event, hint=None):
    request = event.get("request")
    if isinstance(request, dict):
        for key in _DROP_REQUEST_KEYS:
            request.pop(key, None)
    user = event.get("user")
    if isinstance(user, dict):
        for key in _DROP_USER_KEYS:
            user.pop(key, None)
    return event


def init_sentry(*, dsn, environment="production", release="", traces_sample_rate=0.0):
    """Возвращает True, если трекер включён."""
    if not dsn:
        return False
    try:
        import sentry_sdk
        from sentry_sdk.integrations.celery import CeleryIntegration
        from sentry_sdk.integrations.django import DjangoIntegration
    except ImportError:
        logger.warning("SENTRY_DSN задан, но sentry-sdk не установлен: трекинг ошибок выключен")
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release or None,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        send_default_pii=False,
        traces_sample_rate=traces_sample_rate,
        before_send=scrub_event,
        max_request_body_size="never",
    )
    return True
