"""Дополнительная роль sales_manager на филиал: работает в своём филиале, в чужом - 404 или 403."""

import pytest

from apps.crm.models import Customer, Deal, Lead
from apps.legal.models import Counterparty
from tests.helpers import make_user

from .conftest import grant, make_pipeline

pytestmark = pytest.mark.django_db


@pytest.fixture
def scoped(api, sales):
    sales.emp = make_user("emp.scoped@corp.kg", "employee")
    grant(sales.emp, "sales_manager", sales.a)
    make_pipeline(api, sales.director, sales.a)
    make_pipeline(api, sales.director, sales.b, title="Ош")
    return sales


def _lead(api, who, branch, phone):
    body = {"branch_id": str(branch.pk), "raw_name": "Иванов Пётр", "raw_phone": phone, "source": "x"}
    return api(who).post("/api/v1/leads/", body, format="json")


def test_plain_employee_has_no_access(api, sales):
    emp = make_user("plain@corp.kg", "employee")
    assert api(emp).get("/api/v1/leads/").status_code == 403
    assert api(emp).get("/api/v1/counterparties/").status_code == 403


def test_leads_in_own_branch_only(api, scoped):
    c = api(scoped.emp)
    assert _lead(api, scoped.emp, scoped.a, "0555111001").status_code == 201
    assert _lead(api, scoped.emp, scoped.b, "0555111002").status_code == 403
    foreign = _lead(api, scoped.sm_b, scoped.b, "0555111003").data["id"]
    assert c.get(f"/api/v1/leads/{foreign}/").status_code == 404
    assert c.patch(f"/api/v1/leads/{foreign}/", {"interest": "x"}, format="json").status_code == 404
    assert c.post(f"/api/v1/leads/{foreign}/convert/", {}, format="json").status_code == 404
    assert c.get("/api/v1/leads/").data["count"] == 1


def test_convert_and_deals_in_own_branch(api, scoped):
    c = api(scoped.emp)
    lid = _lead(api, scoped.emp, scoped.a, "0555111004").data["id"]
    r = c.post(f"/api/v1/leads/{lid}/convert/", {}, format="json")
    assert r.status_code == 200, r.data
    deal = r.data["deal"]
    moved = c.post(f"/api/v1/deals/{deal['id']}/lose/", {"reason": "x"}, format="json")
    assert moved.status_code == 200
    other = Customer.objects.create(
        counterparty=Counterparty.objects.create(kind="company", name="Чужой"), branch=scoped.b
    )
    foreign = Deal.objects.create(
        number="D-900001",
        pipeline=scoped.pipe_b if hasattr(scoped, "pipe_b") else Deal.objects.get(pk=deal["id"]).pipeline,
        stage=Deal.objects.get(pk=deal["id"]).pipeline.stages.first(),
        customer=other,
        title="t",
        owner=scoped.sm_b,
        branch=scoped.b,
    )
    assert c.get(f"/api/v1/deals/{foreign.pk}/").status_code == 404
    assert c.post(f"/api/v1/deals/{foreign.pk}/win/", {}, format="json").status_code == 404
    assert c.get("/api/v1/customers/").data["count"] == 1
    body = {"customer_id": str(other.pk), "title": "x"}
    assert c.post("/api/v1/deals/", body, format="json").status_code == 400  # клиент не виден
    assert Lead.objects.filter(branch=scoped.b).count() == 0


def test_counterparties_read_create_scoped_edit_unscoped(api, scoped):
    c = api(scoped.emp)
    assert c.get("/api/v1/counterparties/").status_code == 200
    r = c.post("/api/v1/counterparties/", {"kind": "company", "name": "ОсОО Новая"}, format="json")
    assert r.status_code == 201
    cid = r.data["id"]
    # изменение, архив и слияние общего справочника остаются на обычном праве роли
    assert c.patch(f"/api/v1/counterparties/{cid}/", {"address": "x"}, format="json").status_code == 403
    assert c.delete(f"/api/v1/counterparties/{cid}/").status_code == 403
    assert (
        c.post(f"/api/v1/counterparties/{cid}/merge/", {"target_id": cid}, format="json").status_code == 403
    )
