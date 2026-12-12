"""Кадры: штатное расписание, чек-листы приёма и увольнения, согласование, отзыв доступа, beat, data-миграция."""

import datetime as dt
import importlib
import uuid

import pytest
from django.apps import apps as django_apps
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment
from apps.audit.models import AuditLog
from apps.employees import services
from apps.employees.models import ChecklistRun, EmployeeProfile, Position
from apps.organizations.models import Organization
from apps.workflow.models import WorkflowStep
from tests.helpers import PASSWORD, make_user, new_task

A = "/api/v1/"
RUNS = A + "checklist-runs/"
POS = A + "positions/"
TPL = A + "checklist-templates/"


@pytest.fixture
def hr(world):
    world.hr = make_user("hr@corp.kg", "hr_manager")
    world.hr2 = make_user("hr2@corp.kg", "hr_manager")
    return world


def today():
    return timezone.localdate(timezone=Organization.objects.get_solo().tz)


def day(n=0):
    return str(today() + dt.timedelta(days=n))


def start(client, user, kind="offboarding", **extra):
    if kind == "offboarding":
        extra.setdefault("ends_on", day(5))
    return client.post(RUNS, {"kind": kind, "user_id": str(user.pk), **extra}, format="json")


def started(client, user, **kw):
    r = start(client, user, **kw)
    assert r.status_code == 201, r.json()
    return r.json()


def act(client, run, action, body=None):
    return client.post(f"{RUNS}{run['id']}/{action}/", body or {}, format="json")


def code(r):
    return r.json()["error"]["code"]


def decide(client, run, decision, **extra):
    step = WorkflowStep.objects.get(instance__object_id=run["id"], status="pending")
    return client.post(f"{A}approvals/{step.pk}/decide/", {"decision": decision, **extra}, format="json")


def close_items(client, run, *, skip=()):
    for it in run["items"]:
        if it["action"] in ("revoke_access", "handover_tasks") or it["action"] in skip:
            continue
        assert act(client, run, f"items/{it['id']}/complete").status_code == 200


def make_due(run, days=0):
    ChecklistRun.objects.filter(pk=run["id"]).update(ends_on=today() - dt.timedelta(days=days))


# ------------------------------------------------------------------ должности
@pytest.mark.parametrize(
    "who,view,create",
    [
        ("sa", 403, 403),  # техническая роль: бизнес-прав кадров нет
        ("director", 200, 201),
        ("hr", 200, 201),
        ("deputy", 200, 403),
        ("head_it", 200, 403),
        ("emp_it", 403, 403),
        ("observer", 403, 403),
    ],
)
def test_positions_role_matrix(hr, api, who, view, create):
    c = api(getattr(hr, who))
    assert c.get(POS).status_code == view
    assert c.post(POS, {"title": "Юрист"}, format="json").status_code == create


def test_position_scope_404_and_403(hr, api):
    mine = Position.objects.create(title="Dev", department=hr.it)
    other = Position.objects.create(title="Бухгалтер", department=hr.acc)
    for who in (hr.head_it,):
        c = api(who)
        assert [p["id"] for p in c.get(POS).json()["results"]] == [str(mine.pk)]
        assert c.get(f"{POS}{other.pk}/").status_code == 404
        assert c.patch(f"{POS}{mine.pk}/", {"title": "X"}, format="json").status_code == 403
    assert len(api(hr.deputy).get(POS).json()["results"]) == 2  # зам видит свои отделы
    assert api(hr.hr).get(f"{POS}{uuid.uuid4()}/").status_code == 404
    assert api(hr.hr).put(f"{POS}{mine.pk}/", {}, format="json").status_code == 405


def test_position_assign_flow(hr, api):
    c = api(hr.hr)
    body = {"title": "Dev", "department_id": str(hr.it.pk)}
    p = c.post(POS, body, format="json").json()
    assert code(c.post(POS, {**body, "title": "dev"}, format="json")) == "position_exists"
    url = f"{POS}{p['id']}/"

    def assign(u):
        return c.post(url + "assign/", {"user_id": str(u.pk)}, format="json")

    assert assign(hr.emp_acc).status_code == 400
    r = assign(hr.emp_it)
    assert (r.status_code, r.json()["filled"], r.json()["warnings"]) == (200, 1, [])
    assign(hr.emp_it)
    assert AuditLog.objects.filter(action="position.assigned").count() == 1
    assert assign(hr.emp_it2).json()["warnings"] == ["over_headcount"]
    c.patch(url, {"title": "Инженер"}, format="json")
    hr.emp_it.profile.refresh_from_db()
    assert hr.emp_it.profile.position == "Инженер"
    assert code(c.patch(url, {"is_active": False}, format="json")) == "position_in_use"
    assert code(c.delete(url)) == "position_in_use"
    for u in (hr.emp_it, hr.emp_it2):
        assert c.post(url + "unassign/", {"user_id": str(u.pk)}, format="json").status_code == 200
    assert c.delete(url).status_code == 204
    assert c.get(url).status_code == 404


