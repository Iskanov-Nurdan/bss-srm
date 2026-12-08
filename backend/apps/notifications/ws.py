"""Отправка событий в WebSocket (группы user_<id> и dept_<id>). Ошибки Redis не ломают бизнес-операцию."""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

logger = logging.getLogger(__name__)


def envelope(type_, data=None):
    return {"type": type_, "ts": timezone.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ"), "data": data or {}}


def group_send(group, type_, data=None):
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(group, {"type": "ws.event", "payload": envelope(type_, data)})
    except Exception:  # noqa: BLE001
        logger.exception("WS group_send failed: %s %s", group, type_)


def send_to_user(user_id, type_, data=None):
    group_send(f"user_{user_id}", type_, data)


def send_to_department(department_id, type_, data=None):
    group_send(f"dept_{department_id}", type_, data)
