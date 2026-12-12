import datetime as dt

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.common.models import ImmutableError
from apps.notifications.models import Notification
from apps.organizations.models import Branch, Company
from apps.timekeeping import qr, services
from apps.timekeeping.models import (
    AttendanceMark,
    Checkpoint,
    CheckpointKiosk,
    Shift,
    TimesheetDay,
    WorkSchedule,
)

V = "/api/v1/"


@pytest.fixture
def site(world):
    company = Company.objects.create(organization=world.org, name="ОсОО Пример")
    branch = Branch.objects.create(company=company, name="Главный офис")
    cp = Checkpoint.objects.create(branch=branch, name="Вход")
    world.company, world.branch, world.cp = company, branch, cp
    return world


def tz():
    return services.org_tz()


def today():
    return services.local_date(timezone.now())


def make_shift(user, day=None, start=None, hours=9, **kw):
    """Смена в поясе организации. По умолчанию - покрывает текущий момент."""
    if start is None:
        start = timezone.now() - dt.timedelta(hours=2)
    day = day or services.local_date(start)
    return Shift.objects.create(
        user=user, date=day, start_at=start, end_at=start + dt.timedelta(hours=hours), break_minutes=60, **kw
    )


# ---------------------------------------------------------------- компании, филиалы, точки
@pytest.mark.django_db
def test_companies_branches_permissions(world, api):
    d = api(world.director)
    r = d.post(f"{V}companies/", {"name": "ОсОО Альфа", "inn": "12345678901234"}, format="json")
    assert r.status_code == 201, r.json()
    cid = r.json()["id"]
    assert (
        d.post(f"{V}companies/", {"name": "Дубль", "inn": "12345678901234"}, format="json").status_code == 400
    )
    assert d.post(f"{V}companies/", {"name": "X", "inn": "123"}, format="json").status_code == 400
    assert api(world.head_it).post(f"{V}companies/", {"name": "Y"}, format="json").status_code == 403
    r = d.post(f"{V}branches/", {"company_id": cid, "name": "Ош", "timezone": "Asia/Bishkek"}, format="json")
    assert r.status_code == 201 and r.json()["company"]["name"] == "ОсОО Альфа"
    bad = d.post(f"{V}branches/", {"company_id": cid, "name": "Z", "timezone": "Mars/Base"}, format="json")
    assert bad.status_code == 400 and "timezone" in bad.json()["error"]["details"]
    assert api(world.emp_it).get(f"{V}branches/").status_code == 200
    assert (
        api(world.emp_it).post(f"{V}branches/", {"company_id": cid, "name": "Q"}, format="json").status_code
        == 403
    )
    assert AuditLog.objects.filter(action="branch.created").count() == 1


def _kiosk(api, site, name="Планшет"):
    return api(site.director).post(f"{V}checkpoints/{site.cp.pk}/kiosks/", {"name": name}, format="json")


def _kiosk_qr(api, key, scheme="Kiosk"):
    return api().get(f"{V}kiosk/qr/", HTTP_AUTHORIZATION=f"{scheme} {key}")


@pytest.mark.django_db
def test_checkpoints_are_for_managers_only(site, api):
    r = api(site.director).post(
        f"{V}checkpoints/", {"branch_id": str(site.branch.pk), "name": "Склад"}, format="json"
    )
    assert r.status_code == 201 and "qr_secret" not in r.json()
    assert api(site.director).get(f"{V}checkpoints/").status_code == 200
    for who in (site.emp_it, site.head_it, site.deputy):
        assert api(who).get(f"{V}checkpoints/").status_code == 403
        url = f"{V}checkpoints/{site.cp.pk}/kiosks/"
        assert api(who).get(url).status_code == 403
        assert api(who).post(url, {"name": "Q"}, format="json").status_code == 403


