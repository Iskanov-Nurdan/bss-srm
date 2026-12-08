import uuid

import pytest

from apps.tasks.models import Task, TaskHistory
from tests.helpers import future, idem, iso, new_task, pdf_file

T = "/api/v1/tasks/"


def create(client, world, **kw):
    payload = {"title": "Подготовить договор", "department_id": str(world.it.pk)}
    payload.update(kw)
    return client.post(T, payload, format="json", **idem())


# ------------------------------------------------------------- create
@pytest.mark.django_db
def test_create_requires_idempotency_key(world, api):
    r = api(world.head_it).post(T, {"title": "x", "department_id": str(world.it.pk)}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "idempotency_key_required"


@pytest.mark.django_db
def test_manager_creates_and_assigns(world, api):
    r = create(
        api(world.head_it),
        world,
        assignee_id=str(world.emp_it.pk),
        deadline=iso(future()),
        priority="high",
        co_assignee_ids=[str(world.emp_it2.pk)],
        complexity=3,
    )
    assert r.status_code == 201, r.json()
    d = r.json()
    assert d["status"] == "assigned" and d["number"] >= 1
    assert d["assignee"]["id"] == str(world.emp_it.pk)
    assert d["reviewer"]["id"] == str(world.head_it.pk)
    assert d["requires_review"] is True and d["is_request"] is False
    assert [u["id"] for u in d["co_assignees"]] == [str(world.emp_it2.pk)]
    assert d["permissions"]["can_assign"] is True
    t = Task.objects.get(pk=d["id"])
    assert t.first_assigned_at is not None
    events = list(TaskHistory.objects.filter(task=t).values_list("event", flat=True))
    assert "created" in events and "assigned" in events
    from apps.notifications.models import Notification

    assert Notification.objects.filter(recipient=world.emp_it, type="task_assigned").exists()
    assert Notification.objects.filter(recipient=world.emp_it2, type="task_assigned").exists()


@pytest.mark.django_db
def test_create_validation(world, api):
    c = api(world.head_it)
    r = c.post(T, {"department_id": str(world.it.pk)}, format="json", **idem())
    assert r.status_code == 400 and "title" in r.json()["error"]["details"]
    r = create(c, world, assignee_id=str(world.emp_it.pk))
    assert r.status_code == 400 and "deadline" in r.json()["error"]["details"]
    r = create(c, world, deadline="2020-01-01T00:00:00Z")
    assert r.status_code == 400 and "deadline" in r.json()["error"]["details"]
    r = create(c, world, assignee_id=str(world.emp_acc.pk), deadline=iso(future()))
    assert r.status_code == 400 and "assignee_id" in r.json()["error"]["details"]
    r = create(
        c, world, assignee_id=str(world.emp_it.pk), reviewer_id=str(world.emp_it.pk), deadline=iso(future())
    )
    assert r.status_code == 400 and "reviewer_id" in r.json()["error"]["details"]
    r = create(c, world, co_assignee_ids=[str(world.emp_it.pk), str(uuid.uuid4())])
    assert r.status_code == 400 and "co_assignee_ids.1" in r.json()["error"]["details"]
    r = create(c, world, complexity=9)
    assert r.status_code == 400 and "complexity" in r.json()["error"]["details"]


@pytest.mark.django_db
def test_employee_cannot_assign_others_but_personal_task_ok(world, api):
    c = api(world.emp_it)
    r = create(c, world, assignee_id=str(world.emp_it2.pk), deadline=iso(future()))
    assert r.status_code == 403
    r = create(c, world, assignee_id=str(world.emp_it.pk), deadline=iso(future()))
    assert r.status_code == 201
    assert r.json()["requires_review"] is False and r.json()["status"] == "assigned"


@pytest.mark.django_db
def test_employee_proposal_to_own_head_and_request_to_other_dept(world, api):
    from apps.notifications.models import Notification

    r = create(api(world.emp_it), world)
    assert r.status_code == 201
    d = r.json()
    assert d["status"] == "new" and d["is_request"] is False
    assert [w["id"] for w in d["watchers"]] == [str(world.emp_it.pk)]
    assert Notification.objects.filter(recipient=world.head_it, type="request_received").count() == 1
    r = create(api(world.emp_it), world, department_id=str(world.legal.pk))
    assert r.status_code == 201 and r.json()["is_request"] is True
    assert Notification.objects.filter(recipient=world.head_legal, type="request_received").count() == 1


@pytest.mark.django_db
def test_director_task_is_never_request_and_notifies_head(world, api):
    from apps.notifications.models import Notification

    r = create(api(world.director), world, department_id=str(world.acc.pk))
    assert r.status_code == 201 and r.json()["is_request"] is False and r.json()["source_department"] is None
    assert Notification.objects.filter(recipient=world.head_acc, type="request_received").exists()
    n0 = Notification.objects.filter(type="request_received").count()
    create(api(world.head_it), world)
    assert Notification.objects.filter(type="request_received").count() == n0


@pytest.mark.django_db
def test_observer_cannot_create(world, api):
    assert create(api(world.observer), world).status_code == 403


@pytest.mark.django_db
def test_idempotent_replay_and_conflict(world, api):
    c = api(world.head_it)
    key = str(uuid.uuid4())
    body = {"title": "Одна", "department_id": str(world.it.pk)}
    r1 = c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    r2 = c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r1.status_code == r2.status_code == 201
    assert r2["Idempotent-Replayed"] == "true" and r1.json()["id"] == r2.json()["id"]
    assert Task.objects.filter(title="Одна").count() == 1
    r3 = c.post(T, {**body, "title": "Другая"}, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r3.status_code == 409 and r3.json()["error"]["code"] == "idempotency_conflict"


@pytest.mark.django_db
def test_idempotency_key_reusable_after_400_and_per_endpoint(world, api):
    c = api(world.head_it)
    key = str(uuid.uuid4())
    r = c.post(T, {"title": "", "department_id": str(world.it.pk)}, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r.status_code == 400
    r = c.post(
        T, {"title": "Исправлено", "department_id": str(world.it.pk)}, format="json", HTTP_IDEMPOTENCY_KEY=key
    )
    assert r.status_code == 201
    task_id = r.json()["id"]
    r = c.post(f"{T}{task_id}/comments/", {"body": "hi"}, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r.status_code == 201


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_idempotent_requests_create_one_task(world, api):
    import threading

    from django.db import connection

    key = str(uuid.uuid4())
    results = []

    def worker():
        try:
            c = api(world.head_it)
            r = c.post(
                T,
                {"title": "Parallel", "department_id": str(world.it.pk)},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )
            results.append(r.status_code)
        finally:
            connection.close()

    ts = [threading.Thread(target=worker) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == [201, 201]
    assert Task.objects.filter(title="Parallel").count() == 1


# ------------------------------------------------------------- visibility
@pytest.mark.django_db
def test_visibility_matrix(world, api):
    from apps.tasks.models import TaskMember

    t_it = new_task(world, world.head_it, world.it, world.emp_it)
    t_acc = new_task(world, world.head_acc, world.acc, world.emp_acc)
    watcher_task = new_task(world, world.head_acc, world.acc, world.emp_acc)
    TaskMember.objects.create(task=watcher_task, user=world.emp_it2, role="watcher", added_by=world.head_acc)
    cases = [
        (world.sa, True, True, True),
        (world.director, True, True, True),
        (world.deputy, True, True, True),
        (world.head_it, True, False, False),
        (world.head_acc, False, True, True),
        (world.head_legal, False, False, False),
        (world.emp_it, True, False, False),
        (world.emp_it2, False, False, True),
        (world.emp_legal, False, False, False),
        (world.observer, True, False, False),
    ]
    for user, a, b, c in cases:
        cl = api(user)
        for task, expect in ((t_it, a), (t_acc, b), (watcher_task, c)):
            r = cl.get(f"{T}{task.pk}/")
            assert (r.status_code == 200) == expect, (user.email, task.title, r.status_code)
            if not expect:
                assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
        ids = {x["id"] for x in cl.get(T).json()["results"]}
        assert (
            (str(t_it.pk) in ids) == a and (str(t_acc.pk) in ids) == b and (str(watcher_task.pk) in ids) == c
        )


@pytest.mark.django_db
def test_idor_on_all_task_subresources(world, api):
    t = new_task(world, world.head_acc, world.acc, world.emp_acc)
    c = api(world.emp_it)
    cases = (
        ("get", f"{T}{t.pk}/comments/", None),
        ("get", f"{T}{t.pk}/history/", None),
        ("post", f"{T}{t.pk}/comments/", {"body": "x"}),
        ("post", f"{T}{t.pk}/transition/", {"action": "start"}),
        ("post", f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it.pk)}),
        ("patch", f"{T}{t.pk}/", {"title": "x"}),
        ("delete", f"{T}{t.pk}/", None),
        ("post", f"{T}{t.pk}/watchers/", {"user_ids": [str(world.emp_it.pk)]}),
        ("post", f"{T}{t.pk}/documents/", {"document_id": str(uuid.uuid4())}),
    )
    for method, path, body in cases:
        fn = getattr(c, method)
        r = fn(path, body, format="json") if body is not None else fn(path)
        assert r.status_code == 404, (method, path, r.status_code)


# ------------------------------------------------------------- list & filters
@pytest.mark.django_db
def test_list_filters_and_ordering(world, api):
    a = new_task(
        world, world.head_it, world.it, world.emp_it, priority="low", title="Alpha акт", deadline_days=5
    )
    b = new_task(
        world, world.head_it, world.it, world.emp_it, priority="critical", title="Beta", deadline_days=1
    )
    c = new_task(world, world.head_it, world.it, None, title="Gamma")
    cl = api(world.director)

    def ids(qs):
        return [x["id"] for x in cl.get(f"{T}?{qs}").json()["results"]]

    assert set(ids(f"department={world.it.pk}")) == {str(a.pk), str(b.pk), str(c.pk)}
    assert ids("status=new") == [str(c.pk)]
    assert set(ids("priority=critical,low")) == {str(a.pk), str(b.pk)}
    assert ids("search=акт") == [str(a.pk)]
    assert ids(f"search=T-{b.number}") == [str(b.pk)]
    assert ids("ordering=deadline") == [str(b.pk), str(a.pk), str(c.pk)]
    assert ids("ordering=-deadline") == [str(a.pk), str(b.pk), str(c.pk)]
    assert ids("ordering=priority")[0] == str(b.pk)
    assert ids("ordering=board")[0] == str(b.pk)
    assert set(ids(f"assignee={world.emp_it.pk}")) == {str(a.pk), str(b.pk)}
    assert ids("creator=me") == []
    mine = api(world.emp_it)
    assert {x["id"] for x in mine.get(f"{T}?scope=my").json()["results"]} == {str(a.pk), str(b.pk)}
    assert {x["id"] for x in mine.get(f"{T}?scope=department").json()["results"]} == {str(a.pk), str(b.pk)}
    assert cl.get(f"{T}?scope=bad").status_code == 400
    bucket = {x["id"]: x["deadline_bucket"] for x in cl.get(T).json()["results"]}
    assert bucket[str(c.pk)] == "none" and bucket[str(a.pk)] in ("week", "later")


@pytest.mark.django_db
def test_overdue_filter_and_flag(world, api):
    import datetime as dt

    from django.utils import timezone

    t = new_task(world, world.head_it, world.it, world.emp_it)
    Task.objects.filter(pk=t.pk).update(deadline=timezone.now() - dt.timedelta(hours=2), status="in_progress")
    paused = new_task(world, world.head_it, world.it, world.emp_it)
    Task.objects.filter(pk=paused.pk).update(deadline=timezone.now() - dt.timedelta(hours=2), status="paused")
    cl = api(world.director)
    r = cl.get(f"{T}?overdue=true").json()
    assert [x["id"] for x in r["results"]] == [str(t.pk)]
    assert r["results"][0]["is_overdue"] is True and r["results"][0]["deadline_bucket"] == "overdue"
    r = cl.get(f"{T}?overdue=false").json()
    ids = [x["id"] for x in r["results"]]
    assert str(t.pk) not in ids and str(paused.pk) in ids


@pytest.mark.django_db
def test_pagination_edge_cases(world, api):
    for i in range(3):
        new_task(world, world.head_it, world.it, None, title=f"t{i}")
    cl = api(world.director)
    r = cl.get(f"{T}?page_size=2").json()
    assert r["count"] == 3 and len(r["results"]) == 2 and "page=2" in r["next"] and r["previous"] is None
    r = cl.get(f"{T}?page_size=2&page=99")
    assert (
        r.status_code == 200
        and r.json()["results"] == []
        and r.json()["count"] == 3
        and r.json()["next"] is None
    )
    assert cl.get(f"{T}?page=abc").status_code == 400
    assert cl.get(f"{T}?page=0").status_code == 400
    assert len(cl.get(f"{T}?page_size=1000").json()["results"]) == 3


@pytest.mark.django_db
def test_list_query_count(world, api, django_assert_max_num_queries):
    for i in range(6):
        new_task(
            world, world.head_it, world.it, world.emp_it, title=f"t{i}", co_assignee_ids=[world.emp_it2.pk]
        )
    cl = api(world.director)
    cl.get(T)
    with django_assert_max_num_queries(8):
        r = cl.get(T)
    assert len(r.json()["results"]) == 6


@pytest.mark.django_db
def test_board(world, api, django_assert_max_num_queries):
    import datetime as dt

    from django.utils import timezone

    for i in range(3):
        new_task(world, world.head_it, world.it, world.emp_it, title=f"a{i}")
    old_done = new_task(world, world.head_it, world.it, world.emp_it, requires_review=False)
    Task.objects.filter(pk=old_done.pk).update(
        status="done", completed_at=timezone.now() - dt.timedelta(days=30)
    )
    fresh_done = new_task(world, world.head_it, world.it, world.emp_it, requires_review=False)
    Task.objects.filter(pk=fresh_done.pk).update(status="done", completed_at=timezone.now())
    cl = api(world.director)
    cl.get(f"{T}board/")
    with django_assert_max_num_queries(30):
        r = cl.get(f"{T}board/?limit=2")
    d = r.json()
    cols = {c["status"]: c for c in d["columns"]}
    assert list(cols) == ["new", "assigned", "in_progress", "on_review", "done"]
    assert cols["assigned"]["count"] == 3 and len(cols["assigned"]["results"]) == 2
    assert cols["done"]["count"] == 1 and cols["done"]["results"][0]["id"] == str(fresh_done.pk)
    assert d["done_since"]
    card = cols["assigned"]["results"][0]
    assert {
        "action": "pause",
        "to_status": "paused",
        "requires_reason": True,
        "accepts_quality_score": False,
    } in card["allowed_transitions"]
    r = cl.get(f"{T}board/?statuses=paused,rejected&department={world.acc.pk}")
    assert [c["status"] for c in r.json()["columns"]] == ["paused", "rejected"]


# ------------------------------------------------------------- patch / delete
@pytest.mark.django_db
def test_patch_rules(world, api):
    from apps.notifications.models import Notification

    t = new_task(world, world.head_it, world.it, world.emp_it, title="Old")
    cl = api(world.head_it)
    r = cl.patch(f"{T}{t.pk}/", {"title": "New", "priority": "critical"}, format="json")
    assert r.status_code == 200 and r.json()["title"] == "New"
    assert TaskHistory.objects.filter(task=t, event="updated", field="title").exists()
    r = cl.patch(f"{T}{t.pk}/", {"deadline": iso(future(10))}, format="json")
    assert r.status_code == 400 and "deadline_change_reason" in r.json()["error"]["details"]
    r = cl.patch(
        f"{T}{t.pk}/", {"deadline": iso(future(10)), "deadline_change_reason": "Контрагент"}, format="json"
    )
    assert r.status_code == 200
    assert TaskHistory.objects.get(task=t, event="deadline_changed").reason == "Контрагент"
    assert Notification.objects.filter(recipient=world.emp_it, type="task_deadline_changed").exists()
    r = cl.patch(f"{T}{t.pk}/", {"title": "X", "expected_updated_at": "2020-01-01T00:00:00Z"}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_data"
    assert r.json()["error"]["details"]["updated_at"]
    cur = cl.get(f"{T}{t.pk}/").json()["updated_at"]
    assert (
        cl.patch(f"{T}{t.pk}/", {"title": "Y", "expected_updated_at": cur}, format="json").status_code == 200
    )
    assert api(world.emp_it).patch(f"{T}{t.pk}/", {"title": "Z"}, format="json").status_code == 403
    assert api(world.head_acc).patch(f"{T}{t.pk}/", {"title": "Z"}, format="json").status_code == 404


@pytest.mark.django_db
def test_patch_executor_cannot_change_review_settings_and_terminal_status(world, api):
    t = new_task(world, world.director, world.it, world.head_it)
    r = api(world.head_it).patch(f"{T}{t.pk}/", {"requires_review": False}, format="json")
    assert r.status_code == 403
    assert api(world.head_it).get(f"{T}{t.pk}/").json()["permissions"]["can_edit_review_settings"] is False
    Task.objects.filter(pk=t.pk).update(status="cancelled")
    assert api(world.director).patch(f"{T}{t.pk}/", {"title": "x"}, format="json").status_code == 409


@pytest.mark.django_db
def test_creator_can_edit_only_while_new(world, api):
    t = new_task(world, world.emp_it, world.it, None)
    cl = api(world.emp_it)
    assert cl.patch(f"{T}{t.pk}/", {"title": "Мой"}, format="json").status_code == 200
    Task.objects.filter(pk=t.pk).update(status="rejected")
    assert cl.patch(f"{T}{t.pk}/", {"title": "Ещё"}, format="json").status_code == 403


@pytest.mark.django_db
def test_department_change_only_new_and_manager_of_both(world, api):
    t = new_task(world, world.director, world.it, None)
    r = api(world.head_it).patch(f"{T}{t.pk}/", {"department_id": str(world.acc.pk)}, format="json")
    assert r.status_code == 403
    r = api(world.director).patch(f"{T}{t.pk}/", {"department_id": str(world.acc.pk)}, format="json")
    assert r.status_code == 200 and r.json()["department"]["code"] == "accounting"


@pytest.mark.django_db
def test_delete_soft(world, api):
    from apps.audit.models import AuditLog

    t = new_task(world, world.head_it, world.it, world.emp_it)
    assert api(world.emp_it).delete(f"{T}{t.pk}/").status_code == 403
    assert api(world.head_it).delete(f"{T}{t.pk}/").status_code == 204
    assert api(world.head_it).get(f"{T}{t.pk}/").status_code == 404
    assert Task.all_objects.get(pk=t.pk).is_deleted
    assert AuditLog.objects.filter(action="task.deleted", object_id=str(t.pk)).exists()
    assert str(t.pk) not in [x["id"] for x in api(world.director).get(T).json()["results"]]


# ------------------------------------------------------------- assign
@pytest.mark.django_db
def test_assign_from_new_and_reassign_keeps_status(world, api):
    from apps.notifications.models import Notification

    t = new_task(world, world.emp_it, world.it, None)
    cl = api(world.head_it)
    r = cl.post(
        f"{T}{t.pk}/assign/",
        {
            "assignee_id": str(world.emp_it.pk),
            "deadline": iso(future()),
            "co_assignee_ids": [str(world.emp_it2.pk)],
            "expected_status": "new",
        },
        format="json",
    )
    assert r.status_code == 200, r.json()
    assert r.json()["status"] == "assigned"
    cl2 = api(world.emp_it)
    assert cl2.post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json").status_code == 200
    started = Task.objects.get(pk=t.pk).started_at
    r = cl.post(
        f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it2.pk), "co_assignee_ids": []}, format="json"
    )
    assert r.status_code == 200 and r.json()["status"] == "in_progress" and r.json()["co_assignees"] == []
    assert Task.objects.get(pk=t.pk).started_at == started
    h = TaskHistory.objects.filter(task=t, event="assigned").order_by("created_at").last()
    assert h.old_value["id"] == str(world.emp_it.pk) and h.new_value["id"] == str(world.emp_it2.pk)
    assert Notification.objects.filter(recipient=world.emp_it, type="task_unassigned").exists()
    assert Notification.objects.filter(recipient=world.emp_it2, type="task_assigned").exists()


@pytest.mark.django_db
def test_assign_errors(world, api):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    cl = api(world.head_it)
    r = api(world.emp_it).post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it2.pk)}, format="json")
    assert r.status_code == 403
    r = cl.post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_acc.pk)}, format="json")
    assert r.status_code == 400 and "assignee_id" in r.json()["error"]["details"]
    r = cl.post(
        f"{T}{t.pk}/assign/",
        {"assignee_id": str(world.emp_it2.pk), "deadline": iso(future(9))},
        format="json",
    )
    assert r.status_code == 400 and "deadline_change_reason" in r.json()["error"]["details"]
    r = cl.post(
        f"{T}{t.pk}/assign/",
        {"assignee_id": str(world.emp_it2.pk), "co_assignee_ids": [str(world.emp_it2.pk)]},
        format="json",
    )
    assert r.status_code == 400 and "co_assignee_ids" in r.json()["error"]["details"]
    r = cl.post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.head_it.pk)}, format="json")
    assert r.status_code == 400
    r = cl.post(
        f"{T}{t.pk}/assign/",
        {"assignee_id": str(world.emp_it2.pk), "expected_status": "paused"},
        format="json",
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "status_conflict"
    for st in ("on_review", "done", "cancelled", "rejected"):
        Task.objects.filter(pk=t.pk).update(status=st)
        r = cl.post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it2.pk)}, format="json")
        assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_transition", st


