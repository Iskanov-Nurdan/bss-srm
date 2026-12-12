import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.finance import services
from apps.finance.models import Invoice, InvoiceLine
from apps.finance.tasks import mark_overdue
from apps.finance.tests.conftest import A, future, idem, make_enrollment, make_student
from apps.finance.tests.test_payments import inv, invoice, pay, post

pytestmark = pytest.mark.django_db


def body(fin, **kw):
    return {
        "company_id": str(fin.company.pk),
        "branch_id": str(fin.a.pk),
        "party_name": "ОсОО Клиент",
        "due_on": str(future()),
        "lines": [
            {"title": "Курс", "quantity": "2", "unit_price": "1500.50", "discount": "100.00"},
            {"title": "Материалы", "unit_price": "333.33"},
        ],
        **kw,
    }


# ------------------------------------------------------------------- счета
def test_invoice_totals_numbering_and_immutability(api, fin):
    r = api(fin.op_a).post(A + "invoices/", body(fin), format="json")
    assert r.status_code == 201, r.json()
    d = r.json()
    assert d["status"] == "draft" and d["number"] is None and d["total"] == "3234.33"  # 2*1500.50-100+333.33
    assert [ln["amount"] for ln in d["lines"]] == ["2901.00", "333.33"]
    assert api(fin.op_a).post(f"{A}invoices/{d['id']}/issue/").status_code == 403  # оператор не выставляет
    issued = api(fin.acc_a).post(f"{A}invoices/{d['id']}/issue/")
    assert issued.status_code == 200 and issued.json()["status"] == "issued"
    year = timezone.localdate().year
    assert issued.json()["number"] == f"INV-{year}-000001"
    second = api(fin.acc_a).post(A + "invoices/", body(fin), format="json").json()["id"]
    assert api(fin.acc_a).post(f"{A}invoices/{second}/issue/").json()["number"] == f"INV-{year}-000002"
    other = api(fin.chief).post(
        A + "invoices/", body(fin, company_id=str(fin.other_company.pk), branch_id=None), format="json"
    )
    num = api(fin.chief).post(f"{A}invoices/{other.json()['id']}/issue/").json()["number"]
    assert num == f"INV-{year}-000001"  # нумерация по компании и году
    again = api(fin.acc_a).post(f"{A}invoices/{d['id']}/issue/")
    assert again.status_code == 409
    e = api(fin.acc_a).patch(f"{A}invoices/{d['id']}/", {"due_on": str(future(20))}, format="json")
    assert e.status_code == 409 and e.json()["error"]["code"] == "immutable_record"
    assert AuditLog.objects.filter(action="finance.invoice_issued").count() == 3


def test_invoice_validation_and_scope(api, fin):
    c = api(fin.acc_a)
    assert c.post(A + "invoices/", body(fin, lines=[]), format="json").status_code == 400
    assert c.post(A + "invoices/", body(fin, party_name=""), format="json").status_code == 400
    bad = body(fin, lines=[{"title": "x", "unit_price": "10", "discount": "20"}])
    assert c.post(A + "invoices/", bad, format="json").status_code == 400  # скидка больше суммы
    zero = body(fin, lines=[{"title": "x", "unit_price": "0"}])
    assert c.post(A + "invoices/", zero, format="json").status_code == 400
    assert c.post(A + "invoices/", body(fin, branch_id=str(fin.b.pk)), format="json").status_code == 403
    assert api(fin.mgr_a).post(A + "invoices/", body(fin), format="json").status_code == 403
    iid = c.post(A + "invoices/", body(fin), format="json").json()["id"]
    assert api(fin.acc_b).get(f"{A}invoices/{iid}/").status_code == 404
    assert api(fin.acc_b).get(A + "invoices/").json()["count"] == 0
    assert api(fin.director).get(f"{A}invoices/{iid}/").status_code == 200
    past = c.post(f"{A}invoices/{iid}/issue/")
    assert past.status_code == 200
    stale = c.post(A + "invoices/", body(fin, due_on="2020-01-01"), format="json").json()["id"]
    assert c.post(f"{A}invoices/{stale}/issue/").status_code == 400  # срок в прошлом