@pytest.mark.django_db
def test_kiosk_gets_qr_of_its_own_checkpoint(site, api):
    """SEC-03: QR получает только подключённый экран, ни одна учётная запись его не видит."""
    created = _kiosk(api, site)
    assert created.status_code == 201
    key = created.json()["key"]
    q = _kiosk_qr(api, key)
    assert q.status_code == 200 and q["Cache-Control"] == "no-store"
    assert set(q.json()["checkpoint"]) == {"id", "name"}
    cp_id, token = q.json()["path"].removeprefix("/checkin?c=").split("&t=")
    assert cp_id == str(site.cp.pk) and qr.verify(site.cp, token)
    # сотрудник по этому коду отмечается
    scan = api(site.emp_it).post(
        f"{V}attendance/scan/", {"checkpoint_id": cp_id, "token": token}, format="json"
    )
    assert scan.status_code in (200, 201), scan.content
    # прежнего маршрута, который отдавал QR по праву пользователя, больше нет
    assert api(site.director).get(f"{V}checkpoints/{site.cp.pk}/qr/").status_code == 404
    # смена секрета обесценивает старый код, но не отключает экран
    assert api(site.director).post(f"{V}checkpoints/{site.cp.pk}/rotate-secret/").status_code == 200
    site.cp.refresh_from_db()
    assert not qr.verify(site.cp, token)
    assert qr.verify(site.cp, _kiosk_qr(api, key).json()["path"].split("&t=")[1])


@pytest.mark.django_db
def test_kiosk_key_is_stored_as_hash_and_shown_once(site, api):
    body = _kiosk(api, site).json()
    listed = api(site.director).get(f"{V}checkpoints/{site.cp.pk}/kiosks/").json()
    assert [k["id"] for k in listed] == [body["id"]] and "key" not in listed[0]
    stored = CheckpointKiosk.objects.get(pk=body["id"])
    assert body["key"] not in stored.key_hash
    log = AuditLog.objects.get(action="checkpoint.kiosk_added")
    assert body["key"] not in str(log.changes)


@pytest.mark.django_db
def test_kiosk_rejects_bad_revoked_and_disabled(site, api):
    body = _kiosk(api, site).json()
    for res in (_kiosk_qr(api, "wrong"), _kiosk_qr(api, body["key"], "Bearer"), api().get(f"{V}kiosk/qr/")):
        assert res.status_code == 401 and res.json()["error"]["code"] == "kiosk_invalid"
    site.cp.is_active = False
    site.cp.save()
    assert _kiosk_qr(api, body["key"]).status_code == 400
    site.cp.is_active = True
    site.cp.save()
    url = f"{V}checkpoints/{site.cp.pk}/kiosks/{body['id']}/"
    assert api(site.head_it).delete(url).status_code == 403
    assert api(site.director).delete(url).status_code == 204
    assert _kiosk_qr(api, body["key"]).status_code == 401
    assert api(site.director).delete(url).status_code == 404
    assert AuditLog.objects.filter(action="checkpoint.kiosk_revoked").count() == 1


@pytest.mark.django_db
def test_kiosk_limit_validation_and_last_seen(site, api):
    assert _kiosk(api, site, "").status_code == 400
    keys = [_kiosk(api, site, f"Экран {i}").json()["key"] for i in range(10)]
    assert _kiosk(api, site, "Лишний").status_code == 409
    assert CheckpointKiosk.objects.filter(last_seen_at__isnull=False).count() == 0
    _kiosk_qr(api, keys[0])
    assert CheckpointKiosk.objects.filter(last_seen_at__isnull=False).count() == 1


def test_qr_token_window():
    cp = Checkpoint(pk="00000000-0000-0000-0000-000000000001", qr_secret="s" * 64)
    now = 1_800_000_000
    tok = qr.token_for(cp, qr._window(now))
    assert qr.verify(cp, tok, now) and qr.verify(cp, tok, now + 30)
    assert (
        not qr.verify(cp, tok, now + 61) and not qr.verify(cp, "x" * 16, now) and not qr.verify(cp, "", now)
    )


