import threading
import uuid
from decimal import Decimal

import pytest
from django.db import IntegrityError, connection, transaction

from apps.audit.models import AuditLog
from apps.finance import services
from apps.finance.models import Invoice, Payment, PaymentAllocation, Transaction
from apps.finance.tests.conftest import A, future, idem

pytestmark = pytest.mark.django_db


def pay(api, who, account, amount="100.00", headers=None, **kw):
    body = {
        "account_id": str(account.pk),
        "direction": "incoming",
        "method": "cash",
        "amount": amount,
        "payer_name": "Иванов",
        **kw,
    }
    return api(who).post(A + "payments/", body, format="json", **(headers or idem()))


def invoice(api, who, fin, amount="100.00", **kw):
    body = {
        "company_id": str(fin.company.pk),
        "branch_id": str(fin.a.pk),
        "party_name": "Иванов",
        "due_on": str(future()),
        "lines": [{"title": "Обучение", "unit_price": amount}],
        **kw,
    }
    r = api(who).post(A + "invoices/", body, format="json")
    assert r.status_code == 201, r.json()
    iid = r.json()["id"]
    assert api(fin.chief).post(f"{A}invoices/{iid}/issue/").status_code == 200
    return iid


def post(api, who, pid, **body):
    return api(who).post(f"{A}payments/{pid}/post/", body, format="json")


def inv(api, who, iid):
    return api(who).get(f"{A}invoices/{iid}/").json()


# ------------------------------------------------------------------ приём
def test_create_requires_idempotency_key_and_replays(api, fin):
    body = {
        "account_id": str(fin.cash_a.pk),
        "direction": "incoming",
        "method": "cash",
        "amount": "100",
        "payer_name": "Иванов",
    }
    assert (
        api(fin.op_a).post(A + "payments/", body, format="json").json()["error"]["code"]
        == "idempotency_key_required"
    )
    key = idem()
    first = api(fin.op_a).post(A + "payments/", body, format="json", **key)
    second = api(fin.op_a).post(A + "payments/", body, format="json", **key)
    assert first.status_code == second.status_code == 201
    assert second["Idempotent-Replayed"] == "true" and first.json()["id"] == second.json()["id"]
    assert Payment.objects.count() == 1
    assert first.json()["number"].startswith("P-") and first.json()["amount"] == "100.00"
    assert first.json()["status"] == "pending"


def test_duplicate_external_ref_is_409(api, fin):
    assert pay(api, fin.op_a, fin.cash_a, external_ref="BANK-1").status_code == 201
    r = pay(api, fin.op_a, fin.cash_a, external_ref="BANK-1")  # другой ключ, тот же внешний номер
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate_payment"
    assert Payment.objects.count() == 1
    with pytest.raises(IntegrityError), transaction.atomic():  # и на уровне БД
        Payment.objects.create(
            number="X",
            company=fin.company,
            account=fin.cash_a,
            direction="incoming",
            method="cash",
            amount=Decimal("1"),
            paid_at="2026-01-01T00:00:00Z",
            external_ref="BANK-1",
        )


def test_create_validation_and_scope(api, fin):
    assert pay(api, fin.op_a, fin.cash_a, amount="0").status_code == 400
    assert pay(api, fin.op_a, fin.cash_a, amount="10.005").status_code == 400
    assert pay(api, fin.op_a, fin.cash_a, amount="-1").status_code == 400
    assert pay(api, fin.op_a, fin.cash_a, payer_name="").status_code == 400
    assert pay(api, fin.op_a, fin.cash_b).status_code == 400  # касса чужого филиала не раскрывается
    assert pay(api, fin.emp_it, fin.cash_a).status_code == 403
    assert pay(api, fin.op_a, fin.cash_a, paid_at="2999-01-01T00:00:00Z").status_code == 400


def test_roles_and_visibility(api, fin):
    pid = pay(api, fin.op_a, fin.cash_a).json()["id"]
    assert api(fin.op_a).get(f"{A}payments/{pid}/").status_code == 200
    assert api(fin.acc_a).get(f"{A}payments/{pid}/").status_code == 200
    assert api(fin.acc_b).get(f"{A}payments/{pid}/").status_code == 404
    assert api(fin.mgr_a).get(f"{A}payments/{pid}/").status_code == 403
    assert api(fin.op_a).get(A + "payments/").json()["count"] == 1
    assert api(fin.acc_b).get(A + "payments/").json()["count"] == 0
    assert post(api, fin.op_a, pid).status_code == 403  # оператор принимает, не проводит
    assert post(api, fin.acc_a, pid).status_code == 403
    assert api(fin.op_a).patch(f"{A}payments/{pid}/", {"amount": "5"}, format="json").status_code == 403
    assert (
        api(fin.acc_a).patch(f"{A}payments/{pid}/", {"amount": "5.50"}, format="json").json()["amount"]
        == "5.50"
    )


