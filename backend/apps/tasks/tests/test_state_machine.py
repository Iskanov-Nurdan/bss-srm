"""Переходы задач: матрица (действие x статус x роль относительно задачи), правило исполнителя, просрочка."""

import datetime as dt

import pytest
from django.utils import timezone

from apps.tasks import services
from apps.tasks.models import Task, TaskHistory, TaskMember, TaskReminder
from apps.tasks.state_machine import TRANSITIONS, allowed_transitions, build_relation
from tests.helpers import client_for, future, iso, make_user, new_task

T = "/api/v1/tasks/"
ACTIONS = list(TRANSITIONS)
STATUSES = ["new", "assigned", "in_progress", "on_review", "done", "paused", "rejected", "cancelled"]
ROLES = [
    "assignee",
    "co_assignee",
    "reviewer",
    "creator",
    "manager",
    "watcher",
    "stranger_head",
    "director_assignee",
]


def set_status(task, status, **extra):
    fields = {"status": status}
    if status in ("paused",):
        fields["status_before_pause"] = "in_progress"
    fields.update(extra)
    Task.objects.filter(pk=task.pk).update(**fields)
    return Task.objects.get(pk=task.pk)


def actor_for(world, task, role):
    """Возвращает пользователя с заданным отношением к задаче (task: отдел IT, исполнитель emp_it,
    проверяющий reviewer_user, постановщик creator_user)."""
    return {
        "assignee": world.emp_it,
        "co_assignee": world.emp_it2,
        "reviewer": world.reviewer_user,
        "creator": world.creator_user,
        "manager": world.head_it,
        "watcher": world.watcher_user,
        "stranger_head": world.head_acc,
        "director_assignee": world.director,
    }[role]


@pytest.fixture
def tw(world):
    """Мир + участники задачи."""
    world.reviewer_user = make_user("rev@corp.kg", "employee", world.it)
    world.creator_user = make_user("cre@corp.kg", "employee", world.it)
    world.watcher_user = make_user("wat@corp.kg", "employee", world.it)
    return world


def make_task(tw, status, requires_review=True, assignee=None):
    t = new_task(tw, tw.director, tw.it, tw.emp_it, requires_review=requires_review)
    Task.objects.filter(pk=t.pk).update(
        reviewer=tw.reviewer_user, creator=tw.creator_user, assignee=assignee or tw.emp_it
    )
    TaskMember.objects.create(task=t, user=tw.emp_it2, role="co_assignee", added_by=tw.director)
    TaskMember.objects.create(task=t, user=tw.watcher_user, role="watcher", added_by=tw.director)
    return set_status(t, status)


# Ожидаемая политика независимо от реализации (из ARCHITECTURE §6.2)
def expected_allowed(action, status, role, requires_review):
    from_map = {
        "start": ["assigned"],
        "submit": ["in_progress"],
        "complete": ["in_progress"],
        "approve": ["on_review"],
        "return": ["on_review"],
        "pause": ["assigned", "in_progress"],
        "resume": ["paused"],
        "reject": ["new", "assigned"],
        "cancel": ["new", "assigned", "in_progress", "on_review", "paused"],
        "reopen": ["done", "rejected"],
    }
    if status not in from_map[action]:
        return False
    if action == "complete" and requires_review:
        return False
    is_assignee = role in ("assignee", "director_assignee")
    manager = role in ("manager", "director_assignee", "assignee_manager")
    if action == "start":
        return is_assignee or manager
    if action == "submit":
        return role in ("assignee", "co_assignee", "director_assignee")
    if action == "complete":
        return is_assignee or manager
    if action == "approve":
        if not (role == "reviewer" or manager):
            return False
        return not (is_assignee and role != "director_assignee")
    if action == "return":
        return role == "reviewer" or manager
    if action in ("pause", "resume", "reject", "reopen"):
        return manager
    if action == "cancel":
        return manager or (role == "creator" and status == "new")
    return False


