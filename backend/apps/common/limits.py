"""Списки без пагинации ограничены по размеру; обрезание никогда не должно быть молчаливым."""

from rest_framework.response import Response

TRUNCATED_HEADER = "X-Truncated"


def capped_response(items, limit, build):
    """Не больше `limit` элементов; при обрезании ставит `X-Truncated: <limit>`."""
    rows = list(items[: limit + 1])
    response = Response([build(x) for x in rows[:limit]])
    if len(rows) > limit:
        response[TRUNCATED_HEADER] = str(limit)
    return response
