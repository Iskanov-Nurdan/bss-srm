import ipaddress
import logging
import uuid
from functools import lru_cache

import redis
from django.conf import settings

logger = logging.getLogger(__name__)


def _valid_ip(value):
    try:
        return str(ipaddress.ip_address(value))
    except (ValueError, TypeError):
        return None


def client_ip(request):
    """Единая функция определения IP клиента (throttle и аудит). nginx перезаписывает X-Forwarded-For."""
    req = getattr(request, "_request", request)
    xff = req.META.get("HTTP_X_FORWARDED_FOR")
    num_proxies = getattr(settings, "NUM_PROXIES", 1)
    if xff and num_proxies:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            idx = -num_proxies if len(parts) >= num_proxies else 0
            return _valid_ip(parts[idx]) or _valid_ip(req.META.get("REMOTE_ADDR"))
    return _valid_ip(req.META.get("REMOTE_ADDR"))


@lru_cache(maxsize=4)
def _client_for(url):
    return redis.Redis.from_url(url, decode_responses=True)


def redis_client():
    """Прямой клиент redis-py (db1): GETDEL, INCR/DECR и т.п."""
    return _client_for(settings.REDIS_CACHE_URL)


def parse_uuid_list(value):
    """'a,b,c' -> [UUID...]; невалидные значения отбрасываются."""
    out = []
    for part in (value or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(uuid.UUID(part))
        except ValueError:
            continue
    return out


def parse_csv(value):
    return [p.strip() for p in (value or "").split(",") if p.strip()]