# ------------------------------------------------------------- comments / history
@pytest.mark.django_db
def test_comments_flow_and_permissions(world, api):
    from apps.notifications.models import Notification

    t = new_task(world, world.head_it, world.it, world.emp_it)
    cl = api(world.emp_it)
    r = cl.post(f"{T}{t.pk}/comments/", {"body": "Акт приложил"}, format="json")
    assert r.status_code == 201 and r.json()["can_delete"] is True
    cid = r.json()["id"]
    assert cl.post(f"{T}{t.pk}/comments/", {"body": ""}, format="json").status_code == 400
    assert cl.post(f"{T}{t.pk}/comments/", {"body": "x" * 10001}, format="json").status_code == 400
    lst = cl.get(f"{T}{t.pk}/comments/").json()
    assert lst["count"] == 1 and lst["results"][0]["body"] == "Акт приложил"
    assert Notification.objects.filter(recipient=world.head_it, type="task_comment").exists()
    assert not Notification.objects.filter(recipient=world.emp_it, type="task_comment").exists()
    assert api(world.observer).get(f"{T}{t.pk}/").status_code == 200
    assert api(world.observer).post(f"{T}{t.pk}/comments/", {"body": "x"}, format="json").status_code == 403
    assert api(world.emp_it2).post(f"{T}{t.pk}/comments/", {"body": "x"}, format="json").status_code == 404
    assert api(world.head_it).delete(f"{T}{t.pk}/comments/{cid}/").status_code == 204
    lst = cl.get(f"{T}{t.pk}/comments/").json()
    assert lst["results"][0]["is_deleted"] is True and lst["results"][0]["body"] == ""
    assert TaskHistory.objects.filter(task=t, event="comment_deleted").exists()


