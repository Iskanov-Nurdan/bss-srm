import datetime as dt
import threading

import pytest
from asgiref.sync import sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.db import connection
from django.utils import timezone

from apps.common.utils import redis_client
from apps.notifications import consumers, ws
from apps.notifications.middleware import TicketAuthMiddleware
from apps.notifications.models import Notification
from apps.tasks.models import Task, TaskHistory, TaskReminder
from apps.tasks.tasks import mark_overdue, send_deadline_reminders
from config.routing import websocket_urlpatterns
from tests.helpers import new_task

app = TicketAuthMiddleware(URLRouter(websocket_urlpatterns))


def make_ticket(user):
    import secrets

    t = secrets.token_urlsafe(16)
    redis_client().set(f"ws_ticket:{t}", str(user.pk), ex=60)
    return t


async def connect(user=None, ticket=None):
    t = ticket or (await sync_to_async(make_ticket)(user))
    comm = WebsocketCommunicator(app, f"/ws/notifications/?ticket={t}")
    ok, _ = await comm.connect()
    return comm, t


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
async def test_ws_connect_unread_ping_and_events(world):
    await sync_to_async(Notification.objects.create)(
        recipient=world.emp_it, type="task_comment", title="x", payload={}
    )
    comm, ticket = await connect(world.emp_it)
    msg = await comm.receive_json_from()
    assert msg["type"] == "unread_count" and msg["data"]["count"] == 1
    await comm.send_json_to({"type": "ping"})
    assert (await comm.receive_json_from())["type"] == "pong"
    await comm.send_json_to({"type": "weird"})  # игнорируется
    await sync_to_async(ws.send_to_user)(world.emp_it.pk, "notification.created", {"id": "1"})
    assert (await comm.receive_json_from())["type"] == "notification.created"
    await comm.disconnect()
    # тикет одноразовый
    c2, _ = await connect(ticket=ticket)
    out = await c2.receive_output()
    assert out["type"] == "websocket.close" and out["code"] == 4401


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
async def test_ws_inactive_user_ticket_rejected(world):
    t = await sync_to_async(make_ticket)(world.emp_it)
    world.emp_it.is_active = False
    await sync_to_async(world.emp_it.save)()
    comm = WebsocketCommunicator(app, f"/ws/notifications/?ticket={t}")
    await comm.connect()
    assert (await comm.receive_output())["code"] == 4401


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
async def test_ws_dept_groups_and_isolation(world):
    """Заместитель (it, acc) получает dashboard.invalidate своих отделов, но не чужого (legal)."""
    comm, _ = await connect(world.deputy)
    await comm.receive_json_from()
    await sync_to_async(ws.send_to_department)(
        world.legal.pk, "dashboard.invalidate", {"department_ids": [str(world.legal.pk)]}
    )
    assert await comm.receive_nothing(timeout=0.3)
    await sync_to_async(ws.send_to_department)(
        world.acc.pk, "dashboard.invalidate", {"department_ids": [str(world.acc.pk)]}
    )
    assert (await comm.receive_json_from())["type"] == "dashboard.invalidate"
    await comm.disconnect()


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
async def test_ws_me_changed_and_session_revoked_close_codes(world):
    comm, _ = await connect(world.emp_it)
    await comm.receive_json_from()
    await sync_to_async(ws.send_to_user)(world.emp_it.pk, "me.changed", {})
    assert (await comm.receive_json_from())["type"] == "me.changed"
    assert (await comm.receive_output())["code"] == 4411
    comm2, _ = await connect(world.emp_it)
    await comm2.receive_json_from()
    await sync_to_async(ws.send_to_user)(world.emp_it.pk, "session.revoked", {})
    await comm2.receive_json_from()
    assert (await comm2.receive_output())["code"] == 4409


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
async def test_ws_idle_timeout(world, monkeypatch):
    monkeypatch.setattr(consumers, "IDLE_TIMEOUT", 0.2)
    comm, _ = await connect(world.emp_it)
    await comm.receive_json_from()
    out = await comm.receive_output(timeout=8)
    assert out["type"] == "websocket.close" and out["code"] == 4408


@pytest.mark.django_db
def test_task_changed_not_sent_to_removed_watcher(world, monkeypatch, django_capture_on_commit_callbacks):
    from apps.tasks import services

    sent = []
    from apps.tasks import events

    monkeypatch.setattr(events.ws, "send_to_user", lambda uid, t, d=None: sent.append((uid, t)))
    monkeypatch.setattr(events.ws, "send_to_department", lambda did, t, d=None: sent.append((did, t)))
    t = new_task(world, world.head_it, world.it, world.emp_it)
    services.add_watchers(world.head_it, t.pk, [world.emp_legal.pk])
    services.remove_watcher(world.head_it, t.pk, world.emp_legal.pk)
    sent.clear()
    with django_capture_on_commit_callbacks(execute=True):
        services.add_comment(world.head_it, t.pk, "hi")
    users = {s[0] for s in sent if s[1] == "task.changed"}
    assert world.emp_legal.pk not in users and world.emp_it.pk in users and world.it.pk in users
    assert any(s[1] == "dashboard.invalidate" and s[0] == world.it.pk for s in sent)


# ------------------------------------------------------------------ Beat
def due_task(world, **kw):
    t = new_task(world, world.head_it, world.it, world.emp_it, **kw)
    return t


