import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment
from apps.finance.models import Discount, Invoice, Payment, Refund, Transaction
from apps.finance.services import account_balance
from apps.finance.tests.conftest import A, idem, make_enrollment, make_student
from apps.finance.tests.test_payments import inv, pay, post
from apps.workflow.models import WorkflowStep
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(fin):
    fin.chief2 = make_user("chief2@corp.kg", "chief_accountant")
    RoleAssignment.objects.create(
        user=fin.chief2, role=Role.objects.get(code="chief_accountant"), scope_type="organization"
    )
    return fin


def enrollment_with_dates(fin, price="10000.00", start_in=10, length=30):
    en = make_enrollment(fin, make_student(fin, fin.a), price)
    today = timezone.localdate()
    en.group.start_date = today + dt.timedelta(days=start_in)
    en.group.end_date = today + dt.timedelta(days=start_in + length)
    en.group.save(update_fields=["start_date", "end_date"])
    return en


def schedule(api, who, en, n=1):
    r = api(who).post(
        f"{A}enrollments/{en.pk}/charge-schedule/",
        {"installments": n, "first_due_on": str(timezone.localdate() + dt.timedelta(days=5))},
        format="json",
    )
    assert r.status_code == 201, r.json()
    return r.json()


def paid_enrollment(api, fin, price="10000.00", **kw):
    en = enrollment_with_dates(fin, price, **kw)
    invs = schedule(api, fin.chief, en)
    pid = pay(api, fin.op_a, fin.cash_a, price).json()["id"]
    assert (
        post(api, fin.chief, pid, allocations=[{"invoice_id": invs[0]["id"], "amount": price}]).status_code
        == 200
    )
    return en, pid


def create_refund(api, who, en, pid, **kw):
    body = {"enrollment_id": str(en.pk), "payment_id": pid, "reason": "Переезд", **kw}
    return api(who).post(A + "refunds/", body, format="json", **idem())


def pending_step(api, who, kind="refund"):
    r = api(who).get(A + "approvals/?tab=pending").json()
    items = r["results"]
    assert items, r
    return items[0]["step_id"] if "step_id" in items[0] else items[0]["id"]


def decide(api, who, step_id, decision="approve", comment=""):
    return api(who).post(
        f"{A}approvals/{step_id}/decide/", {"decision": decision, "comment": comment}, format="json", **idem()
    )


# ------------------------------------------------------------------ возвраты
def test_refund_full_flow_calculation_approval_payout(api, edu):
    fin = edu
    en, pid = paid_enrollment(api, fin)  # группа ещё не началась: вся оплата неотработана
    r = create_refund(api, fin.mgr_a, en, pid)
    assert r.status_code == 201, r.json()
    ref = r.json()
    assert (
        ref["status"] == "requested"
        and ref["calculated_amount"] == "10000.00"
        and ref["amount"] == "10000.00"
    )
    assert api(fin.mgr_a).post(f"{A}refunds/{ref['id']}/submit/").json()["status"] == "approval"
    step = WorkflowStep.objects.get(instance__object_id=ref["id"], status="pending")
    # платёж принял chief: он не вправе согласовывать
    blocked = decide(api, fin.chief, step.pk)
    assert blocked.status_code == 403
    assert Refund.objects.get(pk=ref["id"]).status == "approval"
    assert decide(api, fin.chief2, step.pk).status_code == 200
    assert Refund.objects.get(pk=ref["id"]).status == "approved"
    # выплата: только бухгалтерия, повтор не проводит второй раз
    assert (
        api(fin.mgr_a)
        .post(
            f"{A}refunds/{ref['id']}/pay/",
            {"account_id": str(fin.cash_a.pk), "method": "cash"},
            format="json",
            **idem(),
        )
        .status_code
        == 403
    )
    before = account_balance(fin.cash_a)
    key = idem()
    body = {"account_id": str(fin.cash_a.pk), "method": "cash"}
    paid = api(fin.acc_a).post(f"{A}refunds/{ref['id']}/pay/", body, format="json", **key)
    assert paid.status_code == 200 and paid.json()["status"] == "paid" and paid.json()["payout_payment_id"]
    replay = api(fin.acc_a).post(f"{A}refunds/{ref['id']}/pay/", body, format="json", **key)
    assert replay["Idempotent-Replayed"] == "true"
    again = api(fin.acc_a).post(f"{A}refunds/{ref['id']}/pay/", body, format="json", **idem())
    assert again.status_code == 409 and again.json()["error"]["code"] == "invalid_state"
    assert account_balance(fin.cash_a) == before - Decimal("10000.00")
    out = Payment.objects.get(pk=paid.json()["payout_payment_id"])
    assert out.direction == "outgoing" and out.status == "posted"
    assert Transaction.objects.filter(payment=out, direction="out").count() == 1
    bal = api(fin.acc_a).get(f"{A}students/{en.student_id}/balance/").json()
    assert bal["refunded"] == "10000.00"