def test_positions_list_query_count(hr, api, django_assert_max_num_queries):
    Position.objects.bulk_create(Position(title=f"P{i}", department=hr.it) for i in range(15))
    c = api(hr.hr)
    c.get(POS)
    with django_assert_max_num_queries(8):
        assert c.get(POS).json()["count"] == 15


# -------------------------------------------------------------------- шаблоны
def test_templates_permissions_and_validation(hr, api):
    c = api(hr.hr)
    body = {"kind": "onboarding", "title": "IT", "items": [{"title": "Пропуск", "is_blocking": True}]}
    t = c.post(TPL, body, format="json")
    assert t.status_code == 201
    bad = {**body, "items": [{"title": "x", "action": "revoke_access"}]}
    r = c.post(TPL, bad, format="json")
    assert r.status_code == 400 and "items.0.action" in r.json()["error"]["details"]
    assert c.post(TPL, {**body, "items": []}, format="json").status_code == 400
    assert c.post(TPL, {**body, "kind": "x"}, format="json").status_code == 400
    assert c.post(TPL, [body], format="json").status_code == 400
    assert api(hr.emp_it).post(TPL, body, format="json").status_code == 403
    assert api(hr.head_it).get(f"{TPL}{t.json()['id']}/").status_code == 404
    off = c.post(TPL, {**body, "kind": "offboarding"}, format="json").json()
    assert c.delete(f"{TPL}{off['id']}/").status_code == 403  # убирает только директор
    assert api(hr.director).delete(f"{TPL}{off['id']}/").status_code == 204
    run = started(c, hr.emp_it, kind="onboarding")
    assert [i["title"] for i in run["items"]] == ["Пропуск"]


def test_position_patch_and_unassign_validation(hr, api):
    c = api(hr.hr)
    p = c.post(POS, {"title": "Dev"}, format="json").json()
    url = f"{POS}{p['id']}/"
    assert c.post(POS, {"title": " "}, format="json").status_code == 400
    assert c.post(POS, {"title": "A", "headcount": 0}, format="json").status_code == 400
    assert c.post(POS, {"title": "A", "department_id": str(uuid.uuid4())}, format="json").status_code == 400
    assert c.patch(url, {"headcount": 0}, format="json").status_code == 400
    assert c.patch(url, {"headcount": 3, "note": "n"}, format="json").json()["headcount"] == 3
    body = {"user_id": str(hr.emp_it.pk)}
    assert c.post(url + "unassign/", body, format="json").status_code == 400
    assert c.post(url + "assign/", {}, format="json").status_code == 400
    assert api(hr.head_it).post(url + "assign/", body, format="json").status_code == 403
    assert c.get(POS, {"department_id": "abc"}).status_code == 400
    assert c.get(POS, {"is_active": "false"}).json()["count"] == 0


def test_template_list_read_and_patch(hr, api):
    c = api(hr.hr)
    body = {"kind": "onboarding", "title": "IT", "items": [{"title": "Пропуск"}]}
    t = c.post(TPL, body, format="json").json()
    url = f"{TPL}{t['id']}/"
    assert c.get(TPL, {"kind": "onboarding"}).json()["count"] == 1
    assert c.get(TPL, {"kind": "offboarding"}).json()["count"] == 0
    assert api(hr.head_it).get(TPL).json()["count"] == 0  # шаблоны - только в области организации
    assert api(hr.observer).get(TPL).status_code == 403
    assert c.get(url).json()["title"] == "IT"
    r = c.patch(url, {"title": "IT 2", "is_active": False, "items": [{"title": "Ключ"}]}, format="json")
    assert (r.status_code, r.json()["title"], r.json()["items"][0]["title"]) == (200, "IT 2", "Ключ")
    assert c.patch(url, {"items": []}, format="json").status_code == 400
    assert api(hr.head_it).patch(url, {"title": "x"}, format="json").status_code == 404
    r = start(c, hr.emp_it, kind="onboarding", template_id=t["id"])
    assert r.status_code == 400 and "template_id" in r.json()["error"]["details"]
    assert c.delete(url).status_code == 204


