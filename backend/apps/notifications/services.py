"""Создание уведомлений. notify() вызывается ВНУТРИ бизнес-транзакции; WS и email - только on_commit
и только для реально вставленных строк (ON CONFLICT DO NOTHING RETURNING)."""

import uuid

from django.db import connection, transaction
from django.utils import timezone
from psycopg.types.json import Jsonb

from apps.accounts.models import User

from .models import EMAIL_TYPES, Notification
from .ws import send_to_user

INSERT_SQL = """
INSERT INTO notifications_notification
    (id, recipient_id, type, title, body, payload, is_read, read_at, dedup_key, created_at)
VALUES (%s, %s, %s, %s, %s, %s, false, NULL, %s, %s)
ON CONFLICT (recipient_id, dedup_key) WHERE dedup_key IS NOT NULL DO NOTHING
RETURNING id
"""


def serialize_notification(n):
    return {
        "id": str(n["id"]),
        "type": n["type"],
        "title": n["title"],
        "body": n["body"],
        "payload": n["payload"],
        "is_read": False,
        "read_at": None,
        "created_at": n["created_at"].strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }


def _dispatch(inserted):
    from .tasks import send_email_notification

    for n in inserted:
        send_to_user(n["recipient_id"], "notification.created", serialize_notification(n))
        if n["email"]:
            send_email_notification.delay(str(n["id"]))


def notify(recipients, type, title, body="", payload=None, dedup_key=None, actor=None):
    """Возвращает список реально вставленных уведомлений (dict)."""
    ids = []
    for r in recipients:
        rid = getattr(r, "pk", r)
        if rid not in ids:
            ids.append(rid)
    if actor is not None:
        actor_id = getattr(actor, "pk", actor)
        ids = [i for i in ids if i != actor_id]
    if not ids:
        return []
    users = {u.pk: u for u in User.objects.filter(pk__in=ids, is_active=True)}
    payload = payload or {}
    inserted = []
    with connection.cursor() as cur:
        for rid in ids:
            user = users.get(rid)
            if user is None:
                continue
            nid = uuid.uuid4()
            now = timezone.now()
            cur.execute(INSERT_SQL, [nid, rid, type, title[:255], body, Jsonb(payload), dedup_key, now])
            if cur.fetchone() is None:
                continue
            inserted.append(
                {
                    "id": nid,
                    "recipient_id": rid,
                    "type": type,
                    "title": title[:255],
                    "body": body,
                    "payload": payload,
                    "created_at": now,
                    "email": type in EMAIL_TYPES and user.email_notifications,
                }
            )
    if inserted:
        transaction.on_commit(lambda: _dispatch(inserted))
    return inserted


def unread_count(user):
    return Notification.objects.filter(recipient=user, is_read=False).count()


def department_managers_for_notify(dept):
    """Цепочка фолбэков: head -> head-ы отдела -> deputy с этим отделом -> директора."""
    dept_id = getattr(dept, "pk", dept)
    from apps.organizations.models import Department

    d = Department.objects.select_related("head").filter(pk=dept_id).first()
    if d and d.head and d.head.is_active:
        return [d.head]
    heads = list(
        User.objects.filter(is_active=True, role__code="department_head", profile__department_id=dept_id)
    )
    if heads:
        return heads
    deputies = list(
        User.objects.filter(is_active=True, role__code="deputy_director", scopes__department_id=dept_id)
    )
    if deputies:
        return deputies
    return list(User.objects.filter(is_active=True, role__code="director"))
