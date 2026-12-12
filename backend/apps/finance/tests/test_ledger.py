from decimal import Decimal

import pytest
from django.db import IntegrityError, connection, transaction

from apps.audit.models import AuditLog
from apps.common.exceptions import ApiError
from apps.finance.models import FinAccount, Transaction
from apps.finance.money import money
from apps.finance.tests.conftest import A, future

pytestmark = pytest.mark.django_db


def tx(api, who, account, direction="in", amount="100.00", **kw):
    body = {
        "account_id": str(account.pk),
        "direction": direction,
        "amount": amount,
        "occurred_on": "2026-12-01",
        **kw,
    }
    return api(who).post(A + "transactions/", body, format="json")


def post(api, who, tid):
    return api(who).post(f"{A}transactions/{tid}/post/")


def balance(api, who, account):
    return api(who).get(f"{A}fin-accounts/{account.pk}/").json()["balance"]


# ------------------------------------------------------------------- деньги
def test_money_is_exact_decimal():
    assert money("0.10") + money("0.20") == Decimal("0.30")
    for bad in ("0", "-5", "abc", "1.001", "NaN", "Infinity", "1e30", ""):
        with pytest.raises(ApiError):
            money(bad)
    assert money("12.5") == Decimal("12.50")


# --------------------------------------------------------------- счета/кассы
def test_account_crud_and_roles(api, fin):
    body = {
        "company_id": str(fin.company.pk),
        "branch_id": str(fin.a.pk),
        "kind": "cash",
        "name": "Новая касса",
    }
    assert api(fin.acc_a).post(A + "fin-accounts/", body, format="json").status_code == 403
    assert api(fin.director).post(A + "fin-accounts/", body, format="json").status_code == 403
    assert api(fin.emp_it).post(A + "fin-accounts/", body, format="json").status_code == 403
    r = api(fin.chief).post(A + "fin-accounts/", {**body, "opening_balance": "250.50"}, format="json")
    assert r.status_code == 201 and r.json()["balance"] == "250.50" and r.json()["currency"] == "KGS"
    assert api(fin.chief).post(A + "fin-accounts/", body, format="json").status_code == 400  # дубль имени
    bad = {**body, "name": "X", "branch_id": str(fin.b.pk), "company_id": str(fin.other_company.pk)}
    assert api(fin.chief).post(A + "fin-accounts/", bad, format="json").status_code == 400  # чужой филиал
    assert AuditLog.objects.filter(action="finance.account_created").count() == 1
    # accountant не видит чужой филиал; chief и director видят всё
    assert {x["name"] for x in api(fin.acc_a).get(A + "fin-accounts/").json()["results"]} == {
        "Касса Бишкек",
        "Новая касса",
    }
    assert api(fin.chief).get(A + "fin-accounts/").json()["count"] == 4
    assert api(fin.director).get(A + "fin-accounts/").json()["count"] == 4
    assert api(fin.acc_a).get(f"{A}fin-accounts/{fin.cash_b.pk}/").status_code == 404
    assert api(fin.acc_a).get(f"{A}fin-accounts/{fin.bank.pk}/").status_code == 404  # уровень компании
    assert api(fin.op_a).get(A + "fin-accounts/").status_code == 403
    assert api().get(A + "fin-accounts/").status_code == 401
    assert (
        api(fin.acc_a).patch(f"{A}fin-accounts/{fin.cash_a.pk}/", {"name": "Z"}, format="json").status_code
        == 403
    )
    assert (
        api(fin.chief).patch(f"{A}fin-accounts/{fin.cash_a.pk}/", {"name": "Z"}, format="json").status_code
        == 200
    )