@pytest.mark.django_db
@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("status", STATUSES)
@pytest.mark.parametrize("requires_review", [True, False])
def test_allowed_transitions_matrix(tw, role, status, requires_review):
    assignee = tw.director if role == "director_assignee" else tw.emp_it
    t = make_task(tw, status, requires_review, assignee=assignee)
    user = actor_for(tw, t, role)
    from apps.accounts.scopes import get_access_context

    rel = build_relation(
        Task.objects.prefetch_related("members").get(pk=t.pk), user, get_access_context(user)
    )
    got = {
        o["action"] for o in allowed_transitions(Task.objects.prefetch_related("members").get(pk=t.pk), rel)
    }
    want = {a for a in ACTIONS if expected_allowed(a, status, role, requires_review)}
    assert got == want, (role, status, requires_review)


FROM = {
    "start": ["assigned"],
    "submit": ["in_progress"],
    "complete": ["in_progress"],
    "approve": ["on_review"],
    "return": ["on_review"],
    "pause": ["assigned", "in_progress"],
    "resume": ["paused"],
    "reject": ["new", "assigned"],
    "cancel": ["new", "assigned", "in_progress", "on_review", "paused"],
    "reopen": ["done", "rejected"],
}


@pytest.mark.django_db
@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("status", STATUSES)
def test_transition_endpoint_outcomes(tw, action, status):
    """Для каждой пары (действие, статус): менеджер-не-исполнитель получает 200 / 403 / 409 по таблице."""
    t = make_task(tw, status, requires_review=False)
    r = client_for(tw.head_it).post(
        f"{T}{t.pk}/transition/", {"action": action, "reason": "причина"}, format="json"
    )
    in_from = status in FROM[action]
    if in_from and action != "submit":
        assert r.status_code == 200, (action, status, r.json())
    elif in_from:  # submit - действие исполнителя, менеджеру нельзя
        assert r.status_code == 403
    else:
        assert r.status_code == 409, (action, status, r.status_code)
        err = r.json()["error"]
        assert err["code"] == "invalid_transition" and err["details"]["action"]
        assert isinstance(err["details"]["allowed_transitions"], list)


