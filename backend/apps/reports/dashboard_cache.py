"""Версии кэша dashboard по отделам: при событиях задач версии затронутых отделов увеличиваются."""

from django.core.cache import cache


def dept_versions(dept_ids):
    ids = sorted(str(i) for i in dept_ids)
    try:
        got = cache.get_many([f"dash:v:{i}" for i in ids])
    except Exception:  # noqa: BLE001
        return "x"
    return ",".join(str(got.get(f"dash:v:{i}", 0)) for i in ids)


def bump(dept_ids):
    for i in {str(i) for i in dept_ids if i}:
        try:
            cache.add(f"dash:v:{i}", 0, timeout=None)
            cache.incr(f"dash:v:{i}")
        except Exception:  # noqa: BLE001
            pass
