"""Ревью возвратов и скидок при слиянии: дробление порогов и сторно."""

from decimal import Decimal

import pytest

from apps.finance.models import Discount, Refund
from apps.finance.services import account_balance
from apps.finance.tests.conftest import A, idem
from apps.finance.tests.test_refunds_discounts import (  # noqa: F401
    create_refund,
    decide,
    edu,
    enrollment_with_dates,
    paid_enrollment,
)
from apps.workflow.models import WorkflowStep

pytestmark = pytest.mark.django_db


def _discount(api, who, en, percent):
    body = {"enrollment_id": str(en.pk), "kind": "percent", "value": percent, "reason": "Акция"}
    return api(who).post(A + "discounts/", body, format="json", **idem())


def _submit(api, fin, refund_id):
    assert api(fin.mgr_a).post(f"{A}refunds/{refund_id}/submit/").status_code == 200
    return WorkflowStep.objects.get(instance__object_id=refund_id, status="pending")


def _reverse(api, who, pid):
    return api(who).post(f"{A}payments/{pid}/reverse/", {"reason": "Ошибка"}, format="json", **idem())


def test_small_discounts_cannot_bypass_approval_by_splitting(api, edu):  # noqa: F811
    en = enrollment_with_dates(edu)
    assert _discount(api, edu.mgr_a, en, "9").json()["status"] == "approved"
    second = _discount(api, edu.mgr_a, en, "9")
    assert second.status_code == 201 and second.json()["status"] == "requested"
    third = _discount(api, edu.mgr_a, en, "12")  # в сумме 30%: нужен и директор
    step = WorkflowStep.objects.get(instance__object_id=third.json()["id"], status="pending")
    assert decide(api, edu.chief2, step.pk).status_code == 200
    assert Discount.objects.get(pk=third.json()["id"]).status == "requested"


def test_refund_parts_cannot_bypass_director(api, edu, settings):  # noqa: F811
    settings.FINANCE_REFUND_DIRECTOR_THRESHOLD = Decimal("8000")
    en, pid = paid_enrollment(api, edu)
    ids = [create_refund(api, edu.mgr_a, en, pid, amount="5000.00").json()["id"] for _ in range(2)]
    step = _submit(api, edu, ids[1])
    assert decide(api, edu.chief2, step.pk).status_code == 200
    assert Refund.objects.get(pk=ids[1]).status == "approval"  # ждёт директора


def test_payment_with_refund_cannot_be_reversed_and_payout_reversal_reopens(api, edu):  # noqa: F811
    en, pid = paid_enrollment(api, edu)
    rid = create_refund(api, edu.mgr_a, en, pid, amount="4000.00").json()["id"]
    blocked = _reverse(api, edu.chief, pid)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "payment_has_refund"
    assert decide(api, edu.chief2, _submit(api, edu, rid).pk).status_code == 200
    body = {"account_id": str(edu.cash_a.pk), "method": "cash"}
    url = f"{A}refunds/{rid}/pay/"
    before = account_balance(edu.cash_a)
    first = api(edu.acc_a).post(url, body, format="json", **idem())
    assert first.status_code == 200
    assert _reverse(api, edu.chief, first.json()["payout_payment_id"]).status_code == 200
    refund = Refund.objects.get(pk=rid)
    assert refund.status == "approved" and refund.payout_payment_id is None
    assert account_balance(edu.cash_a) == before
    assert api(edu.acc_a).post(url, body, format="json", **idem()).status_code == 200
    assert account_balance(edu.cash_a) == before - Decimal("4000.00")