def test_refund_proportional_to_unused_period_and_cap(api, edu):
    fin = edu
    en, pid = paid_enrollment(
        api, fin, start_in=-10, length=39
    )  # начало 10 дней назад, всего 40 дней: отработано 11/40
    too_much = create_refund(api, fin.mgr_a, en, pid, amount="9999.00")
    assert too_much.status_code == 409 and too_much.json()["error"]["code"] == "refund_exceeds_calculation"
    r = create_refund(api, fin.mgr_a, en, pid)
    assert r.status_code == 201
    expected = Decimal("10000.00") - Decimal("10000") * Decimal(11) / Decimal(40)
    assert Decimal(r.json()["calculated_amount"]) == expected.quantize(Decimal("0.01"))


def test_refunds_never_exceed_payment_even_in_parts(api, edu):
    fin = edu
    en, pid = paid_enrollment(api, fin)
    assert create_refund(api, fin.mgr_a, en, pid, amount="6000.00").status_code == 201
    second = create_refund(api, fin.mgr_a, en, pid, amount="5000.00")
    assert second.status_code == 409 and second.json()["error"]["code"] == "refund_exceeds_payment"
    assert create_refund(api, fin.mgr_a, en, pid, amount="4000.00").status_code == 201
    assert Refund.objects.count() == 2


def test_refund_rejected_and_roles_and_scope(api, edu):
    fin = edu
    en, pid = paid_enrollment(api, fin)
    ref = create_refund(api, fin.op_a, en, pid).json()
    assert create_refund(api, fin.mgr_b, en, pid).status_code == 400  # чужое зачисление не раскрывается
    assert (
        api(fin.acc_a)
        .post(
            A + "refunds/",
            {"enrollment_id": str(en.pk), "payment_id": pid, "reason": "x"},
            format="json",
            **idem(),
        )
        .status_code
        == 403
    )
    assert api(fin.mgr_b).get(f"{A}refunds/{ref['id']}/").status_code == 404
    assert api(fin.mgr_a).get(f"{A}refunds/{ref['id']}/").status_code == 200
    assert api(fin.mgr_a).get(A + "refunds/").json()["count"] == 1
    assert api(fin.mgr_b).get(A + "refunds/").json()["count"] == 0
    assert (
        api(fin.op_a)
        .post(
            f"{A}refunds/{ref['id']}/pay/",
            {"account_id": str(fin.cash_a.pk), "method": "cash"},
            format="json",
            **idem(),
        )
        .status_code
        == 403
    )
    api(fin.op_a).post(f"{A}refunds/{ref['id']}/submit/")
    step = WorkflowStep.objects.get(instance__object_id=ref["id"], status="pending")
    assert decide(api, fin.chief2, step.pk, "reject", "Не по правилам").status_code == 200
    assert Refund.objects.get(pk=ref["id"]).status == "rejected"
    not_approved = api(fin.acc_a).post(
        f"{A}refunds/{ref['id']}/pay/",
        {"account_id": str(fin.cash_a.pk), "method": "cash"},
        format="json",
        **idem(),
    )
    assert not_approved.status_code == 409
    # отклонённый возврат не занимает лимит платежа
    assert create_refund(api, fin.op_a, en, pid).status_code == 201


