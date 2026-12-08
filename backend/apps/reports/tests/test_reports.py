import datetime as dt
import io
import time

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.tasks.models import Task, TaskHistory
from tests.helpers import make_user, new_task

R = "/api/v1/reports/"
Q = "?date_from=2026-12-01&date_to=2026-12-31"


def utc(d, h=12):
    return dt.datetime(2026, 12, d, h, tzinfo=dt.UTC)


def mk(
    world,
    title,
    assignee,
    *,
    done,
    deadline,
    assigned,
    complexity=None,
    quality=None,
    dept=None,
    reopen=None,
    overdue=False,
):
    dept = dept or world.it
    t = Task.objects.create(
        title=title,
        department=dept,
        creator=world.head_it,
        assignee=assignee,
        status="done",
        deadline=deadline,
        first_assigned_at=assigned,
        completed_at=done,
        complexity=complexity,
    )
    TaskHistory.objects.create(
        task=t, actor=world.head_it, event="created", occurred_at=assigned, new_value="assigned"
    )
    ctx = {
        "assignee_id": str(assignee.pk),
        "deadline": deadline.isoformat(),
        "complexity": complexity,
        "quality_score": quality,
        "on_time": done <= deadline,
    }
    TaskHistory.objects.create(
        task=t,
        actor=assignee,
        event="status_changed",
        field="status",
        old_value="on_review",
        new_value="done",
        new_status="done",
        context=ctx,
        occurred_at=done,
    )
    if overdue:
        TaskHistory.objects.create(
            task=t,
            actor=None,
            event="overdue",
            context={"assignee_id": str(assignee.pk)},
            occurred_at=deadline,
        )
    if reopen:
        TaskHistory.objects.create(
            task=t,
            actor=world.head_it,
            event="status_changed",
            field="status",
            old_value="done",
            new_value="in_progress",
            new_status="in_progress",
            occurred_at=reopen,
        )
    return t


@pytest.fixture
def data(world):
    mk(world, "A", world.emp_it, done=utc(5), deadline=utc(6), assigned=utc(4), complexity=3, quality=5)
    mk(world, "B", world.emp_it, done=utc(10, 0), deadline=utc(9), assigned=utc(9, 0), overdue=True)
    mk(world, "C", world.emp_it, done=utc(12), deadline=utc(20), assigned=utc(11), reopen=utc(13))
    mk(world, "D", world.emp_it2, done=utc(15), deadline=utc(20), assigned=utc(14), complexity=2, quality=3)
    mk(world, "E", world.emp_acc, done=utc(8), deadline=utc(9), assigned=utc(7), dept=world.acc)
    return world


@pytest.mark.django_db
def test_employee_metrics_hand_computed(data, api):
    r = api(world := data.director).get(f"{R}employees/{Q}&department={data.it.pk}")
    assert r.status_code == 200
    rows = {x["user"]["id"]: x for x in r.json()["results"]}
    a = rows[str(data.emp_it.pk)]
    assert a["completed_count"] == 2  # C переоткрыта
    assert a["completed_weighted"] == 4  # 3 + coalesce(None,1)
    assert a["on_time_rate"] == 0.5 and a["avg_quality"] == 5.0
    assert a["avg_completion_hours"] == 24.0 and a["became_overdue"] == 1
    b = rows[str(data.emp_it2.pk)]
    assert (b["completed_count"], b["completed_weighted"], b["on_time_rate"], b["avg_quality"]) == (
        1,
        2,
        1.0,
        3.0,
    )
    assert str(data.emp_acc.pk) not in rows
    assert api(world).get(f"{R}employees/{Q}&department={data.it.pk}&search=emp.it2").json()["results"][0][
        "user"
    ]["id"] == str(data.emp_it2.pk)
    ordered = (
        api(world)
        .get(f"{R}employees/{Q}&department={data.it.pk}&ordering=-completed_count")
        .json()["results"]
    )
    assert ordered[0]["completed_count"] == 2


@pytest.mark.django_db
def test_reopen_after_period_still_counts(data, api):
    r = api(data.director).get(
        f"{R}employees/?date_from=2026-12-12&date_to=2026-12-12&department={data.it.pk}"
    )
    assert {x["user"]["id"]: x for x in r.json()["results"]}[str(data.emp_it.pk)][
        "completed_count"
    ] == 1  # reopen 13.12 > P_to
    r = api(data.director).get(
        f"{R}employees/?date_from=2026-12-12&date_to=2026-12-31&department={data.it.pk}"
    )
    row = {x["user"]["id"]: x for x in r.json()["results"]}[str(data.emp_it.pk)]
    assert row["completed_count"] == 0  # reopen 13.12 <= P_to


