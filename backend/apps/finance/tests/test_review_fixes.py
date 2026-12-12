"""Находки ревью feat/finance-core: каждый пункт сначала воспроизведён тестом."""

import uuid

import pytest
from django.db import DatabaseError, connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import Role, RoleAssignment
from apps.accounts.scopes import invalidate_user
from apps.finance.models import FinAccount, Invoice, InvoiceLine, PaymentAllocation
from apps.finance.tests.conftest import A, idem, make_enrollment, make_student
from apps.finance.tests.test_payments import inv, invoice, pay, post

pytestmark = pytest.mark.django_db


def grant(user, role, scope_type, scope_id=None):
    RoleAssignment.objects.create(
        user=user, role=Role.objects.get(code=role), scope_type=scope_type, scope_id=scope_id
    )
    invalidate_user(user.pk)  # права кэшируются в Redis


def posted(api, fin, amount="300.00"):
    pid = pay(api, fin.op_a, fin.cash_a, amount).json()["id"]
    assert post(api, fin.chief, pid).status_code == 200
    return pid


# ----------------------------------------------------------------- M1
def test_m1_allocate_requires_key_and_replay_is_not_applied_twice(api, fin):
    iid = invoice(api, fin.acc_a, fin, "300.00")
    pid = posted(api, fin)
    body = {"allocations": [{"invoice_id": iid, "amount": "100.00"}]}
    url = f"{A}payments/{pid}/allocate/"
    assert api(fin.acc_a).post(url, body, format="json").status_code == 400  # ключ обязателен
    key = idem()
    first = api(fin.acc_a).post(url, body, format="json", **key)
    again = api(fin.acc_a).post(url, body, format="json", **key)
    assert first.status_code == again.status_code == 200
    assert again["Idempotent-Replayed"] == "true"
    assert inv(api, fin.chief, iid)["paid_total"] == "100.00"
    # новый ключ - осознанное второе распределение, оно суммируется
    assert api(fin.acc_a).post(url, body, format="json", **idem()).status_code == 200
    assert inv(api, fin.chief, iid)["paid_total"] == "200.00"


# ----------------------------------------------------------------- M2
def invoice_b(api, fin, amount="300.00"):
    r = api(fin.acc_b).post(
        A + "invoices/",
        {
            "company_id": str(fin.company.pk),
            "branch_id": str(fin.b.pk),
            "party_name": "Ош",
            "due_on": str(__import__("datetime").date.today() + __import__("datetime").timedelta(days=9)),
            "lines": [{"title": "Обучение", "unit_price": amount}],
        },
        format="json",
    )
    iid = r.json()["id"]
    assert api(fin.chief).post(f"{A}invoices/{iid}/issue/").status_code == 200
    return iid


def test_m2_allocation_to_foreign_branch_needs_rights_there(api, fin):
    iid = invoice_b(api, fin)
    pid = posted(api, fin)
    grant(fin.acc_a, "operator", "branch", fin.b.pk)  # в Ош только просмотр счетов
    body = {"allocations": [{"invoice_id": iid, "amount": "100.00"}]}
    r = api(fin.acc_a).post(f"{A}payments/{pid}/allocate/", body, format="json", **idem())
    assert r.status_code in (400, 403), r.json()
    assert inv(api, fin.chief, iid)["paid_total"] == "0.00"
    grant(fin.acc_a, "accountant", "branch", fin.b.pk)  # полноценные права в Ош
    fresh = type(fin.acc_a).objects.get(pk=fin.acc_a.pk)  # контекст прав кэшируется на объекте пользователя
    ok = api(fresh).post(f"{A}payments/{pid}/allocate/", body, format="json", **idem())
    assert ok.status_code == 200, ok.json()
    assert inv(api, fin.chief, iid)["paid_total"] == "100.00"


# ----------------------------------------------------------------- M3
def service_body(fin, enrollment_id, **kw):
    import datetime as dt

    return {
        "company_id": fin.company.pk,
        "branch_id": fin.a.pk,
        "party_name": "Иванов",
        "due_on": dt.date.today() + dt.timedelta(days=9),
        "lines": [{"title": "Обучение", "unit_price": "100", "enrollment_id": enrollment_id}],
        **kw,
    }


