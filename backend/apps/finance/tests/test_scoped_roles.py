"""Права, выданные дополнительной ролью только на филиал (RoleAssignment), работают в этом филиале и только в нём."""

import pytest

from apps.accounts.models import Role, RoleAssignment
from apps.accounts.scopes import invalidate_user
from apps.finance.tests.conftest import A, future
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def scoped(fin):
    """Сотрудник без финансовых прав в основной роли; бухгалтер только в филиале А."""
    user = make_user("scoped@corp.kg", "observer", branch=fin.a, company=fin.company)
    RoleAssignment.objects.create(
        user=user, role=Role.objects.get(code="accountant"), scope_type="branch", scope_id=fin.a.pk
    )
    invalidate_user(user.pk)
    return user


def body(fin, branch):
    return {
        "company_id": str(fin.company.pk),
        "branch_id": str(branch.pk),
        "party_name": "Клиент",
        "due_on": str(future()),
        "lines": [{"title": "Обучение", "unit_price": "100"}],
    }


def test_branch_only_accountant_works_in_own_branch_and_not_in_other(api, fin, scoped):
    c = api(scoped)
    assert c.post(A + "invoices/", body(fin, fin.a), format="json").status_code == 201
    assert (
        c.post(A + "invoices/", body(fin, fin.b), format="json").status_code == 403
    )  # видимая область, чужой филиал
    other = api(fin.acc_b).post(A + "invoices/", body(fin, fin.b), format="json").json()["id"]
    assert c.get(f"{A}invoices/{other}/").status_code == 404
    names = {a["name"] for a in c.get(A + "fin-accounts/").json()["results"]}
    assert names == {"Касса Бишкек"}
    assert c.get(f"{A}fin-accounts/{fin.cash_b.pk}/").status_code == 404
    assert c.get(A + "fin-categories/").status_code == 200  # справочник общий
    assert (
        c.post(
            A + "fin-categories/", {"code": "x", "title": "X", "direction": "income"}, format="json"
        ).status_code
        == 403
    )


def test_branch_only_role_opens_approvals_list(api, fin):
    user = make_user("scoped.op@corp.kg", "operator", branch=fin.a, company=fin.company)
    assert api(user).get(A + "approvals/").status_code == 403  # без права просмотра согласований
    RoleAssignment.objects.create(
        user=user, role=Role.objects.get(code="employee"), scope_type="branch", scope_id=fin.a.pk
    )
    invalidate_user(user.pk)
    assert api(user).get(A + "approvals/").status_code == 200