@pytest.mark.django_db
def test_deadline_reminders_idempotent_and_redeadline(world):
    t = due_task(world)
    now = timezone.now()
    Task.objects.filter(pk=t.pk).update(
        remind_at=now - dt.timedelta(minutes=1), deadline=now + dt.timedelta(hours=20)
    )
    assert send_deadline_reminders() == 1
    assert send_deadline_reminders() == 0
    assert Notification.objects.filter(type="task_deadline_soon", recipient=world.emp_it).count() == 1
    assert TaskReminder.objects.filter(task=t, kind="deadline_soon").count() == 1
    # новый дедлайн -> новое напоминание
    Task.objects.filter(pk=t.pk).update(
        remind_at=now - dt.timedelta(minutes=1), deadline=now + dt.timedelta(hours=22)
    )
    assert send_deadline_reminders() == 1
    assert Notification.objects.filter(type="task_deadline_soon").count() == 2


@pytest.mark.django_db
def test_mark_overdue_idempotent_notifies_and_records(world):
    t = due_task(world)
    dl = timezone.now() - dt.timedelta(minutes=10)
    Task.objects.filter(pk=t.pk).update(deadline=dl, status="in_progress")
    assert mark_overdue() == 1
    assert mark_overdue() == 0
    h = TaskHistory.objects.get(task=t, event="overdue")
    assert h.occurred_at == dl and h.context["assignee_id"] == str(world.emp_it.pk)
    assert Task.objects.get(pk=t.pk).first_overdue_at == dl
    rec = {n.recipient_id for n in Notification.objects.filter(type="task_overdue")}
    assert rec == {world.emp_it.pk, world.head_it.pk}  # исполнитель, проверяющий (head), начальник отдела
    # продление и новая просрочка -> снова
    Task.objects.filter(pk=t.pk).update(deadline=timezone.now() - dt.timedelta(minutes=1))
    assert mark_overdue() == 1
    # paused не считается
    t2 = due_task(world)
    Task.objects.filter(pk=t2.pk).update(deadline=dl, status="paused")
    assert mark_overdue() == 0


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_mark_overdue_two_threads_single_notification(world):
    t = due_task(world)
    Task.objects.filter(pk=t.pk).update(
        deadline=timezone.now() - dt.timedelta(minutes=10), status="in_progress"
    )
    from django.core.cache import cache

    results = []

    def run():
        try:
            results.append(mark_overdue.run() if hasattr(mark_overdue, "run") else mark_overdue())
        finally:
            connection.close()

    ts = [threading.Thread(target=run) for _ in range(2)]
    [x.start() for x in ts]
    [x.join() for x in ts]
    cache.delete("lock:mark_overdue")
    assert TaskReminder.objects.filter(task=t, kind="overdue").count() == 1
    assert Notification.objects.filter(type="task_overdue", recipient=world.emp_it).count() == 1
    assert TaskHistory.objects.filter(task=t, event="overdue").count() == 1


@pytest.mark.django_db
def test_beat_redis_lock_prevents_parallel_run(world):
    from django.core.cache import cache

    cache.set("lock:mark_overdue", 1, 60)
    t = due_task(world)
    Task.objects.filter(pk=t.pk).update(
        deadline=timezone.now() - dt.timedelta(minutes=10), status="in_progress"
    )
    assert mark_overdue() == 0


# ------------------------------------------------------------------ immutability
@pytest.mark.django_db
def test_task_history_immutable_three_levels(world):
    from django.db import InternalError, ProgrammingError, transaction

    from apps.common.models import ImmutableError

    t = new_task(world, world.head_it, world.it, world.emp_it)
    h = TaskHistory.objects.filter(task=t).first()
    with pytest.raises(ImmutableError):
        TaskHistory.objects.filter(pk=h.pk).update(reason="x")
    with pytest.raises(ImmutableError):
        TaskHistory.objects.filter(pk=h.pk).delete()
    h.reason = "z"
    with pytest.raises(ImmutableError):
        h.save()
    with pytest.raises(ImmutableError):
        h.delete()
    with pytest.raises((InternalError, ProgrammingError)), transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("UPDATE tasks_taskhistory SET reason = 'raw' WHERE id = %s", [h.pk])
    with pytest.raises((InternalError, ProgrammingError)), transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("DELETE FROM tasks_taskhistory WHERE id = %s", [h.pk])


@pytest.mark.django_db
def test_audit_log_immutable_three_levels(world):
    from django.db import InternalError, ProgrammingError, transaction

    from apps.audit import services as audit
    from apps.common.models import ImmutableError

    row = audit.log("auth.login", None, world.emp_it, {})
    with pytest.raises(ImmutableError):
        type(row).objects.filter(pk=row.pk).update(action="x")
    row.action = "y"
    with pytest.raises(ImmutableError):
        row.save()
    with pytest.raises(ImmutableError):
        row.delete()
    with pytest.raises((InternalError, ProgrammingError)), transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("DELETE FROM audit_auditlog WHERE id = %s", [row.pk])


@pytest.mark.django_db
def test_task_number_sequence_unique(world):
    a = new_task(world, world.head_it, world.it)
    b = new_task(world, world.head_it, world.it)
    assert b.number == a.number + 1