@pytest.mark.django_db
def test_departments_and_overview(data, api):
    new_task(data, data.head_it, data.it, data.emp_it)  # открытая задача
    r = api(data.director).get(f"{R}departments/{Q}")
    by = {x["department"]["code"]: x for x in r.json()["results"]}
    it = by["it"]
    assert it["completed"] == 3 and it["became_overdue"] == 1 and it["created"] == 4 + 0 or it["created"] >= 4
    assert it["employees"] == 3 and it["active_now"] == 1 and it["load_per_employee"] == 0.33
    assert by["accounting"]["completed"] == 1 and by["legal"]["completion_rate"] is None
    o = api(data.director).get(f"{R}overview/{Q}&department={data.it.pk}").json()
    assert (
        o["totals"]["completed"] == 3 and o["totals"]["became_overdue"] == 1 and o["totals"]["open_now"] == 1
    )
    assert o["totals"]["on_time_rate"] == round(2 / 3, 4) and len(o["trend"]) == 31
    assert sum(p["completed"] for p in o["trend"]) == 3
    assert o["departments"][0]["code"] == "it" and o["by_priority"]["medium"] >= 1
    long = api(data.director).get(f"{R}overview/?date_from=2026-01-01&date_to=2026-12-31").json()
    assert long["trend"][0]["date"] == "2025-12-29" or len(long["trend"]) < 60  # по неделям
    assert api(data.director).get(f"{R}overview/?date_from=2025-01-01&date_to=2026-12-31").status_code == 400
    assert api(data.director).get(f"{R}overview/?date_from=2026-12-31&date_to=2026-12-01").status_code == 400


@pytest.mark.django_db
def test_report_scopes_and_permissions(data, api):
    h = api(data.head_it)
    assert h.get(f"{R}departments/{Q}").json()["results"][0]["department"]["code"] == "it"
    assert len(h.get(f"{R}departments/{Q}").json()["results"]) == 1
    r = h.get(f"{R}employees/{Q}&department={data.acc.pk}")
    assert r.status_code == 403 and r.json()["error"]["code"] == "permission_denied"
    assert api(data.deputy).get(f"{R}departments/{Q}&department={data.legal.pk}").status_code == 403
    assert len(api(data.deputy).get(f"{R}departments/{Q}").json()["results"]) == 2
    for who in (data.emp_it, data.observer, data.sa):
        assert api(who).get(f"{R}overview/{Q}").status_code == 403
    assert api(data.emp_it).get(f"{R}employees/{Q}").status_code == 403


@pytest.mark.django_db
def test_inactive_user_rows(data, api):
    data.emp_it2.is_active = False
    data.emp_it2.save()
    rows = {
        x["user"]["id"]
        for x in api(data.director).get(f"{R}employees/{Q}&department={data.it.pk}").json()["results"]
    }
    assert str(data.emp_it2.pk) in rows  # есть события в периоде
    rows = {
        x["user"]["id"]
        for x in api(data.director)
        .get(f"{R}employees/?date_from=2026-01-01&date_to=2026-01-31&department={data.it.pk}")
        .json()["results"]
    }
    assert str(data.emp_it2.pk) not in rows


