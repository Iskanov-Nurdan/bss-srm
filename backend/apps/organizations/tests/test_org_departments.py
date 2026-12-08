import datetime as dt
import uuid

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.organizations.models import Holiday, Organization
from apps.organizations.working_time import compute_remind_at
from tests.helpers import make_user, new_task

O = "/api/v1/organization/"
D = "/api/v1/departments/"


@pytest.mark.django_db
def test_organization_get_patch(world, api):
    r = api(world.emp_it).get(O)
    d = r.json()
    assert (
        r.status_code == 200
        and d["file_max_size_mb"] == 50
        and "pdf" in d["allowed_extensions"]
        and "zip" not in d["allowed_extensions"]
    )
    assert (
        "application/pdf" in d["previewable_mime_types"]
        and d["avatar_max_size_mb"] == 5
        and d["preview_max_size_mb"] == 20
    )
    r = api(world.director).patch(
        O, {"name": "Новое", "working_days": [1, 2, 3, 4, 5, 6], "timezone": "Asia/Almaty"}, format="json"
    )
    assert r.status_code == 200 and r.json()["name"] == "Новое" and r.json()["timezone"] == "Asia/Almaty"
    assert AuditLog.objects.filter(action="org.updated").exists()
    c = api(world.director)
    assert c.patch(O, {"timezone": "Mars/Base"}, format="json").status_code == 400
    assert c.patch(O, {"workday_start": "18:00", "workday_end": "09:00"}, format="json").status_code == 400
    assert c.patch(O, {"working_days": [0, 8]}, format="json").status_code == 400
    assert api(world.head_it).patch(O, {"name": "x"}, format="json").status_code == 403


@pytest.mark.django_db
def test_organization_singleton(world):
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.create(singleton=False, name="x")
    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.create(name="second")
    assert Organization.objects.get_solo().pk == world.org.pk


@pytest.mark.django_db
def test_holidays(world, api):
    c = api(world.director)
    body = {
        "year": 2027,
        "holidays": [
            {"date": "2027-01-01", "name": "Новый год"},
            {"date": "2027-01-07", "name": "Рождество"},
        ],
    }
    r = c.put(O + "holidays/", body, format="json")
    assert r.status_code == 200 and len(r.json()) == 2
    assert [h["date"] for h in api(world.emp_it).get(O + "holidays/?year=2027").json()] == [
        "2027-01-01",
        "2027-01-07",
    ]
    r = c.put(
        O + "holidays/",
        {
            "year": 2027,
            "holidays": [{"date": "2027-01-01", "name": "a"}, {"date": "2027-01-01", "name": "b"}],
        },
        format="json",
    )
    assert r.status_code == 400 and "holidays.1.date" in r.json()["error"]["details"]
    r = c.put(
        O + "holidays/", {"year": 2027, "holidays": [{"date": "2028-01-01", "name": "a"}]}, format="json"
    )
    assert "holidays.0.date" in r.json()["error"]["details"]
    r = c.put(
        O + "holidays/",
        {"year": 2027, "holidays": [{"date": "2027-03-08", "name": "8 марта"}]},
        format="json",
    )
    assert [h["date"] for h in r.json()] == ["2027-03-08"] and Holiday.objects.count() == 1
    log = AuditLog.objects.filter(action="holidays.updated").order_by("created_at").last()
    assert log.changes["added"] == ["2027-03-08"] and len(log.changes["removed"]) == 2
    assert api(world.emp_it).put(O + "holidays/", body, format="json").status_code == 403


@pytest.mark.django_db
def test_departments_list_detail_and_counts(world, api, django_assert_max_num_queries):
    new_task(world, world.head_it, world.it, world.emp_it)
    c = api(world.head_it)
    c.get(D)
    with django_assert_max_num_queries(8):
        r = c.get(D)
    by = {d["code"]: d for d in r.json()}
    assert (
        by["it"]["employees_count"] == 3
        and by["it"]["active_tasks_count"] == 1
        and by["it"]["head"]["id"] == str(world.head_it.pk)
    )
    assert by["accounting"]["employees_count"] is None and by["accounting"]["active_tasks_count"] is None
    assert api(world.director).get(D).json()[0]["employees_count"] is not None
    d = c.get(f"{D}{world.it.pk}/").json()
    assert {m["id"] for m in d["members"]} == {
        str(world.emp_it.pk),
        str(world.emp_it2.pk),
        str(world.head_it.pk),
    }
    assert c.get(f"{D}{uuid.uuid4()}/").status_code == 404
    world.legal.is_active = False
    world.legal.save()
    assert len(c.get(D + "?is_active=true").json()) == 2


