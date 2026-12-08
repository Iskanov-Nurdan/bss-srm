import pytest
from django.core.cache import cache

from tests.helpers import build_world, client_for


@pytest.fixture(autouse=True)
def _clean_cache():
    cache.clear()
    from apps.common.utils import redis_client

    try:
        redis_client().flushdb()
    except Exception:  # noqa: BLE001
        pass
    yield


@pytest.fixture
def world(db):
    return build_world()


@pytest.fixture
def api():
    return client_for


@pytest.fixture
def anon():
    return client_for()