# ---------------------------------------------------------------- графики и генерация смен
@pytest.mark.django_db
def test_schedule_assignment_and_generation(site, api):
    h = api(site.head_it)
    bad = h.post(
        f"{V}schedules/",
        {"name": "X", "kind": "weekly", "weekdays": [], "start_time": "09:00", "end_time": "18:00"},
        format="json",
    )
    assert bad.status_code == 400 and "weekdays" in bad.json()["error"]["details"]
    r = h.post(
        f"{V}schedules/",
        {
            "name": "5/2",
            "kind": "weekly",
            "weekdays": [1, 2, 3, 4, 5],
            "start_time": "09:00",
            "end_time": "18:00",
        },
        format="json",
    )
    assert r.status_code == 201, r.json()
    sid = r.json()["id"]
    assert api(site.emp_it).post(f"{V}schedules/", {"name": "x"}, format="json").status_code == 403
    monday = dt.date(2027, 1, 4)
    body = {
        "user_id": str(site.emp_it.pk),
        "schedule_id": sid,
        "valid_from": monday.isoformat(),
        "branch_id": str(site.branch.pk),
    }
    assert h.post(f"{V}schedule-assignments/", body, format="json").status_code == 201
    assert (
        h.post(f"{V}schedule-assignments/", body, format="json").json()["error"]["code"]
        == "assignment_overlap"
    )
    # чужой отдел невидим начальнику IT
    other = dict(body, user_id=str(site.emp_acc.pk))
    assert h.post(f"{V}schedule-assignments/", other, format="json").status_code == 404
    g = h.post(f"{V}shifts/generate/", {"start": "2027-01-04", "end": "2027-01-10"}, format="json")
    assert g.status_code == 200 and g.json() == {"created": 5, "skipped": 0}
    assert h.post(
        f"{V}shifts/generate/", {"start": "2027-01-04", "end": "2027-01-10"}, format="json"
    ).json() == {
        "created": 0,
        "skipped": 5,
    }
    s = Shift.objects.filter(user=site.emp_it).order_by("date").first()
    local = s.start_at.astimezone(tz())
    assert s.date == monday and local.hour == 9 and s.branch == site.branch and s.source == "schedule"
    lst = api(site.emp_it).get(f"{V}shifts/", {"start": "2027-01-01", "end": "2027-01-31", "user": "me"})
    assert lst.status_code == 200 and len(lst.json()) == 5 and lst.json()[0]["can_edit"] is False
    assert api(site.emp_acc).get(f"{V}shifts/", {"start": "2027-01-01", "end": "2027-01-31"}).json() == []
    # коллега по отделу видит командный график (для обмена), но не может править
    team = api(site.emp_it2).get(f"{V}shifts/", {"start": "2027-01-01", "end": "2027-01-31"}).json()
    assert len(team) == 5 and not any(s["can_edit"] for s in team)
    assert (
        api(site.head_it)
        .get(f"{V}shifts/", {"start": "2027-01-01", "end": "2027-01-31"})
        .json()[0]["can_edit"]
    )
    assert (
        api(site.head_it).get(f"{V}shifts/", {"start": "2027-01-01", "end": "2027-06-30"}).status_code == 400
    )


@pytest.mark.django_db
def test_cycle_schedule_and_night_shift():
    s = WorkSchedule(
        name="2/2",
        kind="cycle",
        cycle_pattern=[True, True, False, False],
        start_time=dt.time(20),
        end_time=dt.time(8),
    )
    anchor = dt.date(2027, 1, 1)
    assert [s.works_on(anchor + dt.timedelta(days=i), anchor) for i in range(6)] == [
        True,
        True,
        False,
        False,
        True,
        True,
    ]
    st, en = services.shift_times(anchor, s.start_time, s.end_time, dt.UTC)
    assert s.overnight and en - st == dt.timedelta(hours=12) and en.date() == dt.date(2027, 1, 2)


@pytest.mark.django_db
def test_shift_create_conflict_and_notify(site, api):
    h = api(site.head_it)
    start = timezone.now() + dt.timedelta(days=3)
    body = {
        "user_id": str(site.emp_it.pk),
        "date": services.local_date(start).isoformat(),
        "start_at": start.isoformat(),
        "end_at": (start + dt.timedelta(hours=8)).isoformat(),
    }
    r = h.post(f"{V}shifts/", body, format="json")
    assert r.status_code == 201 and r.json()["can_edit"]
    assert Notification.objects.filter(recipient=site.emp_it, type="shift_assigned").count() == 1
    assert h.post(f"{V}shifts/", body, format="json").json()["error"]["code"] == "shift_exists"
    bad = dict(body, end_at=start.isoformat())
    assert h.post(f"{V}shifts/", bad, format="json").status_code == 400
    assert api(site.emp_it).post(f"{V}shifts/", body, format="json").status_code == 403
    sid = r.json()["id"]
    assert api(site.head_acc).post(f"{V}shifts/{sid}/cancel/").status_code == 404
    c = h.post(f"{V}shifts/{sid}/cancel/", {"reason": "болезнь"}, format="json")
    assert c.status_code == 200 and c.json()["status"] == "cancelled"
    # после отмены можно снова поставить смену на этот день
    assert h.post(f"{V}shifts/", body, format="json").status_code == 201


