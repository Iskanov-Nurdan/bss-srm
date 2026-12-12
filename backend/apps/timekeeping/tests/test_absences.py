import datetime as dt

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.organizations.models import Holiday
from apps.timekeeping import services
from apps.timekeeping.models import AbsenceRequest, Shift, TimesheetDay, TimesheetPeriod
from apps.timekeeping.tests.test_api import make_shift

V = "/api/v1/"


def today():
    return services.local_date(timezone.now())


def day(n):
    return today() + dt.timedelta(days=n)


def req(client, kind, start, end, **extra):
    return client.post(
        f"{V}absences/",
        {"kind": kind, "start_date": start.isoformat(), "end_date": end.isoformat(), **extra},
        format="json",
    )


@pytest.mark.django_db
def test_request_approve_flow_and_timesheet(world, api):
    e = api(world.emp_it)
    r = req(e, "sick", day(0), day(2), comment="ОРВИ")
    assert r.status_code == 201, r.json()
    body = r.json()
    aid = body["id"]
    assert body["status"] == "pending" and body["days"] == 3
    assert body["can_cancel"] and not body["can_decide"]
    assert Notification.objects.filter(recipient=world.head_it, type="absence_requested").exists()

    # чужой отдел не видит, сам себе не согласует, сотрудник без права - 403
    assert api(world.head_acc).post(f"{V}absences/{aid}/decide/", {"approve": True}).status_code == 404
    assert e.post(f"{V}absences/{aid}/decide/", {"approve": True}).status_code == 403
    assert e.get(f"{V}absences/", {"scope": "approvals"}).status_code == 403

    lst = api(world.head_it).get(f"{V}absences/", {"scope": "approvals", "status": "pending"}).json()
    assert [x["id"] for x in lst] == [aid] and lst[0]["can_decide"]

    # смена на сегодня без отметок - после одобрения день не прогул, а больничный
    make_shift(world.emp_it, start=timezone.now() - dt.timedelta(hours=10))
    d = api(world.head_it).post(f"{V}absences/{aid}/decide/", {"approve": True, "comment": "выздоравливай"})
    assert d.status_code == 200 and d.json()["status"] == "approved"
    assert TimesheetDay.objects.get(user=world.emp_it, date=day(0)).status == "sick"
    assert TimesheetDay.objects.get(user=world.emp_it, date=day(2)).status == "sick"
    assert Notification.objects.filter(recipient=world.emp_it, type="absence_decided").exists()
    assert AuditLog.objects.filter(action="absence.decided").count() == 1
    assert api(world.head_it).post(f"{V}absences/{aid}/decide/", {"approve": False}).status_code == 409