@pytest.mark.django_db
def test_observer_watcher_can_comment(world, api):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    r = api(world.head_it).post(f"{T}{t.pk}/watchers/", {"user_ids": [str(world.observer.pk)]}, format="json")
    assert r.status_code == 200
    assert api(world.observer).post(f"{T}{t.pk}/comments/", {"body": "ok"}, format="json").status_code == 201


@pytest.mark.django_db
def test_history_endpoint(world, api):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    api(world.emp_it).post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json")
    r = api(world.head_it).get(f"{T}{t.pk}/history/").json()
    assert r["count"] >= 3
    assert {"created", "assigned", "status_changed"} <= {x["event"] for x in r["results"]}
    sc = [x for x in r["results"] if x["event"] == "status_changed"][0]
    assert sc["old_value"] == "assigned" and sc["new_value"] == "in_progress" and "occurred_at" in sc
    only = api(world.head_it).get(f"{T}{t.pk}/history/?event=created").json()
    assert {x["event"] for x in only["results"]} == {"created"}


# ------------------------------------------------------------- attachments
@pytest.mark.django_db
def test_attachments_flow(world, api):
    from apps.audit.models import AuditLog

    t = new_task(world, world.head_it, world.it, world.emp_it)
    cl = api(world.emp_it)
    r = cl.post(f"{T}{t.pk}/attachments/", {"file": pdf_file("act.pdf")}, format="multipart", **idem())
    assert r.status_code == 201, r.json()
    att = r.json()
    assert att["can_preview"] is True and att["original_filename"] == "act.pdf" and att["can_delete"] is True
    d = api(world.head_it).get(f"{T}{t.pk}/").json()
    assert len(d["attachments"]) == 1
    r = cl.get(f"{T}{t.pk}/attachments/{att['id']}/download/")
    assert r.status_code == 200 and b"".join(r.streaming_content).startswith(b"%PDF")
    assert "filename*=UTF-8''act.pdf" in r["Content-Disposition"] and r["Content-Disposition"].startswith(
        "attachment"
    )
    r = cl.get(f"{T}{t.pk}/attachments/{att['id']}/download/?inline=true")
    assert r["Content-Disposition"].startswith("inline") and r["Content-Security-Policy"] == "sandbox"
    b"".join(r.streaming_content)
    assert AuditLog.objects.filter(action="task.attachment_downloaded").count() == 2
    assert api(world.emp_acc).get(f"{T}{t.pk}/attachments/{att['id']}/download/").status_code == 404
    assert api(world.emp_it2).delete(f"{T}{t.pk}/attachments/{att['id']}/").status_code == 404
    assert cl.delete(f"{T}{t.pk}/attachments/{att['id']}/").status_code == 204
    assert api(world.head_it).get(f"{T}{t.pk}/").json()["attachments"] == []