# ---------------------------------------------------------------- отметки и табель
@pytest.mark.django_db
def test_scan_in_out_and_timesheet(site, api):
    make_shift(site.emp_it)
    e = api(site.emp_it)
    token = qr.token_for(site.cp)
    r = e.post(f"{V}attendance/scan/", {"checkpoint_id": str(site.cp.pk), "token": token}, format="json")
    assert r.status_code == 201, r.json()
    assert r.json()["mark"]["kind"] == "in" and r.json()["today"]["next_kind"] == "out"
    dup = e.post(f"{V}attendance/scan/", {"checkpoint_id": str(site.cp.pk), "token": token}, format="json")
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate_mark"
    bad = e.post(f"{V}attendance/scan/", {"checkpoint_id": str(site.cp.pk), "token": "A" * 16}, format="json")
    assert bad.status_code == 400 and "token" in bad.json()["error"]["details"]
    # отметка прихода была "давно" - имитируем ORM-ом и сканируем уход
    AttendanceMark.objects.create(
        user=site.emp_it2, kind="in", at=timezone.now() - dt.timedelta(hours=2), method="qr"
    )
    make_shift(site.emp_it2)
    r2 = api(site.emp_it2).post(
        f"{V}attendance/scan/", {"checkpoint_id": str(site.cp.pk), "token": token}, format="json"
    )
    assert r2.status_code == 201 and r2.json()["mark"]["kind"] == "out"
    day = TimesheetDay.objects.get(user=site.emp_it2, date=today())
    assert day.worked_minutes >= 119 and day.first_in is not None and day.last_out is not None
    month = today().strftime("%Y-%m")
    ts = api(site.head_it).get(f"{V}timesheet/", {"month": month})
    assert ts.status_code == 200
    emails = {row["user"]["email"] for row in ts.json()["rows"]}
    assert site.emp_it.email in emails and site.emp_acc.email not in emails
    mine = api(site.emp_it).get(f"{V}timesheet/", {"month": month}).json()
    assert [r["user"]["email"] for r in mine["rows"]] == [site.emp_it.email] and mine["can_close"] is False
    assert api(site.emp_it).get(f"{V}timesheet/{site.emp_it2.pk}/{today()}/").status_code == 404
    detail = api(site.head_it).get(f"{V}timesheet/{site.emp_it2.pk}/{today()}/").json()
    assert len(detail["marks"]) == 2 and detail["can_adjust"] is True
    assert api(site.emp_it).get(f"{V}attendance/today/").json()["next_kind"] == "out"


@pytest.mark.django_db
def test_inactive_checkpoint_rejected(site, api):
    site.cp.is_active = False
    site.cp.save()
    r = api(site.emp_it).post(
        f"{V}attendance/scan/",
        {"checkpoint_id": str(site.cp.pk), "token": qr.token_for(site.cp)},
        format="json",
    )
    assert r.status_code == 400


@pytest.mark.django_db
def test_absent_and_adjust(site, api):
    start = timezone.now() - dt.timedelta(hours=12)
    make_shift(site.emp_it, start=start, hours=8)
    from django.db import transaction

    with transaction.atomic():
        row = services.recompute_day(site.emp_it, services.local_date(start))
    assert row.status == "absent"
    url = f"{V}timesheet/{site.emp_it.pk}/{row.date}/"
    assert api(site.head_it).patch(url, {"status": "sick"}, format="json").status_code == 400  # без причины
    assert api(site.head_acc).patch(url, {"status": "sick", "reason": "x"}, format="json").status_code == 404
    assert api(site.emp_it).patch(url, {"status": "sick", "reason": "x"}, format="json").status_code == 403
    r = api(site.head_it).patch(url, {"status": "sick", "reason": "больничный лист"}, format="json")
    assert r.status_code == 200 and r.json()["day"]["status"] == "sick" and r.json()["day"]["is_adjusted"]
    with transaction.atomic():
        services.recompute_day(site.emp_it, row.date)
    assert TimesheetDay.objects.get(pk=row.pk).status == "sick"  # авторасчёт не перезаписывает
    assert AuditLog.objects.filter(action="timesheet.adjusted", target_user=site.emp_it).exists()
    r = api(site.head_it).patch(url, {"reset": True}, format="json")
    assert r.json()["day"]["status"] == "absent" and r.json()["day"]["is_adjusted"] is False


