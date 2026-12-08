import datetime as dt
import uuid

import pytest
from django.core import mail
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import department_managers_for_notify, notify
from tests.helpers import client_for, make_user, new_task

N = "/api/v1/notifications/"


def mk(user, n=1, **kw):
    for i in range(n):
        Notification.objects.create(recipient=user, type="task_comment", title=f"n{i}", payload={}, **kw)


@pytest.mark.django_db
def test_list_filters_and_unread_count(world, api, django_assert_max_num_queries):
    mk(world.emp_it, 3)
    mk(world.emp_acc, 2)
    Notification.objects.filter(recipient=world.emp_it, title="n0").update(is_read=True)
    Notification.objects.create(recipient=world.emp_it, type="task_assigned", title="a", payload={})
    c = api(world.emp_it)
    c.get(N)
    with django_assert_max_num_queries(5):
        r = c.get(N)
    d = r.json()
    assert d["count"] == 4 and d["unread_count"] == 3 and d["results"][0]["created_at"]
    assert c.get(N + "?is_read=false").json()["count"] == 3
    assert c.get(N + "?type=task_assigned").json()["count"] == 1
    assert client_for().get(N).status_code == 401


@pytest.mark.django_db
def test_read_endpoint(world, api):
    mk(world.emp_it, 3)
    mk(world.emp_acc, 1)
    ids = [str(i) for i in Notification.objects.filter(recipient=world.emp_it).values_list("pk", flat=True)]
    foreign = str(Notification.objects.get(recipient=world.emp_acc).pk)
    c = api(world.emp_it)
    r = c.post(N + "read/", {"ids": ids[:1] + [foreign, str(uuid.uuid4())]}, format="json")
    assert r.status_code == 200 and r.json() == {"updated": 1, "unread_count": 2}
    assert c.post(N + "read/", {"ids": ids[:1]}, format="json").json()["updated"] == 0
    assert c.post(N + "read/", {"all": True}, format="json").json() == {"updated": 2, "unread_count": 0}
    assert not Notification.objects.get(recipient=world.emp_acc).is_read
    assert c.post(N + "read/", {}, format="json").status_code == 400
    assert c.post(N + "read/", {"ids": [str(uuid.uuid4())] * 101}, format="json").status_code == 400
    mk(world.emp_it, 2)
    cut = timezone.now() - dt.timedelta(days=1)
    assert c.post(N + "read/", {"all": True, "before": cut.isoformat()}, format="json").json()["updated"] == 0


@pytest.mark.django_db
def test_notify_dedup_no_side_effects(world, django_capture_on_commit_callbacks, monkeypatch):
    sent = []
    from apps.notifications import services

    monkeypatch.setattr(services, "send_to_user", lambda uid, t, d=None: sent.append((uid, t)))
    with django_capture_on_commit_callbacks(execute=True):
        a = notify([world.emp_it], "task_assigned", "t", "b", {"x": 1}, dedup_key="k1")
    assert len(a) == 1 and len(sent) == 1 and len(mail.outbox) == 1
    with django_capture_on_commit_callbacks(execute=True):
        b = notify([world.emp_it, world.emp_acc], "task_assigned", "t", "b", {}, dedup_key="k1")
    assert [x["recipient_id"] for x in b] == [world.emp_acc.pk]  # дубль для emp_it пропущен
    assert len(sent) == 2 and len(mail.outbox) == 2
    assert Notification.objects.filter(dedup_key="k1").count() == 2


@pytest.mark.django_db
def test_recipients_active_only_no_actor_and_email_flag(world, django_capture_on_commit_callbacks):
    world.emp_it2.is_active = False
    world.emp_it2.save()
    world.emp_acc.email_notifications = False
    world.emp_acc.save()
    with django_capture_on_commit_callbacks(execute=True):
        res = notify(
            [world.emp_it, world.emp_it2, world.emp_acc, world.emp_legal],
            "task_assigned",
            "t",
            actor=world.emp_legal,
        )
    assert {x["recipient_id"] for x in res} == {world.emp_it.pk, world.emp_acc.pk}
    assert [m.to[0] for m in mail.outbox] == [world.emp_it.email]  # emp_acc отключил email
    with django_capture_on_commit_callbacks(execute=True):
        notify([world.emp_it], "task_comment", "t")  # тип без email
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_department_managers_fallback_chain(world):
    assert department_managers_for_notify(world.it) == [world.head_it]
    world.head_it.is_active = False
    world.head_it.save()
    other = make_user("head2.it@corp.kg", "department_head", world.it)
    assert department_managers_for_notify(world.it) == [other]
    other.is_active = False
    other.save()
    assert department_managers_for_notify(world.it) == [world.deputy]
    world.deputy.is_active = False
    world.deputy.save()
    assert department_managers_for_notify(world.it) == [world.director]


@pytest.mark.django_db
def test_review_requested_falls_back_when_reviewer_inactive(world, api):
    from apps.tasks.models import Task

    t = new_task(world, world.head_it, world.it, world.emp_it)
    Task.objects.filter(pk=t.pk).update(reviewer=world.emp_it2)
    world.emp_it2.is_active = False
    world.emp_it2.save()
    client_for(world.emp_it).post(f"/api/v1/tasks/{t.pk}/transition/", {"action": "start"}, format="json")
    client_for(world.emp_it).post(f"/api/v1/tasks/{t.pk}/transition/", {"action": "submit"}, format="json")
    assert Notification.objects.filter(recipient=world.head_it, type="task_review_requested").count() == 1
    assert not Notification.objects.filter(recipient=world.emp_it2).exists()


@pytest.mark.django_db
def test_status_changed_recipients(world, api):
    t = new_task(world, world.emp_it, world.it, None)
    api(world.head_it).post(
        f"/api/v1/tasks/{t.pk}/transition/", {"action": "reject", "reason": "нет"}, format="json"
    )
    # постановщик и наблюдатель (он же) получают, автор действия - нет
    assert Notification.objects.filter(recipient=world.emp_it, type="task_status_changed").exists()
    assert not Notification.objects.filter(recipient=world.head_it, type="task_status_changed").exists()


@pytest.mark.django_db
def test_cleanup_task(world):
    from apps.notifications.tasks import cleanup

    mk(world.emp_it, 1, is_read=True, read_at=timezone.now() - dt.timedelta(days=200))
    mk(world.emp_it, 1, is_read=True, read_at=timezone.now())
    assert cleanup() == 1