@pytest.mark.django_db
def test_attachment_validation_and_states(world, api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    t = new_task(world, world.head_it, world.it, world.emp_it)
    cl = api(world.emp_it)
    r = cl.post(
        f"{T}{t.pk}/attachments/",
        {"file": SimpleUploadedFile("evil.pdf", b"MZ\x90\x00" + b"\0" * 100)},
        format="multipart",
    )
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_file_type"
    r = cl.post(
        f"{T}{t.pk}/attachments/", {"file": SimpleUploadedFile("x.svg", b"<svg/>")}, format="multipart"
    )
    assert r.status_code == 415
    assert cl.post(f"{T}{t.pk}/attachments/", {}, format="multipart").status_code == 400
    Task.objects.filter(pk=t.pk).update(status="done")
    assert cl.post(f"{T}{t.pk}/attachments/", {"file": pdf_file()}, format="multipart").status_code == 409
    Task.objects.filter(pk=t.pk).update(status="in_progress")
    r = cl.post(
        f"{T}{t.pk}/attachments/", {"file": SimpleUploadedFile("a.txt", b"hello text")}, format="multipart"
    )
    assert r.status_code == 201 and r.json()["can_preview"] is False
    r = cl.get(f"{T}{t.pk}/attachments/{r.json()['id']}/download/?inline=true")
    assert r.status_code == 415 and r["Content-Type"].startswith("application/json")


@pytest.mark.django_db
def test_attachment_s3_compensation(world, api, monkeypatch):
    from apps.common import storage
    from apps.tasks import services

    t = new_task(world, world.head_it, world.it, world.emp_it)
    deleted = []
    monkeypatch.setattr(storage, "delete", lambda key: deleted.append(key))

    def boom(*a, **k):
        raise RuntimeError("db failure")

    monkeypatch.setattr(services, "add_attachment", boom)
    cl = api(world.emp_it)
    cl.raise_request_exception = False
    r = cl.post(f"{T}{t.pk}/attachments/", {"file": pdf_file()}, format="multipart")
    assert r.status_code == 500
    assert len(deleted) == 1 and deleted[0].startswith(f"tasks/{t.pk}/attachments/")


# ------------------------------------------------------------- watchers / docs
@pytest.mark.django_db
def test_watchers(world, api):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    r = api(world.head_it).post(
        f"{T}{t.pk}/watchers/", {"user_ids": [str(world.emp_legal.pk)]}, format="json"
    )
    assert r.status_code == 200 and [w["id"] for w in r.json()["watchers"]] == [str(world.emp_legal.pk)]
    assert api(world.emp_legal).get(f"{T}{t.pk}/").status_code == 200
    r = api(world.emp_it).post(f"{T}{t.pk}/watchers/", {"user_ids": [str(world.emp_it2.pk)]}, format="json")
    assert r.status_code == 403
    r = api(world.emp_acc).post(f"{T}{t.pk}/watchers/", {"user_ids": [str(world.emp_acc.pk)]}, format="json")
    assert r.status_code == 404
    world.emp_it2.is_active = False
    world.emp_it2.save()
    r = api(world.head_it).post(f"{T}{t.pk}/watchers/", {"user_ids": [str(world.emp_it2.pk)]}, format="json")
    assert r.status_code == 400
    assert api(world.emp_legal).delete(f"{T}{t.pk}/watchers/{world.emp_legal.pk}/").status_code == 204
    assert api(world.emp_legal).get(f"{T}{t.pk}/").status_code == 404
    assert api(world.head_it).delete(f"{T}{t.pk}/watchers/{world.emp_legal.pk}/").status_code == 404


@pytest.mark.django_db
def test_link_documents(world, api):
    from tests.helpers import upload_document

    t = new_task(world, world.head_it, world.it, world.emp_it)
    owner = api(world.head_it)
    d = upload_document(owner, world, category=world.cat_it, title="Инструкция").json()
    r = owner.post(f"{T}{t.pk}/documents/", {"document_id": d["id"]}, format="json")
    assert r.status_code == 200 and r.json()["linked_documents"][0]["title"] == "Инструкция"
    assert owner.post(f"{T}{t.pk}/documents/", {"document_id": d["id"]}, format="json").status_code == 400
    dp = upload_document(api(world.head_acc), world, category=world.cat_payroll, title="Ведомость").json()
    r = owner.post(f"{T}{t.pk}/documents/", {"document_id": dp["id"]}, format="json")
    assert r.status_code == 404
    detail = api(world.emp_it).get(f"{T}{t.pk}/").json()
    assert [x["id"] for x in detail["linked_documents"]] == [d["id"]]
    assert owner.delete(f"{T}{t.pk}/documents/{d['id']}/").status_code == 204
    assert owner.delete(f"{T}{t.pk}/documents/{d['id']}/").status_code == 404
    r = create(owner, world, document_ids=[d["id"]])
    assert r.status_code == 201 and len(r.json()["linked_documents"]) == 1
    r = create(owner, world, document_ids=[dp["id"]])
    assert r.status_code == 400 and "document_ids.0" in r.json()["error"]["details"]