def test_m3_invoice_line_enrollment_is_validated(fin):
    """Через REST поле не принимается (сериализатор его отбрасывает); сервис вызывают другие модули, поэтому проверяет сам."""
    from apps.common.exceptions import ApiError
    from apps.finance import services

    with pytest.raises(ApiError) as err:  # было: IntegrityError -> 500
        services.create_invoice(fin.acc_a, service_body(fin, uuid.uuid4()))
    assert err.value.status_code == 400 and "lines.0.enrollment_id" in err.value.details
    foreign = make_enrollment(fin, make_student(fin, fin.b, "Ошский"))
    with pytest.raises(ApiError) as err:
        services.create_invoice(fin.acc_a, service_body(fin, foreign.pk))
    assert err.value.status_code == 400
    assert not InvoiceLine.objects.filter(enrollment=foreign).exists()  # график чужого филиала не блокируется
    own = make_enrollment(fin, make_student(fin, fin.a))
    assert services.create_invoice(fin.acc_a, service_body(fin, own.pk)).pk


# ----------------------------------------------------------------- низкие
def test_paid_at_cannot_be_moved_to_future_on_patch_and_posted_is_frozen(api, fin):
    pid = pay(api, fin.op_a, fin.cash_a).json()["id"]
    r = api(fin.acc_a).patch(f"{A}payments/{pid}/", {"paid_at": "2099-01-01T00:00:00Z"}, format="json")
    assert r.status_code == 400 and "paid_at" in r.json()["error"]["details"]
    assert post(api, fin.chief, pid).status_code == 200
    r = api(fin.acc_a).patch(f"{A}payments/{pid}/", {"paid_at": "2020-01-01T00:00:00Z"}, format="json")
    assert r.status_code == 409 and r.json()["error"]["code"] == "immutable_record"


def test_transfer_between_companies_is_rejected(api, fin):
    other = FinAccount.objects.create(company=fin.other_company, kind="bank", name="Чужой счёт")
    r = api(fin.chief).post(
        A + "transactions/transfer/",
        {
            "from_account_id": str(fin.cash_a.pk),
            "to_account_id": str(other.pk),
            "amount": "10.00",
            "occurred_on": "2026-01-01",
        },
        format="json",
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "cross_company_transfer"


def test_tiny_price_cannot_produce_zero_installments(api, fin):
    enrollment = make_enrollment(fin, make_student(fin, fin.a), "0.05")
    r = api(fin.chief).post(
        f"{A}enrollments/{enrollment.pk}/charge-schedule/",
        {"installments": 12, "first_due_on": "2099-01-01"},
        format="json",
    )
    assert r.status_code == 400
    assert not Invoice.objects.filter(student=enrollment.student).exists()


def test_issued_invoice_lines_and_allocations_are_immutable_in_db(api, fin):
    iid = invoice(api, fin.acc_a, fin, "300.00")
    pid = posted(api, fin)
    api(fin.acc_a).post(
        f"{A}payments/{pid}/allocate/",
        {"allocations": [{"invoice_id": iid, "amount": "100.00"}]},
        format="json",
        **idem(),
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        Invoice.objects.filter(pk=iid).update(total=1)  # сумма выставленного счёта растёт
    with pytest.raises(DatabaseError), transaction.atomic():
        Invoice.objects.filter(pk=iid).update(due_on="2000-01-01")
    with pytest.raises(DatabaseError), transaction.atomic():
        InvoiceLine.objects.filter(invoice_id=iid).update(unit_price=1)
    with pytest.raises(DatabaseError), transaction.atomic():
        InvoiceLine.objects.filter(invoice_id=iid).delete()
    row = PaymentAllocation.objects.get(invoice_id=iid)
    with pytest.raises(DatabaseError), transaction.atomic():
        PaymentAllocation.objects.filter(pk=row.pk).update(amount=1)
    with pytest.raises(DatabaseError), transaction.atomic():
        PaymentAllocation.objects.filter(pk=row.pk).delete()
    # допустимо: сторно ставит reversed_at ровно один раз
    assert (
        api(fin.chief).post(f"{A}payments/{pid}/reverse/", {"reason": "тест"}, format="json").status_code
        == 200
    )
    assert PaymentAllocation.objects.get(pk=row.pk).reversed_at is not None


def test_account_list_query_count_does_not_grow(api, fin):
    api(fin.chief).get(A + "fin-accounts/")  # прогрев кэша прав
    with CaptureQueriesContext(connection) as few:
        r = api(fin.chief).get(A + "fin-accounts/")
    n = r.json()["count"]
    for i in range(5):
        FinAccount.objects.create(company=fin.company, branch=fin.a, kind="cash", name=f"Касса {i}")
    with CaptureQueriesContext(connection) as many:
        r = api(fin.chief).get(A + "fin-accounts/")
    assert r.json()["count"] == n + 5 and len(many) == len(few)