# ---------------------------------------------------------------------- приём
def test_onboarding_visibility_and_rights(hr, api):
    run = started(api(hr.hr), hr.emp_it, kind="onboarding")
    assert run["approval_status"] is None
    url = f"{RUNS}{run['id']}/"
    for who, get, patch in (
        (hr.emp_it, 200, 403),
        (hr.head_it, 200, 200),
        (hr.head_acc, 404, 404),
        (hr.emp_it2, 404, 404),
        (hr.observer, 403, 403),
        (hr.director, 200, 200),
    ):
        assert api(who).get(url).status_code == get, who
        assert api(who).patch(url, {"note": who.email}, format="json").status_code == patch, who
    assert start(api(hr.head_it), hr.emp_it2, kind="onboarding").status_code == 403
    assert code(start(api(hr.hr), hr.emp_it, kind="onboarding")) == "checklist_exists"
    assert code(act(api(hr.hr), run, "revoke-access")) == "wrong_kind"


def test_head_sees_own_onboarding_and_assigned_head_sees_department(hr, api):
    c = api(hr.hr)
    own = started(c, hr.head_it, kind="onboarding", starts_on=day())
    acc = started(c, hr.emp_acc, kind="onboarding")
    assert api(hr.head_it).get(f"{RUNS}{own['id']}/").status_code == 200
    assert api(hr.emp_it).get(f"{RUNS}{acc['id']}/").status_code == 404
    RoleAssignment.objects.create(
        user=hr.emp_it2,
        role=Role.objects.get(code="department_head"),
        scope_type="department",
        scope_id=hr.acc.pk,
    )
    assert api(hr.emp_it2).get(f"{RUNS}{acc['id']}/").status_code == 200
    assert api(hr.emp_it2).get(f"{RUNS}{own['id']}/").status_code == 404


def test_runs_list_filters_and_query_count(hr, api, django_assert_max_num_queries):
    c = api(hr.hr)
    for u in (hr.emp_it, hr.emp_it2, hr.emp_acc):
        started(c, u, kind="onboarding")
    started(c, hr.emp_it, kind="offboarding")
    with django_assert_max_num_queries(8):
        assert c.get(RUNS).json()["count"] == 4
    assert c.get(RUNS, {"kind": "offboarding"}).json()["count"] == 1
    assert c.get(RUNS, {"user_id": str(hr.emp_it.pk)}).json()["count"] == 2
    assert c.get(RUNS, {"user_id": "abc"}).status_code == 400
    assert api(hr.head_it).get(RUNS).json()["count"] == 2  # приём своего отдела
    assert api(hr.emp_it).get(RUNS).json()["count"] == 1  # только свой приём
    assert api(hr.observer).get(RUNS).status_code == 403


def test_run_cancel_and_archive(hr, api):
    c = api(hr.hr)
    run = started(c, hr.emp_it, kind="onboarding")
    other = started(c, hr.emp_it2, kind="onboarding")
    url = f"{RUNS}{run['id']}/"
    assert act(c, run, f"items/{other['items'][0]['id']}/complete").status_code == 404
    assert code(c.delete(url)) == "run_active"
    assert act(api(hr.head_acc), run, "cancel").status_code == 404
    assert act(api(hr.emp_it), run, "cancel").status_code == 403
    assert act(c, run, "cancel").json()["status"] == "cancelled"
    assert code(act(c, run, "cancel")) == "run_closed"
    assert api(hr.head_it).delete(url).status_code == 403
    assert c.delete(url).status_code == 204
    assert c.get(url).status_code == 404


def test_blocking_items_open(hr, api):
    c = api(hr.hr)
    run = started(c, hr.emp_it, kind="onboarding")
    r = act(c, run, "complete")
    assert (r.status_code, code(r)) == (409, "blocking_items_open")
    assert len(r.json()["error"]["details"]["items"]) == 2
    blocking = next(i for i in run["items"] if i["is_blocking"])
    for _ in range(2):  # повтор не меняет пункт и не пишет аудит
        assert act(c, run, f"items/{blocking['id']}/complete").status_code == 200
    assert AuditLog.objects.filter(action="checklist_run.item_completed").count() == 1
    close_items(c, run)
    assert act(c, run, "complete").json()["status"] == "done"
    assert code(act(c, run, "complete")) == "run_closed"
    hr.emp_it.refresh_from_db()
    assert hr.emp_it.is_active


