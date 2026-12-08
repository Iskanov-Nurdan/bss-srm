"""Единственный WebSocket-канал /ws/notifications/ (ARCHITECTURE §9, контракт §14)."""

import asyncio
import logging
import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import close_old_connections
from django.utils import timezone

from apps.accounts.scopes import get_access_context

logger = logging.getLogger(__name__)

IDLE_TIMEOUT = 90


@database_sync_to_async
def _load_state(user):
    close_old_connections()
    from apps.accounts.models import User
    from apps.notifications.models import Notification

    fresh = User.objects.select_related("role", "profile").filter(pk=user.pk, is_active=True).first()
    if fresh is None:
        return None
    ctx = get_access_context(fresh)
    unread = Notification.objects.filter(recipient=fresh, is_read=False).count()
    return {"dept_ids": [str(i) for i in ctx.visible], "unread": unread}


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    groups_joined: list

    async def connect(self):
        self.groups_joined = []
        self._idle_task = None
        user = self.scope.get("user")
        await self.accept()
        if user is None or not getattr(user, "is_authenticated", False):
            await self.close(code=4401)
            return
        state = await _load_state(user)
        if state is None:
            await self.close(code=4401)
            return
        self.user = user
        self.groups_joined = [f"user_{user.pk}"] + [f"dept_{d}" for d in state["dept_ids"]]
        for g in self.groups_joined:
            await self.channel_layer.group_add(g, self.channel_name)
        await self.send_json({"type": "unread_count", "ts": _ts(), "data": {"count": state["unread"]}})
        self._last_seen = time.monotonic()
        self._idle_task = asyncio.ensure_future(self._idle_watch())

    async def _idle_watch(self):
        try:
            while True:
                await asyncio.sleep(5 if IDLE_TIMEOUT < 30 else 15)
                if time.monotonic() - self._last_seen > IDLE_TIMEOUT:
                    await self.close(code=4408)
                    return
        except asyncio.CancelledError:
            pass

    async def disconnect(self, code):
        if self._idle_task:
            self._idle_task.cancel()
        for g in self.groups_joined:
            await self.channel_layer.group_discard(g, self.channel_name)

    async def receive_json(self, content, **kwargs):
        self._last_seen = time.monotonic()
        if isinstance(content, dict) and content.get("type") == "ping":
            await self.send_json({"type": "pong", "ts": _ts()})
        # другие типы игнорируются

    async def ws_event(self, event):
        payload = event["payload"]
        await self.send_json(payload)
        if payload["type"] == "me.changed":
            await self.close(code=4411)
        elif payload["type"] == "session.revoked":
            await self.close(code=4409)


def _ts():
    return timezone.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")