def test_large_refund_needs_director_step(api, edu, settings):
    settings.FINANCE_REFUND_DIRECTOR_THRESHOLD = Decimal("5000")
    fin = edu
    en, pid = paid_enrollment(api, fin)
    ref = create_refund(api, fin.mgr_a, en, pid).json()
    api(fin.mgr_a).post(f"{A}refunds/{ref['id']}/submit/")
    s1 = WorkflowStep.objects.get(instance__object_id=ref["id"], status="pending")
    assert decide(api, fin.chief2, s1.pk).status_code == 200
    assert Refund.objects.get(pk=ref["id"]).status == "approval"  # ждёт директора
    s2 = WorkflowStep.objects.get(instance__object_id=ref["id"], status="pending")
    assert s2.key == "director" and decide(api, fin.director, s2.pk).status_code == 200
    assert Refund.objects.get(pk=ref["id"]).status == "approved"


# ------------------------------------------------------------------- скидки
def create_discount(api, who, en, **kw):
    body = {"enrollment_id": str(en.pk), "kind": "percent", "value": "5", "reason": "Многодетная семья", **kw}
    return api(who).post(A + "discounts/", body, format="json", **idem())


def test_small_discount_auto_approved_and_reduces_new_schedule(api, edu):
    fin = edu
    en = enrollment_with_dates(fin, "10000.00")
    d = create_discount(api, fin.mgr_a, en)
    assert d.status_code == 201 and d.json()["status"] == "approved" and d.json()["auto_approved"] is True
    assert d.json()["amount"] == "500.00" and d.json()["applied_amount"] == "0.00"
    invs = schedule(api, fin.chief, en, 2)
    assert sum(Decimal(i["total"]) for i in invs) == Decimal("9500.00")
    assert Discount.objects.get(pk=d.json()["id"]).applied_amount == Decimal("500.00")
    cancel = api(fin.mgr_a).post(f"{A}discounts/{d.json()['id']}/cancel/")
    assert cancel.status_code == 409 and cancel.json()["error"]["code"] == "discount_applied"


def test_discount_over_threshold_needs_approval_and_spares_paid_invoices(api, edu):
    fin = edu
    en = enrollment_with_dates(fin, "9999.99")
    invs = schedule(api, fin.chief, en, 3)  # 3333.33 x 3
    pid = pay(api, fin.op_a, fin.cash_a, "3333.33").json()["id"]
    post(api, fin.chief, pid, allocations=[{"invoice_id": invs[0]["id"], "amount": "3333.33"}])
    d = create_discount(api, fin.mgr_a, en, value="20", reason="Акция")
    assert d.status_code == 201 and d.json()["status"] == "requested" and d.json()["amount"] == "2000.00"
    step = WorkflowStep.objects.get(instance__object_id=d.json()["id"], status="pending")
    assert decide(api, fin.mgr_a, step.pk).status_code in (403, 404)  # самосогласование запрещено
    assert api(fin.mgr_a).get(f"{A}discounts/{d.json()['id']}/").json()["status"] == "requested"
    assert decide(api, fin.chief, step.pk).status_code == 200
    done = api(fin.mgr_a).get(f"{A}discounts/{d.json()['id']}/").json()
    assert done["status"] == "approved" and done["applied_amount"] == "2000.00"
    i1, i2, i3 = (inv(api, fin.chief, i["id"]) for i in invs)
    assert (i1["total"], i1["status"]) == ("3333.33", "paid")  # оплаченный не тронут
    assert i2["total"] == "1333.33" and i3["total"] == "3333.33"  # скидка срезала ближайший неоплаченный
    assert Invoice.objects.filter(student=en.student).count() == 3


def test_discount_validation_and_cancel(api, edu):
    fin = edu
    en = enrollment_with_dates(fin, "1000.00")
    over = create_discount(api, fin.mgr_a, en, kind="amount", value="1000.01")
    assert over.status_code == 409 and over.json()["error"]["code"] == "discount_exceeds_amount"
    assert create_discount(api, fin.mgr_a, en, value="101").status_code in (400, 409)
    assert create_discount(api, fin.mgr_a, en, reason="  ").status_code == 400
    assert create_discount(api, fin.mgr_b, en).status_code == 400
    assert create_discount(api, fin.acc_a, en).status_code == 403
    big = create_discount(api, fin.mgr_a, en, value="40").json()  # >= 30%: ещё и директор
    assert big["status"] == "requested"
    step = WorkflowStep.objects.get(instance__object_id=big["id"], status="pending")
    assert decide(api, fin.chief, step.pk).status_code == 200
    s2 = WorkflowStep.objects.get(instance__object_id=big["id"], status="pending")
    assert s2.key == "director"
    cancelled = api(fin.mgr_a).post(f"{A}discounts/{big['id']}/cancel/")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert api(fin.mgr_b).get(f"{A}discounts/{big['id']}/").status_code == 404
    assert api(fin.op_a).get(A + "discounts/").status_code == 200