@pytest.mark.django_db
def test_manual_mark_and_immutability(site, api):
    make_shift(site.emp_it)
    at = timezone.now() - dt.timedelta(hours=1)
    body = {"user_id": str(site.emp_it.pk), "kind": "in", "at": at.isoformat(), "note": "забыл отметиться"}
    assert api(site.emp_it).post(f"{V}attendance/manual/", body, format="json").status_code == 403
    assert api(site.head_acc).post(f"{V}attendance/manual/", body, format="json").status_code == 404
    selfbody = dict(body, user_id=str(site.head_it.pk))
    assert api(site.head_it).post(f"{V}attendance/manual/", selfbody, format="json").status_code == 403
    r = api(site.head_it).post(f"{V}attendance/manual/", body, format="json")
    assert (
        r.status_code == 201
        and r.json()["method"] == "manual"
        and r.json()["created_by"]["id"] == str(site.head_it.pk)
    )
    future = dict(body, at=(timezone.now() + dt.timedelta(hours=1)).isoformat())
    assert api(site.head_it).post(f"{V}attendance/manual/", future, format="json").status_code == 400
    m = AttendanceMark.objects.get(pk=r.json()["id"])
    with pytest.raises(ImmutableError):
        m.save()
    with pytest.raises(ImmutableError):
        AttendanceMark.objects.filter(pk=m.pk).delete()


@pytest.mark.django_db
def test_period_close_blocks_changes(site, api):
    month = today().strftime("%Y-%m")
    assert api(site.head_it).post(f"{V}timesheet/periods/{month}/close/").status_code == 403
    assert api(site.emp_it).post(f"{V}timesheet/periods/{month}/close/").status_code == 403
    r = api(site.director).post(f"{V}timesheet/periods/{month}/close/")
    assert r.status_code == 200 and r.json()["status"] == "closed"
    start = timezone.now()
    body = {
        "user_id": str(site.emp_it.pk),
        "date": today().isoformat(),
        "start_at": start.isoformat(),
        "end_at": (start + dt.timedelta(hours=1)).isoformat(),
    }
    res = api(site.head_it).post(f"{V}shifts/", body, format="json")
    assert res.status_code == 409 and res.json()["error"]["code"] == "period_closed"
    scan = api(site.emp_it).post(
        f"{V}attendance/scan/",
        {"checkpoint_id": str(site.cp.pk), "token": qr.token_for(site.cp)},
        format="json",
    )
    assert scan.status_code == 409
    assert api(site.director).get(f"{V}timesheet/", {"month": month}).json()["period"]["status"] == "closed"
    assert api(site.director).post(f"{V}timesheet/periods/{month}/reopen/").json()["status"] == "open"
    assert AuditLog.objects.filter(action__startswith="timesheet.period_").count() == 2


# ---------------------------------------------------------------- сверхурочные
@pytest.mark.django_db
def test_overtime_flow(site, api):
    make_shift(site.emp_it)
    e = api(site.emp_it)
    r = e.post(
        f"{V}overtime/", {"date": today().isoformat(), "minutes": 90, "reason": "релиз"}, format="json"
    )
    assert r.status_code == 201 and r.json()["can_cancel"] and not r.json()["can_decide"]
    oid = r.json()["id"]
    assert Notification.objects.filter(recipient=site.head_it, type="overtime_requested").exists()
    assert (
        e.post(
            f"{V}overtime/", {"date": today().isoformat(), "minutes": 5, "reason": "x"}, format="json"
        ).status_code
        == 400
    )
    assert e.post(f"{V}overtime/{oid}/decide/", {"approve": True}, format="json").status_code == 403
    assert (
        api(site.head_acc).post(f"{V}overtime/{oid}/decide/", {"approve": True}, format="json").status_code
        == 404
    )
    lst = api(site.head_it).get(f"{V}overtime/", {"scope": "approvals", "status": "pending"}).json()
    assert [x["id"] for x in lst] == [oid] and lst[0]["can_decide"]
    assert e.get(f"{V}overtime/", {"scope": "approvals"}).status_code == 403
    d = api(site.head_it).post(
        f"{V}overtime/{oid}/decide/", {"approve": True, "comment": "ок"}, format="json"
    )
    assert d.status_code == 200 and d.json()["status"] == "approved"
    assert (
        api(site.head_it).post(f"{V}overtime/{oid}/decide/", {"approve": False}, format="json").status_code
        == 409
    )
    assert TimesheetDay.objects.get(user=site.emp_it, date=today()).overtime_minutes == 90
    assert Notification.objects.filter(recipient=site.emp_it, type="overtime_decided").exists()
    # начальник не согласует сам себе
    own = api(site.head_it).post(
        f"{V}overtime/", {"date": today().isoformat(), "minutes": 30, "reason": "x"}, format="json"
    )
    assert own.json()["can_decide"] is False
    assert (
        api(site.head_it)
        .post(f"{V}overtime/{own.json()['id']}/decide/", {"approve": True}, format="json")
        .status_code
        == 403
    )