def test_void_archive_and_payments_block(api, fin):
    draft = api(fin.acc_a).post(A + "invoices/", body(fin), format="json").json()["id"]
    assert api(fin.acc_a).delete(f"{A}invoices/{draft}/").status_code == 403
    assert api(fin.chief).delete(f"{A}invoices/{draft}/").status_code == 204
    assert api(fin.chief).get(f"{A}invoices/{draft}/").status_code == 404
    iid = invoice(api, fin.acc_a, fin, "100.00")
    assert api(fin.chief).delete(f"{A}invoices/{iid}/").status_code == 409  # выставленный аннулируется
    assert api(fin.acc_a).post(f"{A}invoices/{iid}/void/", {"reason": "x"}, format="json").status_code == 403
    assert api(fin.chief).post(f"{A}invoices/{iid}/void/", {}, format="json").status_code == 400
    pid = pay(api, fin.op_a, fin.cash_a, "40.00").json()["id"]
    post(api, fin.chief, pid, allocations=[{"invoice_id": iid, "amount": "40.00"}])
    blocked = api(fin.chief).post(f"{A}invoices/{iid}/void/", {"reason": "ошибка"}, format="json")
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "invoice_has_payments"
    api(fin.chief).post(f"{A}payments/{pid}/reverse/", {"reason": "возврат"}, format="json")
    ok = api(fin.chief).post(f"{A}invoices/{iid}/void/", {"reason": "ошибка"}, format="json")
    assert ok.status_code == 200 and ok.json()["status"] == "void"
    assert (
        api(fin.chief).post(f"{A}invoices/{iid}/void/", {"reason": "ещё"}, format="json").status_code == 409
    )


def test_overdue_marking_is_idempotent(api, fin, monkeypatch):
    iid = invoice(api, fin.acc_a, fin, "100.00")
    monkeypatch.setattr(services, "_today", lambda: timezone.localdate() + dt.timedelta(days=30))
    assert mark_overdue() == 1 and mark_overdue() == 0
    assert inv(api, fin.chief, iid)["status"] == "overdue"
    pid = pay(api, fin.op_a, fin.cash_a, "30.00").json()["id"]
    post(api, fin.chief, pid, allocations=[{"invoice_id": iid, "amount": "30.00"}])
    after = inv(api, fin.chief, iid)
    assert (
        after["status"] == "overdue" and after["paid_total"] == "30.00"
    )  # просрочка не снимается частичной оплатой
    pid2 = pay(api, fin.op_a, fin.cash_a, "70.00").json()["id"]
    post(api, fin.chief, pid2, allocations=[{"invoice_id": iid, "amount": "70.00"}])
    assert inv(api, fin.chief, iid)["status"] == "paid"


def test_invoice_pdf(api, fin):
    iid = invoice(api, fin.acc_a, fin, "100.00")
    r = api(fin.acc_a).get(f"{A}invoices/{iid}/pdf/")
    assert r.status_code == 200 and r["Content-Type"] == "application/pdf" and r.content.startswith(b"%PDF")
    draft = api(fin.acc_a).post(A + "invoices/", body(fin), format="json").json()["id"]
    assert api(fin.acc_a).get(f"{A}invoices/{draft}/pdf/").status_code == 404
    assert api(fin.acc_b).get(f"{A}invoices/{iid}/pdf/").status_code == 404


def test_invoice_list_query_count_constant(api, fin):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    invoice(api, fin.acc_a, fin)
    with CaptureQueriesContext(connection) as few:
        api(fin.chief).get(A + "invoices/")
    for _ in range(4):
        invoice(api, fin.acc_a, fin)
    with CaptureQueriesContext(connection) as many:
        r = api(fin.chief).get(A + "invoices/")
    assert r.json()["count"] == 5 and len(many) == len(few)


# ------------------------------------------------------------ оплаты студентов
def schedule(api, who, enrollment, n=3, first=None):
    return api(who).post(
        f"{A}enrollments/{enrollment.pk}/charge-schedule/",
        {"installments": n, "first_due_on": str(first or future(5))},
        format="json",
    )


def test_charge_schedule_and_balance(api, fin):
    student = make_student(fin, fin.a)
    enrollment = make_enrollment(fin, student, "10000.00")
    first = timezone.localdate() + dt.timedelta(days=5)
    r = schedule(api, fin.acc_a, enrollment, 3, first)
    assert r.status_code == 201, r.json()
    assert [i["total"] for i in r.json()] == ["3333.33", "3333.33", "3333.34"]  # остаток в последнем
    assert all(i["status"] == "issued" and i["number"] for i in r.json())
    assert len({i["due_on"] for i in r.json()}) == 3 and r.json()[0]["due_on"] == str(first)
    assert sum(Decimal(i["total"]) for i in r.json()) == Decimal("10000.00")
    assert InvoiceLine.objects.filter(enrollment=enrollment).count() == 3
    repeat = schedule(api, fin.acc_a, enrollment)
    assert repeat.status_code == 409 and repeat.json()["error"]["code"] == "schedule_exists"
    assert Invoice.objects.filter(student=student).count() == 3  # повтор не дублирует
    bal = api(fin.acc_a).get(f"{A}students/{student.pk}/balance/").json()
    assert (bal["charged"], bal["paid"], bal["debt"], bal["overdue_debt"]) == (
        "10000.00",
        "0.00",
        "10000.00",
        "0.00",
    )
    # оплата первого взноса
    first_inv = r.json()[0]["id"]
    pid = pay(api, fin.op_a, fin.cash_a, "3333.33", payer_id=str(student.person_id)).json()["id"]
    post(api, fin.chief, pid, allocations=[{"invoice_id": first_inv, "amount": "3333.33"}])
    bal = api(fin.acc_a).get(f"{A}students/{student.pk}/balance/").json()
    assert (bal["charged"], bal["paid"], bal["debt"]) == ("10000.00", "3333.33", "6666.67")
    assert api(fin.mgr_a).get(f"{A}students/{student.pk}/balance/").status_code == 200
    # баланс = сумма счетов - сумма распределений
    from apps.finance.models import PaymentAllocation

    assert sum(a.amount for a in PaymentAllocation.objects.filter(reversed_at__isnull=True)) == Decimal(
        bal["paid"]
    )


