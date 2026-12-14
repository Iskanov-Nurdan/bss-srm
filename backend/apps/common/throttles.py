"""Простые throttles с фиксированным окном на cache (Redis db1). Лимиты читаются из settings в момент запроса."""

import time

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import Throttled
from rest_framework.throttling import BaseThrottle

from .utils import client_ip


def hit(scope, ident, limit=None, window=None):
    """Регистрирует обращение. Возвращает (разрешено, retry_after)."""
    cfg_limit, cfg_window = settings.THROTTLE_RATES[scope]
    limit = limit or cfg_limit
    window = window or cfg_window
    now = time.time()
    bucket = int(now // window)
    key = f"throttle:{scope}:{ident}:{bucket}"
    if cache.add(key, 1, timeout=window + 1):
        count = 1
    else:
        try:
            count = cache.incr(key)
        except ValueError:  # ключ истёк или кэш очищен между add и incr - не 500, а новое окно
            cache.set(key, 1, timeout=window + 1)
            count = 1
    if count > limit:
        return False, max(1, int(window - (now % window)))
    return True, 0


class ScopedThrottle(BaseThrottle):
    scope = None

    def get_ident(self, request):
        return client_ip(request)

    def allow_request(self, request, view):
        ok, wait = hit(self.scope, self.get_ident(request))
        self._wait = wait
        return ok

    def wait(self):
        return getattr(self, "_wait", None)


class UserRateThrottle(ScopedThrottle):
    """600/мин на пользователя (для анонимов - по IP)."""

    scope = "user"

    def get_ident(self, request):
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            return f"u:{user.pk}"
        return f"ip:{client_ip(request)}"


class LoginIPThrottle(ScopedThrottle):
    scope = "login_ip"


class RefreshThrottle(ScopedThrottle):
    scope = "refresh"


class PasswordLinkThrottle(ScopedThrottle):
    scope = "password_link_ip"


class AvatarThrottle(ScopedThrottle):
    scope = "avatar"


def _failure_keys(email, ip):
    """(ключ, scope): пара email+IP и общий счётчик email против подбора с множества адресов."""
    email = email.lower()
    return (
        (f"login_fail:{email}:{ip}", "login_email_fail"),
        (f"login_fail_total:{email}", "login_email_total_fail"),
    )


def check_email_failures(email, ip):
    """Чужие неудачные попытки не запирают владельца: основной лимит действует на пару email+IP."""
    for key, scope in _failure_keys(email, ip):
        limit, window = settings.THROTTLE_RATES[scope]
        if (cache.get(key) or 0) >= limit:
            raise Throttled(wait=window)


def register_email_failure(email, ip):
    for key, scope in _failure_keys(email, ip):
        _, window = settings.THROTTLE_RATES[scope]
        cache.add(key, 0, timeout=window)
        cache.incr(key)


def reset_email_failures(email, ip):
    cache.delete_many([key for key, _ in _failure_keys(email, ip)])