# ---------------------------------------------------------------- проведение
def test_post_creates_one_transaction_and_is_not_repeatable(api, fin):
    pid = pay(api, fin.op_a, fin.cash_a, "250.00").json()["id"]
    r = post(api, fin.chief, pid)
    assert r.status_code == 200 and r.json()["status"] == "posted" and r.json()["unallocated"] == "250.00"
    t = Transaction.objects.get(payment_id=pid)
    assert t.direction == "in" and t.amount == Decimal("250.00") and t.status == "posted"
    again = post(api, fin.chief, pid)
    assert again.status_code == 409 and again.json()["error"]["code"] == "invalid_state"
    assert Transaction.objects.filter(payment_id=pid).count() == 1
    with pytest.raises(IntegrityError), transaction.atomic():  # БД не даёт второй проводки по платежу
        Transaction.objects.create(
            company=fin.company,
            account=fin.cash_a,
            direction="in",
            amount=Decimal("250"),
            occurred_on=future(0),
            payment_id=pid,
        )
    assert api(fin.chief).get(f"{A}fin-accounts/{fin.cash_a.pk}/").json()["balance"] == "250.00"
    e = api(fin.acc_a).patch(f"{A}payments/{pid}/", {"amount": "1"}, format="json")
    assert e.status_code == 409 and e.json()["error"]["code"] == "immutable_record"
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        Payment.objects.filter(pk=pid).update(amount=Decimal("1"))
    assert AuditLog.objects.filter(action="finance.payment_posted").count() == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_posting_posts_once(api, fin):
    pid = pay(api, fin.op_a, fin.cash_a).json()["id"]
    barrier = threading.Barrier(4)
    results = []

    def run():
        try:
            barrier.wait(timeout=5)
            services.post_payment(fin.chief, pid)
            results.append("ok")
        except Exception as exc:  # noqa: BLE001
            results.append(getattr(exc, "code", type(exc).__name__))
        finally:
            connection.close()

    threads = [threading.Thread(target=run) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["invalid_state"] * 3 + ["ok"]
    assert Transaction.objects.filter(payment_id=pid).count() == 1


def test_cancel_pending_payment(api, fin):
    pid = pay(api, fin.op_a, fin.cash_a).json()["id"]
    assert api(fin.op_a).post(f"{A}payments/{pid}/cancel/").status_code == 403
    assert api(fin.acc_a).post(f"{A}payments/{pid}/cancel/").json()["status"] == "cancelled"
    assert post(api, fin.chief, pid).status_code == 409
    assert Transaction.objects.count() == 0


def test_reverse_payment_restores_everything(api, fin):
    iid = invoice(api, fin.acc_a, fin)
    pid = pay(api, fin.op_a, fin.cash_a, "100.00").json()["id"]
    post(api, fin.chief, pid, allocations=[{"invoice_id": iid, "amount": "100.00"}])
    assert inv(api, fin.chief, iid)["status"] == "paid"
    c = api(fin.chief)
    assert c.post(f"{A}payments/{pid}/reverse/", {}, format="json").status_code == 400
    assert (
        api(fin.acc_a).post(f"{A}payments/{pid}/reverse/", {"reason": "x"}, format="json").status_code == 403
    )
    r = c.post(f"{A}payments/{pid}/reverse/", {"reason": "ошибочный платёж"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "reversed"
    assert r.json()["unallocated"] == "100.00" or r.json()["allocated"] == "0.00"
    after = inv(api, fin.chief, iid)
    assert after["paid_total"] == "0.00" and after["status"] == "issued"
    assert c.get(f"{A}fin-accounts/{fin.cash_a.pk}/").json()["balance"] == "0.00"
    twice = c.post(f"{A}payments/{pid}/reverse/", {"reason": "ещё"}, format="json")
    assert twice.status_code == 409 and twice.json()["error"]["code"] == "already_reversed"
    assert Transaction.objects.filter(payment_id=pid).count() == 2
    # счёт снова можно оплатить другим платежом
    pid2 = pay(api, fin.op_a, fin.cash_a, "100.00").json()["id"]
    assert (
        post(api, fin.chief, pid2, allocations=[{"invoice_id": iid, "amount": "100.00"}]).status_code == 200
    )
    assert inv(api, fin.chief, iid)["status"] == "paid"


# ------------------------------------------------------------- распределение
def test_allocation_limits(api, fin):
    i1, i2 = invoice(api, fin.acc_a, fin, "80.00"), invoice(api, fin.acc_a, fin, "50.00")
    pid = pay(api, fin.op_a, fin.cash_a, "100.00").json()["id"]
    post(api, fin.chief, pid)
    alloc = lambda *items: api(fin.acc_a).post(  # noqa: E731
        f"{A}payments/{pid}/allocate/",
        {"allocations": [{"invoice_id": i, "amount": a} for i, a in items]},
        format="json",
        **idem(),
    )
    over_invoice = alloc((i2, "50.01"))
    assert over_invoice.status_code == 409 and over_invoice.json()["error"]["code"] == "over_allocation"
    over_payment = alloc((i1, "80.00"), (i2, "30.00"))
    assert over_payment.status_code == 409 and over_payment.json()["error"]["code"] == "over_allocation"
    assert PaymentAllocation.objects.count() == 0  # откатилось целиком
    ok = alloc((i1, "60.00"))
    assert ok.status_code == 200 and ok.json()["allocated"] == "60.00" and ok.json()["unallocated"] == "40.00"
    assert (
        inv(api, fin.chief, i1)["status"] == "partially_paid"
        and inv(api, fin.chief, i1)["balance_due"] == "20.00"
    )
    more = alloc((i1, "20.00"), (i2, "20.00"))
    assert more.status_code == 200 and more.json()["unallocated"] == "0.00"
    assert inv(api, fin.chief, i1)["status"] == "paid"
    assert alloc((i2, "0.01")).status_code == 409  # платёж исчерпан
    assert alloc((i1, "0.01")).status_code == 409  # счёт закрыт
    assert alloc((i1, "5"), (i1, "6")).status_code == 400  # дубль счёта в запросе
    assert (
        api(fin.op_a)
        .post(f"{A}payments/{pid}/allocate/", {"allocations": []}, format="json", **idem())
        .status_code
        == 403
    )


def test_allocation_rules(api, fin):
    other = (
        api(fin.chief)
        .post(
            A + "invoices/",
            {
                "company_id": str(fin.other_company.pk),
                "party_name": "X",
                "due_on": str(future()),
                "lines": [{"title": "t", "unit_price": "10"}],
            },
            format="json",
        )
        .json()["id"]
    )
    api(fin.chief).post(f"{A}invoices/{other}/issue/")
    draft = (
        api(fin.acc_a)
        .post(
            A + "invoices/",
            {
                "company_id": str(fin.company.pk),
                "branch_id": str(fin.a.pk),
                "party_name": "Y",
                "due_on": str(future()),
                "lines": [{"title": "t", "unit_price": "10"}],
            },
            format="json",
        )
        .json()["id"]
    )
    foreign_branch = (
        api(fin.chief)
        .post(
            A + "invoices/",
            {
                "company_id": str(fin.company.pk),
                "branch_id": str(fin.b.pk),
                "party_name": "Z",
                "due_on": str(future()),
                "lines": [{"title": "t", "unit_price": "10"}],
            },
            format="json",
        )
        .json()["id"]
    )
    api(fin.chief).post(f"{A}invoices/{foreign_branch}/issue/")
    pid = pay(api, fin.op_a, fin.cash_a, "100.00").json()["id"]
    unposted = api(fin.acc_a).post(
        f"{A}payments/{pid}/allocate/",
        {"allocations": [{"invoice_id": draft, "amount": "1"}]},
        format="json",
        **idem(),
    )
    assert unposted.status_code == 409  # сначала проведение
    post(api, fin.chief, pid)
    for target, expected in ((other, 400), (draft, 409), (foreign_branch, 400), (str(uuid.uuid4()), 400)):
        r = api(fin.acc_a).post(
            f"{A}payments/{pid}/allocate/",
            {"allocations": [{"invoice_id": target, "amount": "1"}]},
            format="json",
            **idem(),
        )
        assert r.status_code == expected, (target, r.json())


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_allocation_never_exceeds_payment(api, fin):
    """Два одновременных распределения по 60 из платежа 100: проходит ровно одно (блокировка платежа)."""
    i1, i2 = invoice(api, fin.acc_a, fin, "60.00"), invoice(api, fin.acc_a, fin, "60.00")
    pid = pay(api, fin.op_a, fin.cash_a, "100.00").json()["id"]
    post(api, fin.chief, pid)
    barrier = threading.Barrier(2)
    results = []

    def run(invoice_id):
        try:
            barrier.wait(timeout=5)
            services.allocate_payment(fin.acc_a, pid, [{"invoice_id": invoice_id, "amount": "60.00"}])
            results.append("ok")
        except Exception as exc:  # noqa: BLE001
            results.append(getattr(exc, "code", type(exc).__name__))
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i,)) for i in (i1, i2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["ok", "over_allocation"]
    total = sum(a.amount for a in PaymentAllocation.objects.all())
    assert total == Decimal("60.00") and Invoice.objects.filter(status="paid").count() == 1