def test_balance_is_computed_and_account_with_operations_not_archived(api, fin):
    t = tx(api, fin.acc_a, fin.cash_a, "in", "500.00").json()
    assert balance(api, fin.chief, fin.cash_a) == "0.00"  # черновик не влияет
    assert post(api, fin.chief, t["id"]).status_code == 200
    t2 = tx(api, fin.acc_a, fin.cash_a, "out", "120.25").json()
    post(api, fin.chief, t2["id"])
    assert balance(api, fin.chief, fin.cash_a) == "379.75"
    assert api(fin.chief).delete(f"{A}fin-accounts/{fin.cash_a.pk}/").status_code == 409
    e = api(fin.chief).patch(f"{A}fin-accounts/{fin.cash_a.pk}/", {"opening_balance": "5"}, format="json")
    assert e.status_code == 409 and e.json()["error"]["code"] == "account_has_operations"
    assert api(fin.chief).delete(f"{A}fin-accounts/{fin.cash_b.pk}/").status_code == 204
    assert api(fin.chief).get(f"{A}fin-accounts/{fin.cash_b.pk}/").status_code == 404


# ---------------------------------------------------------------- операции
def test_transaction_lifecycle_and_roles(api, fin):
    r = tx(api, fin.acc_a, fin.cash_a, category_id=str(fin.income.pk))
    assert r.status_code == 201 and r.json()["status"] == "draft"
    tid = r.json()["id"]
    assert (
        api(fin.acc_a).patch(f"{A}transactions/{tid}/", {"amount": "150.00"}, format="json").json()["amount"]
        == "150.00"
    )
    assert post(api, fin.acc_a, tid).status_code == 403  # бухгалтер не проводит
    assert post(api, fin.acc_b, tid).status_code == 403  # нет права approve вовсе
    assert api(fin.acc_b).get(f"{A}transactions/{tid}/").status_code == 404  # чужой филиал
    assert api(fin.director).get(f"{A}transactions/{tid}/").status_code == 200
    assert (
        api(fin.director).patch(f"{A}transactions/{tid}/", {"amount": "1"}, format="json").status_code == 403
    )
    assert post(api, fin.chief, tid).status_code == 200
    again = post(api, fin.chief, tid)
    assert again.status_code == 409 and again.json()["error"]["code"] == "invalid_state"
    e = api(fin.acc_a).patch(f"{A}transactions/{tid}/", {"amount": "1.00"}, format="json")
    assert e.status_code == 409 and e.json()["error"]["code"] == "immutable_record"
    assert AuditLog.objects.filter(action="finance.transaction_posted").count() == 1


def test_transaction_validation(api, fin):
    assert tx(api, fin.acc_a, fin.cash_b).status_code == 400  # чужой счёт: без раскрытия
    assert tx(api, fin.acc_a, fin.cash_a, amount="0").status_code == 400
    assert tx(api, fin.acc_a, fin.cash_a, amount="1.234").status_code == 400
    assert tx(api, fin.acc_a, fin.cash_a, "in", category_id=str(fin.expense.pk)).status_code == 400
    assert tx(api, fin.op_a, fin.cash_a).status_code == 403


def test_posted_transaction_immutable_in_db_and_orm(api, fin):
    t = tx(api, fin.acc_a, fin.cash_a).json()
    post(api, fin.chief, t["id"])
    obj = Transaction.objects.get(pk=t["id"])
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        Transaction.objects.filter(pk=obj.pk).update(amount=Decimal("1.00"))
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        obj.description = "подмена"
        obj.save()
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        obj.delete()
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("DELETE FROM finance_transaction WHERE id = %s", [obj.pk])
    with pytest.raises(Exception, match="immutable_record"), transaction.atomic():
        Transaction.objects.filter(pk=obj.pk).update(status="draft")  # назад в черновик нельзя
    obj.refresh_from_db()
    assert obj.amount == Decimal("100.00") and obj.status == "posted"


