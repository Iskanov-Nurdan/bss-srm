"""Импорт/экспорт Excel: смены (экспорт, шаблон, импорт с dry_run) и табель (экспорт)."""

import datetime as dt
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook, load_workbook

from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.organizations.models import Branch, Company
from apps.timekeeping import services
from apps.timekeeping.excel import SHIFT_COLUMNS
from apps.timekeeping.models import Shift, ShiftStatus

V = "/api/v1/"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def site(world):
    company = Company.objects.create(organization=world.org, name="ОсОО Пример")
    world.branch = Branch.objects.create(company=company, name="Главный офис")
    return world


def future(days=3):
    return services.local_date(dt.datetime.now(dt.UTC)) + dt.timedelta(days=days)


def xlsx(rows, header=None, name="shifts.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.title = "Смены"
    ws.append(header or SHIFT_COLUMNS)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=XLSX)


def row(email, day, start="09:00", end="18:00", brk=60, branch="", note=""):
    return [email, "", "", day, start, end, brk, branch, note]


def post_import(client, f, dry_run):
    return client.post(
        f"{V}shifts/import/", {"file": f, "dry_run": "true" if dry_run else "false"}, format="multipart"
    )


def make_shift(user, day, start_h=9, hours=9):
    start = dt.datetime.combine(day, dt.time(start_h), tzinfo=services.org_tz())
    return Shift.objects.create(
        user=user, date=day, start_at=start, end_at=start + dt.timedelta(hours=hours), break_minutes=60
    )


# ---------------------------------------------------------------- импорт
@pytest.mark.django_db
def test_import_dry_run_then_apply(site, api):
    d1, d2 = future(3), future(4)
    rows = [
        row("emp.it@corp.kg", d1),
        row("EMP.IT2@corp.kg", d2.strftime("%d.%m.%Y"), "20:00", "08:00", 30, "Главный офис"),
    ]
    head = api(site.head_it)

    r = post_import(head, xlsx(rows), dry_run=True)
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body == {
        "dry_run": True,
        "applied": False,
        "total": 2,
        "created": 2,
        "updated": 0,
        "unchanged": 0,
        "errors": [],
    }
    assert not Shift.objects.exists()

    r = post_import(head, xlsx(rows), dry_run=False)
    assert r.json()["applied"] is True and r.json()["created"] == 2
    night = Shift.objects.get(user=site.emp_it2)
    tz = services.org_tz()
    assert night.date == d2 and night.branch == site.branch and night.break_minutes == 30
    assert night.start_at.astimezone(tz).hour == 20 and night.end_at.astimezone(
        tz
    ).date() == d2 + dt.timedelta(days=1)
    # одно сводное уведомление на сотрудника, а не на каждую смену
    assert Notification.objects.filter(recipient=site.emp_it, type="shift_assigned").count() == 1
    assert AuditLog.objects.filter(action="shift.imported").count() == 1
    assert AuditLog.objects.filter(action="shift.created").count() == 2

    # повторный импорт: без изменений; изменённое время - обновление существующей смены
    again = post_import(head, xlsx(rows), dry_run=False).json()
    assert again["unchanged"] == 2 and again["created"] == 0
    rows[0] = row("emp.it@corp.kg", d1, "10:00", "19:00")
    upd = post_import(head, xlsx(rows), dry_run=False).json()
    assert upd["updated"] == 1 and Shift.objects.filter(status=ShiftStatus.PLANNED).count() == 2


@pytest.mark.django_db
def test_import_all_or_nothing_with_row_errors(site, api):
    d = future(3)
    rows = [
        row("emp.it@corp.kg", d),  # ок
        row("nobody@corp.kg", d),  # нет такого
        row("emp.acc@corp.kg", d),  # чужой отдел для head_it
        row("emp.it2@corp.kg", "32.13.2026"),  # плохая дата
        row("emp.it2@corp.kg", d, "9", "18:00"),  # плохое время
        row("emp.it2@corp.kg", d, brk=500),  # перерыв вне диапазона
        row("emp.it@corp.kg", d),  # дубль строки 2
        row("emp.it2@corp.kg", d, branch="Марс"),  # нет филиала
    ]
    r = post_import(api(site.head_it), xlsx(rows), dry_run=False)
    assert r.status_code == 200
    body = r.json()
    assert body["applied"] is False
    got = {(e["row"], e["field"]) for e in body["errors"]}
    assert got == {
        (3, "email"),
        (4, "email"),
        (5, "date"),
        (6, "start"),
        (7, "break"),
        (8, "date"),
        (9, "branch"),
    }
    assert not Shift.objects.exists()