def test_lists_have_constant_query_count(api, edu):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    fin = edu
    en = enrollment_with_dates(fin)
    create_discount(api, fin.mgr_a, en, value="1")
    api(fin.mgr_a).get(A + "discounts/")
    with CaptureQueriesContext(connection) as few:
        api(fin.mgr_a).get(A + "discounts/")
        api(fin.mgr_a).get(A + "refunds/")
    for v in ("2", "3", "4"):
        create_discount(api, fin.mgr_a, en, value=v)
    with CaptureQueriesContext(connection) as many:
        r = api(fin.mgr_a).get(A + "discounts/")
        api(fin.mgr_a).get(A + "refunds/")
    assert r.json()["count"] == 4 and len(many) == len(few)


# ------------------------------------------------- параллельность (деньги)
def _parallel(n, fn):
    import threading

    from django.db import connection

    barrier = threading.Barrier(n)
    results = []

    def run():
        try:
            barrier.wait(timeout=5)
            fn()
            results.append("ok")
        except Exception as exc:  # noqa: BLE001
            results.append(getattr(exc, "code", type(exc).__name__))
        finally:
            connection.close()

    threads = [threading.Thread(target=run) for _ in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return sorted(results)


def _approved_refund(api, fin, en, pid, amount):
    from apps.finance import edu_services

    ref = create_refund(api, fin.mgr_a, en, pid, amount=amount).json()
    Refund.objects.filter(pk=ref["id"]).update(status="approved")  # решение движка проверено в других тестах
    return edu_services, ref["id"]


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_payout_of_one_refund_pays_once(api, edu):
    fin = edu
    en, pid = paid_enrollment(api, fin)
    edu_services, rid = _approved_refund(api, fin, en, pid, "6000.00")
    body = {"account_id": fin.cash_a.pk, "method": "cash"}
    res = _parallel(4, lambda: edu_services.pay_refund(fin.acc_a, rid, body))
    assert res == ["invalid_state"] * 3 + ["ok"]
    assert Payment.objects.filter(direction="outgoing").count() == 1
    assert Transaction.objects.filter(direction="out", amount=Decimal("6000.00")).count() == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_payouts_never_exceed_payment(api, edu):
    fin = edu
    en, pid = paid_enrollment(api, fin)
    edu_services, r1 = _approved_refund(api, fin, en, pid, "6000.00")
    _, r2 = _approved_refund(api, fin, en, pid, "4000.00")
    body = {"account_id": fin.cash_a.pk, "method": "cash"}
    import threading

    out = []

    def pay_one(rid):
        from django.db import connection

        try:
            edu_services.pay_refund(fin.acc_a, rid, body)
            out.append("ok")
        except Exception as exc:  # noqa: BLE001
            out.append(getattr(exc, "code", type(exc).__name__))
        finally:
            connection.close()

    threads = [threading.Thread(target=pay_one, args=(r,)) for r in (r1, r2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert out == ["ok", "ok"]  # 6000 + 4000 = ровно оплаченное
    paid_out = sum(
        Payment.objects.filter(direction="outgoing", status="posted").values_list("amount", flat=True)
    )
    assert paid_out == Decimal("10000.00")
    # лишняя заявка на тот же платёж уже не создаётся
    assert create_refund(api, fin.mgr_a, en, pid, amount="1.00").status_code == 409


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_refund_requests_never_exceed_payment(api, edu):
    from apps.finance import edu_services

    fin = edu
    en, pid = paid_enrollment(api, fin)
    data = {"enrollment_id": en.pk, "payment_id": pid, "reason": "Переезд", "amount": "6000.00"}
    res = _parallel(3, lambda: edu_services.create_refund(fin.mgr_a, dict(data)))
    assert res == ["ok"] + ["refund_exceeds_payment"] * 2
    assert Refund.objects.count() == 1