# ----------------------------------------------------------------- увольнение
@pytest.mark.parametrize("who", ["head_it", "deputy", "emp_it2", "observer"])
def test_offboarding_hidden_from_others(hr, api, who):
    run = started(api(hr.director), hr.emp_it)
    c = api(getattr(hr, who))
    assert start(c, hr.emp_acc).status_code == 403
    assert c.get(f"{RUNS}{run['id']}/").status_code in (403, 404)
    assert act(c, run, "revoke-access").status_code in (403, 404)
    assert api(hr.emp_it).get(f"{RUNS}{run['id']}/").status_code == 404


def test_offboarding_ranks_and_validation(hr, api):
    c = api(hr.hr)
    assert start(c, hr.director).status_code == 403
    assert start(c, hr.sa).status_code == 403
    assert code(start(c, hr.hr)) == "self_offboarding"
    assert start(api(hr.director), hr.sa).status_code == 403
    for extra in (
        {"ends_on": None},
        {"ends_on": day(-1)},
        {"starts_on": day(6)},
        {"handover_to_id": str(hr.emp_it.pk)},
    ):
        assert start(c, hr.emp_it, **extra).status_code == 400, extra


def test_hr_offboarding_requires_director_approval(hr, api):
    c = api(hr.hr)
    run = started(c, hr.emp_it)
    assert (run["approval_status"], run["approved_by_id"]) == ("pending", None)
    assert code(act(c, run, "revoke-access")) == "approval_required"
    close_items(c, run)
    assert code(act(c, run, "complete")) == "approval_required"
    make_due(run)
    assert services.process_due_offboarding() == 0
    assert decide(api(hr.director), run, "approve").status_code == 200
    assert c.get(f"{RUNS}{run['id']}/").json()["approved_by_id"] == str(hr.director.pk)
    r = act(c, run, "complete")
    assert r.status_code == 200 and r.json()["access_revoked_at"]
    hr.emp_it.refresh_from_db()
    assert not hr.emp_it.is_active
    log = AuditLog.objects.get(action="user.deactivated")
    assert log.actor_id == hr.hr.pk


def test_rejected_offboarding_is_cancelled_and_can_restart(hr, api):
    c = api(hr.hr)
    run = started(c, hr.emp_it)
    assert decide(api(hr.director), run, "reject", comment="Нет").status_code == 200
    assert c.get(f"{RUNS}{run['id']}/").json()["status"] == "cancelled"
    again = started(c, hr.emp_it)
    assert act(api(hr.hr2), again, "cancel").status_code == 403  # отзывает инициатор или директор
    assert act(c, again, "cancel").json()["status"] == "cancelled"
    assert not WorkflowStep.objects.filter(instance__object_id=again["id"], status="pending").exists()
    assert AuditLog.objects.filter(action="checklist_run.cancelled", object_id=again["id"]).count() == 1


def test_no_approvers(hr, api):
    type(hr.director).objects.filter(pk=hr.director.pk).update(is_active=False)
    assert code(start(api(hr.hr), hr.emp_it)) == "no_approvers"
    assert not ChecklistRun.objects.exists()


def test_cannot_manage_own_offboarding(hr, api):
    run = started(api(hr.director), hr.hr)
    c = api(hr.hr)
    assert act(c, run, "cancel").status_code == 403
    assert c.patch(f"{RUNS}{run['id']}/", {"ends_on": day(30)}, format="json").status_code == 403


def test_assets_not_returned(hr, api):
    c = api(hr.director)
    run = started(c, hr.emp_it)
    assert run["approval_status"] == "approved"
    close_items(c, run, skip=("assets",))
    r = act(c, run, "complete")
    assert (r.status_code, code(r)) == (409, "assets_not_returned")
    hr.emp_it.refresh_from_db()
    assert hr.emp_it.is_active