@pytest.mark.django_db
def test_import_service_errors_roll_back(site, api):
    d = future(3)
    month = d.strftime("%Y-%m")
    assert api(site.director).post(f"{V}timesheet/periods/{month}/close/").status_code == 200
    r = post_import(api(site.director), xlsx([row("emp.it@corp.kg", d)]), dry_run=True).json()
    assert r["applied"] is False and r["errors"][0]["row"] == 2 and "закрыт" in r["errors"][0]["message"]


@pytest.mark.django_db
def test_import_permissions_and_file_validation(site, api):
    f = xlsx([row("emp.it@corp.kg", future())])
    assert post_import(api(site.emp_it), f, dry_run=True).status_code == 403
    assert post_import(api(site.observer), f, dry_run=True).status_code == 403
    no_file = api(site.head_it).post(f"{V}shifts/import/", {"dry_run": "true"}, format="multipart")
    assert no_file.status_code == 400 and "file" in no_file.json()["error"]["details"]
    bad = SimpleUploadedFile("x.xlsx", b"not an excel", content_type=XLSX)
    r = post_import(api(site.head_it), bad, dry_run=True)
    assert r.status_code == 400 and "file" in r.json()["error"]["details"]
    r = post_import(api(site.head_it), xlsx([["a@b.c", "x"]], header=["Email", "Что-то"]), dry_run=True)
    assert r.status_code == 400 and "Дата" in r.json()["error"]["details"]["file"][0]
    r = post_import(
        api(site.head_it), SimpleUploadedFile("x.csv", b"a;b", content_type="text/csv"), dry_run=True
    )
    assert r.status_code == 400


# ---------------------------------------------------------------- экспорт
@pytest.mark.django_db
def test_shift_export_roundtrip_and_scope(site, api):
    d = future(2)
    make_shift(site.emp_it, d)
    make_shift(site.emp_acc, d)
    params = {"start": d.isoformat(), "end": (d + dt.timedelta(days=6)).isoformat()}
    r = api(site.head_it).get(f"{V}shifts/export/", params)
    assert r.status_code == 200 and r["Content-Type"] == XLSX
    assert "attachment" in r["Content-Disposition"]
    wb = load_workbook(io.BytesIO(r.content))
    ws = wb["Смены"]
    data = list(ws.iter_rows(min_row=2, values_only=True))
    assert [x[0] for x in data] == ["emp.it@corp.kg"]  # чужой отдел не виден
    assert data[0][4:6] == ("09:00", "18:00")
    assert "Сетка" in wb.sheetnames
    assert AuditLog.objects.filter(action="shift.exported").exists()
    # экспорт можно загрузить обратно без изменений
    up = SimpleUploadedFile("back.xlsx", r.content, content_type=XLSX)
    back = post_import(api(site.head_it), up, dry_run=True).json()
    assert back["errors"] == [] and back["unchanged"] == 1
    # сотрудник видит свой отдел (командный график), диапазон обязателен
    assert api(site.emp_it).get(f"{V}shifts/export/", params).status_code == 200
    assert api(site.emp_it).get(f"{V}shifts/export/").status_code == 400


@pytest.mark.django_db
def test_shift_template(site, api):
    r = api(site.head_it).get(f"{V}shifts/import/template/")
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert [c.value for c in wb["Смены"][1]] == SHIFT_COLUMNS
    assert api(site.emp_it).get(f"{V}shifts/import/template/").status_code == 403


@pytest.mark.django_db
def test_timesheet_export(site, api):
    d = future(-1) if future(-1).month == future(0).month else future(0)
    make_shift(site.emp_it, d)
    services.recompute_day(site.emp_it, d)
    month = d.strftime("%Y-%m")
    r = api(site.head_it).get(f"{V}timesheet/export/", {"month": month})
    assert r.status_code == 200 and r["Content-Type"] == XLSX
    ws = load_workbook(io.BytesIO(r.content)).active
    names = [ws.cell(row=i, column=1).value for i in range(5, 12)]
    assert site.emp_it.full_name in names and site.emp_acc.full_name not in names
    header = [c.value for c in ws[4]]
    assert header[0] == "Сотрудник" and "Отработано, ч" in header
    assert AuditLog.objects.filter(action="timesheet.exported").exists()
    assert api(site.head_it).get(f"{V}timesheet/export/", {"month": "2026-13"}).status_code == 400