@pytest.mark.django_db
def test_full_happy_path_with_review(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    emp, head = client_for(tw.emp_it), client_for(tw.head_it)
    for client, body, status in (
        (emp, {"action": "start"}, "in_progress"),
        (emp, {"action": "submit", "comment": "Готово"}, "on_review"),
        (head, {"action": "return", "reason": "Нет акта"}, "in_progress"),
        (emp, {"action": "submit"}, "on_review"),
        (head, {"action": "approve", "quality_score": 5}, "done"),
    ):
        r = client.post(f"{T}{t.pk}/transition/", body, format="json")
        assert r.status_code == 200, (body, r.json())
        assert r.json()["status"] == status
    d = r.json()
    assert d["quality_score"] == 5 and d["completed_at"] and d["started_at"] and d["submitted_at"]
    hist = TaskHistory.objects.filter(task=t, event="status_changed").order_by("created_at")
    assert [h.new_status for h in hist] == ["in_progress", "on_review", "in_progress", "on_review", "done"]
    done = hist.last()
    assert done.context["assignee_id"] == str(tw.emp_it.pk) and done.context["quality_score"] == 5
    assert done.context["on_time"] is True
    from apps.notifications.models import Notification

    assert Notification.objects.filter(recipient=tw.head_it, type="task_review_requested").count() == 2
    assert Notification.objects.filter(recipient=tw.emp_it, type="task_returned").count() == 1
    assert Notification.objects.filter(recipient=tw.emp_it, type="task_status_changed").exists()


@pytest.mark.django_db
def test_executor_rule_manager_who_is_assignee_cannot_complete_with_review(tw):
    """ТЗ §3.2: начальник отдела - исполнитель с проверкой не закрывает задачу сам."""
    t = new_task(tw, tw.director, tw.it, tw.head_it, requires_review=True)
    c = client_for(tw.head_it)
    assert c.post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json").status_code == 200
    r = c.post(f"{T}{t.pk}/transition/", {"action": "complete"}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_transition"
    assert c.post(f"{T}{t.pk}/transition/", {"action": "submit"}, format="json").status_code == 200
    r = c.post(f"{T}{t.pk}/transition/", {"action": "approve"}, format="json")
    assert r.status_code == 403
    # директор может утвердить задачу чужого исполнителя; а суперадмин/директор-исполнитель - свою
    assert (
        client_for(tw.director)
        .post(f"{T}{t.pk}/transition/", {"action": "approve"}, format="json")
        .status_code
        == 200
    )


@pytest.mark.django_db
def test_director_executor_can_approve_own_task(tw):
    org_dept_user = tw.director
    task = Task.objects.create(
        title="Своя",
        department=tw.it,
        creator=tw.sa,
        assignee=org_dept_user,
        reviewer=tw.sa,
        requires_review=True,
        status="on_review",
        deadline=future(),
    )
    r = client_for(org_dept_user).post(f"{T}{task.pk}/transition/", {"action": "approve"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "done"


@pytest.mark.django_db
def test_complete_without_review_by_assignee(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it, requires_review=False)
    c = client_for(tw.emp_it)
    c.post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json")
    r = c.post(f"{T}{t.pk}/transition/", {"action": "complete"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "done"


@pytest.mark.django_db
def test_reason_required_and_validation(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    c = client_for(tw.head_it)
    for action in ("pause", "cancel"):
        r = c.post(f"{T}{t.pk}/transition/", {"action": action}, format="json")
        assert r.status_code == 400 and "reason" in r.json()["error"]["details"], action
    r = c.post(
        f"{T}{t.pk}/transition/", {"action": "pause", "quality_score": 3, "reason": "x"}, format="json"
    )
    assert r.status_code == 400 and "quality_score" in r.json()["error"]["details"]
    assert c.post(f"{T}{t.pk}/transition/", {"action": "nope"}, format="json").status_code == 400
    assert c.post(f"{T}{t.pk}/transition/", {}, format="json").status_code == 400
    assert (
        c.post(f"{T}{t.pk}/transition/", {"action": "pause", "reason": "x" * 1001}, format="json").status_code
        == 400
    )


@pytest.mark.django_db
def test_pause_resume_restores_status(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    client_for(tw.emp_it).post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json")
    c = client_for(tw.head_it)
    r = c.post(f"{T}{t.pk}/transition/", {"action": "pause", "reason": "Ждём"}, format="json")
    assert r.json()["status"] == "paused" and r.json()["status_before_pause"] == "in_progress"
    opts = {o["action"]: o for o in r.json()["allowed_transitions"]}
    assert opts["resume"]["to_status"] == "in_progress"
    r = c.post(f"{T}{t.pk}/transition/", {"action": "resume"}, format="json")
    assert r.json()["status"] == "in_progress" and r.json()["status_before_pause"] is None


@pytest.mark.django_db
def test_reject_reopen_cancel_rules(tw):
    t = new_task(tw, tw.head_it, tw.it, None)
    c = client_for(tw.head_it)
    assert (
        c.post(f"{T}{t.pk}/transition/", {"action": "reject", "reason": "Не нужно"}, format="json").json()[
            "status"
        ]
        == "rejected"
    )
    r = c.post(f"{T}{t.pk}/transition/", {"action": "reopen", "reason": "Нужно"}, format="json")
    assert r.json()["status"] == "new"
    r = c.post(f"{T}{t.pk}/transition/", {"action": "cancel", "reason": "Отмена"}, format="json")
    assert r.json()["status"] == "cancelled"
    # cancelled - терминальный
    r = c.post(f"{T}{t.pk}/transition/", {"action": "reopen", "reason": "x"}, format="json")
    assert r.status_code == 409
    # постановщик отменяет только из new
    t2 = new_task(tw, tw.emp_it, tw.it, None)
    assert (
        client_for(tw.emp_it)
        .post(f"{T}{t2.pk}/transition/", {"action": "cancel", "reason": "я"}, format="json")
        .status_code
        == 200
    )
    t3 = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    Task.objects.filter(pk=t3.pk).update(creator=tw.emp_it2)
    TaskMember.objects.create(task=t3, user=tw.emp_it2, role="watcher", added_by=tw.head_it)
    assert (
        client_for(tw.emp_it2)
        .post(f"{T}{t3.pk}/transition/", {"action": "cancel", "reason": "я"}, format="json")
        .status_code
        == 403
    )


@pytest.mark.django_db
def test_reopen_done_goes_to_in_progress(tw):
    t = make_task(tw, "done", requires_review=False)
    Task.objects.filter(pk=t.pk).update(completed_at=timezone.now(), quality_score=4)
    r = client_for(tw.head_it).post(
        f"{T}{t.pk}/transition/", {"action": "reopen", "reason": "Ошибка"}, format="json"
    )
    assert (
        r.json()["status"] == "in_progress"
        and r.json()["completed_at"] is None
        and r.json()["quality_score"] is None
    )


@pytest.mark.django_db
def test_expected_status_conflict(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    r = client_for(tw.emp_it).post(
        f"{T}{t.pk}/transition/", {"action": "start", "expected_status": "new"}, format="json"
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "status_conflict"


@pytest.mark.django_db
def test_non_participant_cannot_transition_visible_task(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    r = client_for(tw.observer).post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json")
    assert r.status_code == 403 and r.json()["error"]["code"] == "permission_denied"
    r = client_for(tw.head_acc).post(f"{T}{t.pk}/transition/", {"action": "start"}, format="json")
    assert r.status_code == 404


@pytest.mark.django_db
def test_sync_overdue_on_late_submit(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    dl = timezone.now() - dt.timedelta(minutes=2)
    Task.objects.filter(pk=t.pk).update(deadline=dl, status="in_progress")
    from apps.notifications.models import Notification

    r = client_for(tw.emp_it).post(f"{T}{t.pk}/transition/", {"action": "submit"}, format="json")
    assert r.status_code == 200
    o = TaskHistory.objects.get(task=t, event="overdue")
    assert o.actor is None and o.occurred_at == dl and o.context["assignee_id"] == str(tw.emp_it.pk)
    assert TaskReminder.objects.filter(task=t, kind="overdue", deadline_snapshot=dl).count() == 1
    assert Task.objects.get(pk=t.pk).first_overdue_at == dl
    assert not Notification.objects.filter(type="task_overdue").exists()
    # Beat после этого задачу не трогает (и она уже не в open-статусах)
    from apps.tasks.tasks import mark_overdue

    assert mark_overdue() == 0
    # отчёт видит became_overdue и on_time=false
    client_for(tw.head_it).post(f"{T}{t.pk}/transition/", {"action": "approve"}, format="json")
    done = TaskHistory.objects.get(task=t, new_status="done")
    assert done.context["on_time"] is False
    assert TaskHistory.objects.filter(task=t, event="overdue").count() == 1


@pytest.mark.django_db
def test_transition_services_lock_and_atomic(tw):
    """transition() работает в atomic: при ошибке уведомления/истории откатываются."""
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    with pytest.raises(Exception):
        services.transition(t.pk, "start", tw.emp_it, reason="", quality_score=3)
    assert Task.objects.get(pk=t.pk).status == "assigned"
    assert not TaskHistory.objects.filter(task=t, event="status_changed").exists()


@pytest.mark.django_db
def test_allowed_transitions_in_detail_for_roles(tw):
    t = new_task(tw, tw.head_it, tw.it, tw.emp_it)
    d = client_for(tw.emp_it).get(f"{T}{t.pk}/").json()
    assert [o["action"] for o in d["allowed_transitions"]] == ["start"]
    assert d["permissions"]["can_assign"] is False and d["permissions"]["can_comment"] is True
    d = client_for(tw.head_it).get(f"{T}{t.pk}/").json()
    assert {o["action"] for o in d["allowed_transitions"]} == {"start", "pause", "reject", "cancel"}
    assert d["permissions"]["can_assign"] and d["permissions"]["can_delete"]
    iso(timezone.now())