def test_revoke_access_hands_over_tasks_and_is_idempotent(hr, api, anon):
    task = new_task(hr, hr.head_it, hr.it, hr.emp_it)
    login = anon.post(A + "auth/login/", {"email": hr.emp_it.email, "password": PASSWORD}, format="json")
    assert login.status_code == 200
    run = started(api(hr.hr), hr.emp_it)
    decide(api(hr.director), run, "approve")
    c = api(hr.hr)
    assert code(act(c, run, "revoke-access")) == "handover_required"
    url = f"{RUNS}{run['id']}/"
    c.patch(url, {"handover_to_id": str(hr.emp_acc.pk)}, format="json")
    assert code(act(c, run, "revoke-access")) == "handover_failed"  # другой отдел
    hr.emp_it.refresh_from_db()
    assert hr.emp_it.is_active
    c.patch(url, {"handover_to_id": str(hr.emp_it2.pk)}, format="json")
    first = act(c, run, "revoke-access")
    assert first.status_code == 200, first.json()
    second = act(c, run, "revoke-access")
    assert second.json()["access_revoked_at"] == first.json()["access_revoked_at"]
    assert AuditLog.objects.filter(action="checklist_run.access_revoked").count() == 1
    task.refresh_from_db()
    assert task.assignee_id == hr.emp_it2.pk
    assert anon.post(A + "auth/refresh/", {}, format="json").status_code in (401, 403)
    assert code(act(c, run, "cancel")) == "access_already_revoked"
    assert code(c.patch(url, {"ends_on": day(9)}, format="json")) == "run_locked"
    system = next(i for i in run["items"] if i["action"] == "revoke_access")
    assert code(act(c, run, f"items/{system['id']}/complete")) == "system_item"


# ----------------------------------------------------------------------- beat
def test_process_due_offboarding(hr, api):
    c = api(hr.director)
    due = started(c, hr.emp_it)
    later = started(c, hr.emp_acc)
    make_due(due)
    assert services.process_due_offboarding() == 1
    assert services.process_due_offboarding() == 0
    hr.emp_it.refresh_from_db()
    hr.emp_acc.refresh_from_db()
    assert (hr.emp_it.is_active, hr.emp_acc.is_active) == (False, True)
    assert ChecklistRun.objects.get(pk=due["id"]).status == "active"
    assert ChecklistRun.objects.get(pk=later["id"]).access_revoked_at is None


def test_due_offboarding_revokes_even_without_handover(hr, api):
    task = new_task(hr, hr.head_it, hr.it, hr.emp_it)
    c = api(hr.director)
    run = started(c, hr.emp_it)
    make_due(run, 1)
    assert services.process_due_offboarding() == 1
    hr.emp_it.refresh_from_db()
    assert not hr.emp_it.is_active
    items = {i["action"]: i for i in c.get(f"{RUNS}{run['id']}/").json()["items"]}
    assert items["revoke_access"]["done_at"] and not items["handover_tasks"]["done_at"]
    close_items(c, run)
    assert code(act(c, run, "complete")) == "handover_required"
    c.patch(f"{RUNS}{run['id']}/", {"handover_to_id": str(hr.emp_it2.pk)}, format="json")
    assert act(c, run, "complete").status_code == 200
    task.refresh_from_db()
    assert task.assignee_id == hr.emp_it2.pk


def test_one_failure_does_not_stop_others(hr, api, monkeypatch):
    c = api(hr.director)
    for u in (hr.emp_it, hr.emp_acc):
        make_due(started(c, u))
    real = services.accounts.set_active

    def flaky(actor, target, *a, **kw):
        if target.pk == hr.emp_it.pk:
            raise RuntimeError("boom")
        return real(actor, target, *a, **kw)

    monkeypatch.setattr(services.accounts, "set_active", flaky)
    assert services.process_due_offboarding() == 1
    hr.emp_acc.refresh_from_db()
    assert not hr.emp_acc.is_active


# -------------------------------------------------------------- data-миграция
def test_positions_from_text_migration(hr):
    forwards = importlib.import_module("apps.employees.migrations.0005_positions_from_text").forwards
    texts = ((hr.emp_it, "Разработчик"), (hr.emp_it2, " разработчик "), (hr.emp_acc, "Разработчик"))
    for u, text in texts:
        EmployeeProfile.objects.filter(pk=u.pk).update(position=text)
    existing = Position.objects.create(title="Разработчик", department=hr.acc)
    for _ in range(2):
        forwards(django_apps, None)
        assert Position.objects.count() == 2
    refs = dict(EmployeeProfile.objects.values_list("pk", "position_ref_id"))
    assert refs[hr.emp_acc.pk] == existing.pk
    assert refs[hr.emp_it.pk] == refs[hr.emp_it2.pk] != existing.pk
    assert Position.objects.get(pk=refs[hr.emp_it.pk]).headcount == 2
    assert refs[hr.emp_legal.pk] is None
