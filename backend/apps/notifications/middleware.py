"""TicketAuthMiddleware: одноразовый тикет (GETDEL через redis-py) -> пользователь в scope."""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware

from apps.common.utils import redis_client

TICKET_PREFIX = "ws_ticket:"


def consume_ticket(ticket):
    """Атомарно забирает тикет. Возвращает user_id или None."""
    if not ticket:
        return None
    try:
        return redis_client().getdel(f"{TICKET_PREFIX}{ticket}")
    except Exception:  # noqa: BLE001
        return None


@database_sync_to_async
def _get_user(user_id):
    from django.db import close_old_connections

    from apps.accounts.models import User

    close_old_connections()
    if not user_id:
        return None
    try:
        return User.objects.select_related("role", "profile").filter(pk=user_id, is_active=True).first()
    except Exception:  # noqa: BLE001
        return None


class TicketAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        qs = parse_qs(scope.get("query_string", b"").decode())
        ticket = (qs.get("ticket") or [None])[0]
        from asgiref.sync import sync_to_async

        user_id = await sync_to_async(consume_ticket)(ticket)
        scope = dict(scope)
        scope["user"] = await _get_user(user_id)
        return await self.inner(scope, receive, send)