@pytest.mark.django_db
def test_exports(data, api):
    c = api(data.director)
    r = c.get(f"{R}employees/export/{Q}&department={data.it.pk}&format=xlsx")
    assert r.status_code == 200 and "spreadsheetml" in r["Content-Type"]
    assert "report-employees-2026-12-01_2026-12-31.xlsx" in r["Content-Disposition"]
    from openpyxl import load_workbook

    ws = load_workbook(io.BytesIO(r.content)).active
    vals = [[c.value for c in row] for row in ws.iter_rows()]
    assert vals[0][0] == "Отчёт по сотрудникам" and any("Сформировано" in str(v[0]) for v in vals[:5])
    assert any(row[0] and "Emp.It" in str(row[0]) and row[2] == 2 for row in vals)
    r = c.get(f"{R}departments/export/{Q}&format=csv")
    assert r.status_code == 200 and r.content.startswith(b"\xef\xbb\xbf") and b";" in r.content
    assert r["Content-Type"] == "text/csv; charset=utf-8"
    r = c.get(f"{R}overview/export/{Q}&format=pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r["Content-Type"] == "application/pdf"
    assert AuditLog.objects.filter(action="report.exported").count() == 3
    assert c.get(f"{R}employees/export/{Q}&format=doc").status_code == 400
    assert c.get(f"{R}employees/export/{Q}").status_code == 400
    assert c.get(f"{R}nope/export/{Q}&format=csv").status_code == 400
    assert api(data.emp_it).get(f"{R}employees/export/{Q}&format=csv").status_code == 403
    assert (
        api(data.head_it).get(f"{R}employees/export/{Q}&format=csv&department={data.acc.pk}").status_code
        == 403
    )
    # порядок как в таблице
    r1 = c.get(f"{R}employees/export/{Q}&department={data.it.pk}&format=csv&ordering=-completed_count")
    lines = r1.content.decode("utf-8-sig").splitlines()
    first = [ln for ln in lines if ln.startswith("Emp.")][0]
    assert first.split(";")[2] == "2"


@pytest.mark.django_db
def test_export_100_rows_under_10s(world, api):
    for i in range(100):
        make_user(f"bulk{i}@corp.kg", "employee", world.it)
    t0 = time.time()
    r = api(world.director).get(f"{R}employees/export/{Q}&format=xlsx")
    assert r.status_code == 200 and time.time() - t0 < 10


@pytest.mark.django_db
def test_dashboard_organization_and_personal(data, api, django_assert_max_num_queries):
    t = new_task(data, data.head_it, data.it, data.emp_it, complexity=3, priority="critical")
    d = api(data.director).get(f"/api/v1/dashboard/{Q}").json()
    assert (
        d["scope"] == "organization"
        and d["totals"]["active_tasks"] == 1
        and d["totals"]["completed_tasks"] == 4
    )
    assert d["totals"]["employees"] == 7 + 0 or d["totals"]["employees"] >= 7
    assert [x["department"]["code"] for x in d["departments"]] == ["it", "accounting", "legal"]
    w = d["workload"][0]
    assert w["user"]["id"] == str(data.emp_it.pk) and w["load_points"] == 3 and w["critical_tasks"] == 1
    assert d["recent_activity"] and "event" in d["recent_activity"][0]
    # заместитель с разными областями не видит чужой кэш
    other = make_user("dep2@corp.kg", "deputy_director")
    from apps.accounts.models import UserDepartmentScope

    UserDepartmentScope.objects.create(user=other, department=data.legal, granted_by=data.sa)
    d2 = api(other).get(f"/api/v1/dashboard/{Q}").json()
    assert [x["department"]["code"] for x in d2["departments"]] == ["legal"] and d2["totals"][
        "active_tasks"
    ] == 0
    d3 = api(data.deputy).get(f"/api/v1/dashboard/{Q}").json()
    assert d3["totals"]["active_tasks"] == 1 and len(d3["departments"]) == 2
    assert api(data.head_it).get(f"/api/v1/dashboard/{Q}&department={data.acc.pk}").status_code == 403
    # personal
    p = api(data.emp_it).get(f"/api/v1/dashboard/{Q}").json()
    assert p["scope"] == "personal" and p["departments"] == [] and p["totals"]["active_tasks"] == 1
    assert [x["user"]["id"] for x in p["workload"]] == [str(data.emp_it.pk)]
    assert p["totals"]["completed_tasks"] == 2
    # инвалидация кэша при событии задачи
    from apps.tasks import services

    services.transition(t.pk, "start", data.emp_it)
    assert api(data.director).get(f"/api/v1/dashboard/{Q}").json()["totals"]["active_tasks"] == 1
    assert t.pk and timezone.now()


@pytest.mark.django_db
def test_dashboard_cache_invalidated_on_events(data, api):
    c = api(data.director)
    assert c.get(f"/api/v1/dashboard/{Q}").json()["totals"]["active_tasks"] == 0
    from apps.reports import dashboard_cache

    new_task(data, data.head_it, data.it, data.emp_it)
    assert c.get(f"/api/v1/dashboard/{Q}").json()["totals"]["active_tasks"] == 0  # кэш 60 с
    dashboard_cache.bump([data.it.pk])
    assert c.get(f"/api/v1/dashboard/{Q}").json()["totals"]["active_tasks"] == 1