def test_schedule_and_balance_permissions(api, fin):
    student = make_student(fin, fin.a)
    enrollment = make_enrollment(fin, student)
    assert schedule(api, fin.mgr_a, enrollment).status_code == 403  # менеджер только смотрит баланс
    assert schedule(api, fin.op_a, enrollment).status_code == 403
    assert schedule(api, fin.acc_b, enrollment).status_code in (403, 404)
    assert api(fin.acc_b).get(f"{A}students/{student.pk}/balance/").status_code in (403, 404)
    assert api(fin.mgr_b).get(f"{A}students/{student.pk}/balance/").status_code == 404  # чужой филиал
    assert api(fin.op_a).get(f"{A}students/{student.pk}/balance/").status_code == 403
    assert api(fin.emp_it).get(f"{A}students/{student.pk}/balance/").status_code == 403
    assert schedule(api, fin.acc_a, enrollment, 13).status_code == 400
    assert schedule(api, fin.acc_a, enrollment, 2, first=dt.date(2020, 1, 1)).status_code == 400
    free = make_enrollment(fin, make_student(fin, fin.a, "Петров"), "0.00")
    assert schedule(api, fin.acc_a, free).status_code == 400
    assert Invoice.objects.count() == 0
    assert schedule(api, fin.chief, enrollment, 1).status_code == 201


def test_schedule_is_atomic(api, fin, monkeypatch):
    student = make_student(fin, fin.a)
    enrollment = make_enrollment(fin, student, "900.00")
    calls = {"n": 0}
    original = services._issue_locked

    def flaky(invoice, actor):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("сбой на втором взносе")
        return original(invoice, actor)

    monkeypatch.setattr(services, "_issue_locked", flaky)
    with pytest.raises(RuntimeError):
        services.create_charge_schedule(fin.chief, enrollment.pk, 3, future(3))
    assert Invoice.objects.count() == 0 and InvoiceLine.objects.count() == 0  # всё откатилось
    monkeypatch.undo()
    assert schedule(api, fin.chief, enrollment).status_code == 201


def test_add_months_end_of_month():
    assert services._add_months(dt.date(2026, 1, 31), 1) == dt.date(2026, 2, 28)
    assert services._add_months(dt.date(2026, 11, 15), 3) == dt.date(2027, 2, 15)
    assert idem()


def test_invoice_for_student_uses_finance_scope(api, fin):
    student = make_student(fin, fin.a)
    other = make_student(fin, fin.b, "Сидоров")
    ok = api(fin.acc_a).post(
        A + "invoices/", {**body(fin), "party_name": "", "student_id": str(student.pk)}, format="json"
    )
    assert ok.status_code == 201 and ok.json()["student_id"] == str(student.pk)
    assert ok.json()["person_id"] == str(student.person_id) and ok.json()["branch_id"] == str(fin.a.pk)
    bad = api(fin.acc_a).post(A + "invoices/", {**body(fin), "student_id": str(other.pk)}, format="json")
    assert bad.status_code == 400  # студент чужого филиала не раскрывается


def test_invoice_list_shows_and_searches_person_name(api, fin):
    student = make_student(fin, fin.a, "Асанов")
    schedule(api, fin.acc_a, make_enrollment(fin, student, "100.00"), 1)
    invoice(api, fin.acc_a, fin)
    first = student.person.first_name
    for query in ("асанов", f"{first} Асанов"):
        rows = api(fin.acc_a).get(A + "invoices/", {"search": query}).json()["results"]
        assert [r["person_name"] for r in rows] == [str(student.person)]
    assert api(fin.acc_a).get(A + "invoices/", {"search": "Нетакого"}).json()["count"] == 0


def test_invoice_list_query_count(api, fin, django_assert_max_num_queries):
    for n in range(8):
        schedule(api, fin.acc_a, make_enrollment(fin, make_student(fin, fin.a, f"Студент{n}"), "100.00"), 1)
    client = api(fin.acc_a)
    client.get(A + "invoices/")  # прогрев кэша прав
    with django_assert_max_num_queries(8):
        assert client.get(A + "invoices/").json()["count"] == 8
