from unittest import mock

from django.conf import settings
from django.core.cache import cache

from apps.common.throttles import hit


def test_hit_counts_and_blocks_over_limit():
    assert hit("refresh", "ip:1.2.3.4", limit=2, window=60) == (True, 0)
    assert hit("refresh", "ip:1.2.3.4", limit=2, window=60) == (True, 0)
    ok, wait = hit("refresh", "ip:1.2.3.4", limit=2, window=60)
    assert ok is False
    assert 1 <= wait <= 60


def test_hit_survives_key_vanishing_between_add_and_incr():
    """Ключ истёк/кэш очищен между add и incr: раньше ValueError -> 500 на любом запросе."""
    with (
        mock.patch.object(cache, "add", return_value=False),
        mock.patch.object(cache, "incr", side_effect=ValueError("Key not found")),
    ):
        assert hit("user", "u:x", limit=5, window=60) == (True, 0)


def test_tests_use_isolated_redis_db():
    """pytest не должен трогать кэш живого dev-стека (db1)."""
    assert settings.CACHES["default"]["LOCATION"].endswith("/15")
    assert settings.REDIS_CACHE_URL.endswith("/15")