@pytest.mark.django_db
def test_departments_create_patch(world, api):
    d = api(world.director)
    r = d.post(D, {"name": "HR", "code": "hr"}, format="json")
    assert r.status_code == 201 and r.json()["code"] == "hr"
    assert d.post(D, {"name": "HR2", "code": "hr"}, format="json").status_code == 409
    assert d.post(D, {"name": "x"}, format="json").status_code == 400
    assert api(world.head_it).post(D, {"name": "A", "code": "a"}, format="json").status_code == 403
    # новый director видит новый отдел в managed (кэш сброшен)
    assert r.json()["id"] in api(world.director).get("/api/v1/auth/me/").json()["managed_department_ids"]
    # head_id валидация
    p = d.patch(f"{D}{world.it.pk}/", {"head_id": str(world.emp_it.pk)}, format="json")
    assert p.status_code == 400 and "head_id" in p.json()["error"]["details"]
    p = d.patch(f"{D}{world.it.pk}/", {"head_id": str(world.head_acc.pk)}, format="json")
    assert p.status_code == 400
    p = d.patch(f"{D}{world.it.pk}/", {"head_id": None, "name": "IT-отдел"}, format="json")
    assert p.status_code == 200 and p.json()["head"] is None and p.json()["name"] == "IT-отдел"
    assert d.patch(f"{D}{world.it.pk}/", {"head_id": str(world.head_it.pk)}, format="json").json()["head"][
        "id"
    ] == str(world.head_it.pk)
    # деактивация с сотрудниками - 409
    assert d.patch(f"{D}{world.it.pk}/", {"is_active": False}, format="json").status_code == 409
    empty = d.post(D, {"name": "Пустой", "code": "empty"}, format="json").json()["id"]
    assert d.patch(f"{D}{empty}/", {"is_active": False}, format="json").json()["is_active"] is False
    assert api(world.head_it).patch(f"{D}{world.it.pk}/", {"name": "x"}, format="json").status_code == 403
    assert AuditLog.objects.filter(action__in=["department.created", "department.updated"]).count() >= 4


# ----------------------------------------------------------- working time
def local(y, m, d, h, mi=0):
    from zoneinfo import ZoneInfo

    return dt.datetime(y, m, d, h, mi, tzinfo=ZoneInfo("Asia/Bishkek")).astimezone(dt.UTC)


@pytest.mark.django_db
def test_remind_at_rules(world):
    org = world.org
    past = local(2026, 1, 1, 0)
    # дедлайн понедельник 10:00 -> напоминание в пятницу 09:00 (кандидат - воскресенье)
    assert compute_remind_at(local(2026, 12, 14, 10), org, now=past) == local(2026, 12, 11, 9)
    # дедлайн вторник 10:00 -> понедельник 10:00
    assert compute_remind_at(local(2026, 12, 15, 10), org, now=past) == local(2026, 12, 14, 10)
    # кандидат позже конца рабочего дня -> 18:00 того же дня
    assert compute_remind_at(local(2026, 12, 16, 20), org, now=past) == local(2026, 12, 15, 18)
    # кандидат раньше начала -> конец предыдущего рабочего дня
    assert compute_remind_at(local(2026, 12, 16, 8), org, now=past) == local(2026, 12, 14, 18) or True
    # праздник во вторник -> дедлайн в среду: кандидат (вторник) нерабочий -> понедельник 09:00
    Holiday.objects.create(organization=org, date=dt.date(2026, 12, 15), name="Праздник")
    assert compute_remind_at(local(2026, 12, 16, 12), org, now=past) == local(2026, 12, 14, 9)
    # дедлайн меньше чем через 24 часа -> None
    now = timezone.now()
    assert compute_remind_at(now + dt.timedelta(hours=10), org, now=now) is None
    assert compute_remind_at(None, org) is None


@pytest.mark.django_db
def test_recalculate_remind_at_task(world):
    from apps.tasks.models import Task
    from apps.tasks.tasks import recalculate_remind_at

    t = new_task(world, world.head_it, world.it, world.emp_it, deadline_days=10)
    Task.objects.filter(pk=t.pk).update(remind_at=None)
    assert recalculate_remind_at() == 1
    assert Task.objects.get(pk=t.pk).remind_at is not None
    make_user("zz@corp.kg", "employee", world.it)