def test_reverse_transaction(api, fin):
    t = tx(api, fin.acc_a, fin.cash_a, "in", "300.00").json()
    assert (
        api(fin.chief).post(f"{A}transactions/{t['id']}/reverse/", {"reason": "x"}, format="json").status_code
        == 409
    )
    post(api, fin.chief, t["id"])
    assert balance(api, fin.chief, fin.cash_a) == "300.00"
    c = api(fin.chief)
    assert c.post(f"{A}transactions/{t['id']}/reverse/", {}, format="json").status_code == 400  # причина
    assert (
        api(fin.acc_a).post(f"{A}transactions/{t['id']}/reverse/", {"reason": "x"}, format="json").status_code
        == 403
    )
    r = c.post(f"{A}transactions/{t['id']}/reverse/", {"reason": "ошибка ввода"}, format="json")
    assert r.status_code == 201 and r.json()["direction"] == "out" and r.json()["reversal_of_id"] == t["id"]
    assert r.json()["status"] == "posted"
    assert balance(api, fin.chief, fin.cash_a) == "0.00"
    assert c.get(f"{A}transactions/{t['id']}/").json()["status"] == "reversed"
    twice = c.post(f"{A}transactions/{t['id']}/reverse/", {"reason": "ещё"}, format="json")
    assert twice.status_code == 409 and twice.json()["error"]["code"] == "already_reversed"
    again = c.post(f"{A}transactions/{r.json()['id']}/reverse/", {"reason": "сторно сторно"}, format="json")
    assert again.status_code == 409  # сторно не сторнируется
    with pytest.raises(IntegrityError), transaction.atomic():  # двойное сторно невозможно и на уровне БД
        Transaction.objects.create(
            company=fin.company,
            account=fin.cash_a,
            direction="out",
            amount=Decimal("1"),
            occurred_on=future(0),
            reversal_of_id=t["id"],
        )


def test_transfer_between_accounts_and_reversal(api, fin):
    body = {
        "from_account_id": str(fin.bank.pk),
        "to_account_id": str(fin.cash_a.pk),
        "amount": "400.00",
        "occurred_on": "2026-12-02",
    }
    assert api(fin.acc_a).post(A + "transactions/transfer/", body, format="json").status_code == 403
    same = {**body, "to_account_id": body["from_account_id"]}
    assert api(fin.chief).post(A + "transactions/transfer/", same, format="json").status_code == 400
    r = api(fin.chief).post(A + "transactions/transfer/", body, format="json")
    assert r.status_code == 201 and len(r.json()) == 2
    assert balance(api, fin.chief, fin.bank) == "600.00" and balance(api, fin.chief, fin.cash_a) == "400.00"
    out_leg = next(x for x in r.json() if x["direction"] == "out")
    rev = api(fin.chief).post(
        f"{A}transactions/{out_leg['id']}/reverse/", {"reason": "возврат"}, format="json"
    )
    assert rev.status_code == 201
    assert balance(api, fin.chief, fin.bank) == "1000.00" and balance(api, fin.chief, fin.cash_a) == "0.00"
    again = api(fin.chief).post(f"{A}transactions/{out_leg['id']}/reverse/", {"reason": "x"}, format="json")
    assert again.status_code == 409


def test_categories(api, fin):
    body = {"code": "salary", "title": "Зарплата", "direction": "expense"}
    assert api(fin.acc_a).post(A + "fin-categories/", body, format="json").status_code == 201
    assert api(fin.acc_a).post(A + "fin-categories/", body, format="json").status_code == 400  # код занят
    assert api(fin.op_a).get(A + "fin-categories/").status_code == 403
    assert api(fin.director).get(A + "fin-categories/").json()["count"] == 3
    cid = fin.income.pk
    t = tx(api, fin.acc_a, fin.cash_a, category_id=str(cid)).json()
    assert api(fin.acc_a).delete(f"{A}fin-categories/{cid}/").status_code == 403
    assert api(fin.chief).delete(f"{A}fin-categories/{cid}/").status_code == 409  # используется
    assert t["id"]
    assert api(fin.chief).delete(f"{A}fin-categories/{fin.expense.pk}/").status_code == 204


def test_list_query_count_constant(api, fin):
    from django.test.utils import CaptureQueriesContext

    for _ in range(2):
        tx(api, fin.acc_a, fin.cash_a)
    with CaptureQueriesContext(connection) as few:
        api(fin.chief).get(A + "transactions/")
    for _ in range(6):
        tx(api, fin.acc_a, fin.cash_a)
    with CaptureQueriesContext(connection) as many:
        r = api(fin.chief).get(A + "transactions/")
    assert r.json()["count"] == 8 and len(many) == len(few)
    assert FinAccount.objects.count() == 3