@pytest.mark.django_db
def test_reject_requires_comment(world, api):
    aid = req(api(world.emp_it), "day_off", day(3), day(3)).json()["id"]
    h = api(world.head_it)
    r = h.post(f"{V}absences/{aid}/decide/", {"approve": False}, format="json")
    assert r.status_code == 400 and "comment" in r.json()["error"]["details"]
    r = h.post(f"{V}absences/{aid}/decide/", {"approve": False, "comment": "релиз"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert not TimesheetDay.objects.filter(user=world.emp_it, date=day(3)).exists()


@pytest.mark.django_db
def test_validation_and_overlap(world, api):
    e = api(world.emp_it)
    bad = req(e, "sick", day(5), day(4))
    assert bad.status_code == 400 and "end_date" in bad.json()["error"]["details"]
    assert req(e, "trip", day(1), day(200)).status_code == 400
    assert req(e, "holiday", day(1), day(1)).status_code == 400
    assert req(e, "trip", day(10), day(12)).status_code == 201
    over = req(e, "day_off", day(12), day(13))
    assert over.status_code == 409 and over.json()["error"]["code"] == "absence_overlap"
    # отклонённая/отменённая заявка не мешает
    aid = AbsenceRequest.objects.get(user=world.emp_it).pk
    assert e.post(f"{V}absences/{aid}/cancel/").status_code == 200
    assert req(e, "day_off", day(12), day(13)).status_code == 201


@pytest.mark.django_db
def test_vacation_balance(world, api):
    e = api(world.emp_it)
    start = day(30)
    year = start.year
    Holiday.objects.create(organization=world.org, date=start + dt.timedelta(days=2), name="Праздник")
    r = req(e, "vacation", start, start + dt.timedelta(days=13))
    assert r.status_code == 201 and r.json()["days"] == 13  # праздник не считается
    b = e.get(f"{V}absences/balance/", {"year": year}).json()
    assert b == {
        "year": year,
        "entitled_days": 28,
        "is_default": True,
        "used_days": 0,
        "pending_days": 13,
        "remaining_days": 28,
    }
    # 13 на рассмотрении + 16 больше 28
    later = start + dt.timedelta(days=20)
    if later.year == year:
        too_much = req(e, "vacation", later, later + dt.timedelta(days=15))
        assert too_much.status_code == 400

    aid = r.json()["id"]
    assert api(world.head_it).post(f"{V}absences/{aid}/decide/", {"approve": True}).status_code == 200
    lst = api(world.head_it).get(f"{V}absences/balances/", {"year": year}).json()
    row = next(x for x in lst if x["user"]["id"] == str(world.emp_it.pk))
    assert row["used_days"] == 13 and row["remaining_days"] == 15
    assert all(x["user"]["id"] != str(world.head_it.pk) for x in lst)
    # праздник внутри отпуска в табеле остаётся праздником
    assert TimesheetDay.objects.get(user=world.emp_it, date=start + dt.timedelta(days=2)).status == "holiday"
    assert TimesheetDay.objects.get(user=world.emp_it, date=start).status == "vacation"

    # изменить положенные дни может только руководитель сотрудника
    url = f"{V}absences/balances/{world.emp_it.pk}/{year}/"
    assert api(world.head_acc).put(url, {"entitled_days": 30}, format="json").status_code == 404
    assert e.put(url, {"entitled_days": 99}, format="json").status_code == 403
    r = api(world.head_it).put(url, {"entitled_days": 31}, format="json")
    assert r.status_code == 200 and r.json()["remaining_days"] == 18 and not r.json()["is_default"]
    assert AuditLog.objects.filter(action="absence.balance_updated").count() == 1
    assert api(world.emp_it).get(f"{V}absences/balances/").status_code == 403


@pytest.mark.django_db
def test_manager_creates_on_behalf_and_revokes(world, api):
    h = api(world.head_it)
    r = req(h, "sick", day(-1), day(1), user_id=str(world.emp_it.pk))
    assert r.status_code == 201 and r.json()["status"] == "approved"
    assert r.json()["created_by"]["id"] == str(world.head_it.pk)
    assert TimesheetDay.objects.get(user=world.emp_it, date=day(-1)).status == "sick"
    assert AuditLog.objects.filter(action="absence.created").count() == 1
    assert req(api(world.head_acc), "sick", day(5), day(5), user_id=str(world.emp_it.pk)).status_code == 404
    assert req(api(world.emp_it2), "sick", day(5), day(5), user_id=str(world.emp_it.pk)).status_code == 404

    aid = r.json()["id"]
    # сотрудник не может отменить уже начавшееся отсутствие
    own = api(world.emp_it).post(f"{V}absences/{aid}/cancel/")
    assert own.status_code == 403
    assert h.post(f"{V}absences/{aid}/cancel/").status_code == 400  # нужна причина
    c = h.post(f"{V}absences/{aid}/cancel/", {"comment": "ошибочно"}, format="json")
    assert c.status_code == 200 and c.json()["status"] == "cancelled"
    assert TimesheetDay.objects.get(user=world.emp_it, date=day(-1)).status == "day_off"
    assert Notification.objects.filter(recipient=world.emp_it, type="absence_cancelled").exists()


@pytest.mark.django_db
def test_employee_cancels_future_approved(world, api):
    e = api(world.emp_it)
    aid = req(e, "day_off", day(4), day(4)).json()["id"]
    assert api(world.head_it).post(f"{V}absences/{aid}/decide/", {"approve": True}).status_code == 200
    mine = e.get(f"{V}absences/").json()
    assert mine[0]["can_cancel"]
    assert e.post(f"{V}absences/{aid}/cancel/").status_code == 200
    assert Notification.objects.filter(recipient=world.head_it, type="absence_cancelled").exists()
    assert e.post(f"{V}absences/{aid}/cancel/").status_code == 409
    # чужую заявку не видно
    assert api(world.emp_it2).post(f"{V}absences/{aid}/cancel/").status_code == 404


@pytest.mark.django_db
def test_closed_period_blocks(world, api):
    month = day(0).replace(day=1)
    TimesheetPeriod.objects.create(month=month, status="closed")
    r = req(api(world.emp_it), "sick", day(0), day(0))
    assert r.status_code == 409 and r.json()["error"]["code"] == "period_closed"


@pytest.mark.django_db
def test_generation_skips_absence_days(world, api):
    from apps.timekeeping.models import ScheduleAssignment, WorkSchedule

    s = WorkSchedule.objects.create(
        name="5/2", kind="weekly", weekdays=[1, 2, 3, 4, 5, 6, 7], start_time="09:00", end_time="18:00"
    )
    ScheduleAssignment.objects.create(user=world.emp_it, schedule=s, valid_from=day(1), cycle_anchor=day(1))
    req(api(world.head_it), "trip", day(3), day(4), user_id=str(world.emp_it.pk))
    services.generate_shifts(world.head_it, day(1), day(6), [world.emp_it])
    dates = set(Shift.objects.filter(user=world.emp_it).values_list("date", flat=True))
    assert day(3) not in dates and day(4) not in dates and day(5) in dates


@pytest.mark.django_db
def test_list_query_count(world, api, django_assert_max_num_queries):
    for i in range(5):
        req(api(world.emp_it), "day_off", day(10 + i * 2), day(10 + i * 2))
    h = api(world.head_it)
    with django_assert_max_num_queries(25):
        r = h.get(f"{V}absences/", {"scope": "approvals"})
    assert r.status_code == 200 and len(r.json()) == 5