# ---------------------------------------------------------------- обмен сменами
@pytest.mark.django_db
def test_shift_swap_flow(site, api):
    base = timezone.now() + dt.timedelta(days=5)
    a = make_shift(site.emp_it, start=base)
    b = make_shift(site.emp_it2, start=base + dt.timedelta(days=1))
    e = api(site.emp_it)
    body = {
        "requester_shift_id": str(a.pk),
        "target_user_id": str(site.emp_it2.pk),
        "target_shift_id": str(b.pk),
    }
    assert (
        e.post(f"{V}shift-swaps/", dict(body, requester_shift_id=str(b.pk)), format="json").status_code == 400
    )
    r = e.post(f"{V}shift-swaps/", body, format="json")
    assert r.status_code == 201 and r.json()["status"] == "pending_peer"
    sid = r.json()["id"]
    assert e.post(f"{V}shift-swaps/", body, format="json").json()["error"]["code"] == "swap_pending"
    assert Notification.objects.filter(recipient=site.emp_it2, type="swap_requested").exists()
    assert e.post(f"{V}shift-swaps/{sid}/respond/", {"accept": True}, format="json").status_code == 403
    assert (
        api(site.emp_acc).post(f"{V}shift-swaps/{sid}/respond/", {"accept": True}, format="json").status_code
        == 404
    )
    assert (
        api(site.head_it).post(f"{V}shift-swaps/{sid}/decide/", {"approve": True}, format="json").status_code
        == 409
    )
    p = api(site.emp_it2).post(f"{V}shift-swaps/{sid}/respond/", {"accept": True}, format="json")
    assert p.json()["status"] == "pending_manager"
    lst = api(site.head_it).get(f"{V}shift-swaps/", {"scope": "approvals"}).json()
    assert lst[0]["can_decide"] is True
    assert (
        api(site.head_acc).post(f"{V}shift-swaps/{sid}/decide/", {"approve": True}, format="json").status_code
        == 404
    )
    # отмена смены с открытой заявкой запрещена
    assert api(site.head_it).post(f"{V}shifts/{a.pk}/cancel/").status_code == 409
    d = api(site.head_it).post(f"{V}shift-swaps/{sid}/decide/", {"approve": True}, format="json")
    assert d.status_code == 200 and d.json()["status"] == "approved"
    a.refresh_from_db()
    b.refresh_from_db()
    assert a.user == site.emp_it2 and b.user == site.emp_it and a.source == b.source == "swap"
    assert Notification.objects.filter(type="swap_decided").count() == 2
    assert AuditLog.objects.filter(action="swap.decided").exists()


@pytest.mark.django_db
def test_swap_give_away_and_cancel(site, api):
    a = make_shift(site.emp_it, start=timezone.now() + dt.timedelta(days=2))
    e = api(site.emp_it)
    r = e.post(
        f"{V}shift-swaps/",
        {"requester_shift_id": str(a.pk), "target_user_id": str(site.emp_it2.pk)},
        format="json",
    )
    assert r.status_code == 201
    assert e.post(f"{V}shift-swaps/{r.json()['id']}/cancel/").json()["status"] == "cancelled"
    past = make_shift(site.emp_it, start=timezone.now() - dt.timedelta(days=3))
    bad = e.post(
        f"{V}shift-swaps/",
        {"requester_shift_id": str(past.pk), "target_user_id": str(site.emp_it2.pk)},
        format="json",
    )
    assert bad.status_code == 400


# ---------------------------------------------------------------- запросы
@pytest.mark.django_db
def test_shift_list_query_count(site, api, django_assert_max_num_queries):
    for i, u in enumerate((site.emp_it, site.emp_it2, site.head_it)):
        for d in range(5):
            make_shift(u, start=timezone.now() + dt.timedelta(days=d + 1, minutes=i))
    c = api(site.director)
    start, end = today().isoformat(), (today() + dt.timedelta(days=10)).isoformat()
    with django_assert_max_num_queries(12):
        r = c.get(f"{V}shifts/", {"start": start, "end": end})
    assert r.status_code == 200 and len(r.json()) == 15
