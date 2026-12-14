import pytest

from apps.audit.models import AuditLog
from apps.crm.models import Customer
from apps.directory.models import Person
from apps.legal.models import Counterparty

from .conftest import make_pipeline

pytestmark = pytest.mark.django_db
CUST = "/api/v1/customers/"
CONT = "/api/v1/customer-contacts/"


def _cp(name="ОсОО Альфа", inn=None, **kw):
    return Counterparty.objects.create(kind="company", name=name, inn=inn, **kw)


def _customer(api, who, branch, cp=None, **extra):
    cp = cp or _cp()
    body = {"counterparty_id": str(cp.pk), "branch_id": str(branch.pk), **extra}
    return api(who).post(CUST, body, format="json")


def test_create_and_roles(api, sales):
    r = _customer(api, sales.sm_a, sales.a, segment="IT")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "prospect" and r.data["counterparty"]["name"] == "ОсОО Альфа"
    assert Counterparty.objects.get().is_customer is True
    assert _customer(api, sales.op_a, sales.a, _cp("Б")).status_code == 403
    assert _customer(api, sales.director, sales.a, _cp("В")).status_code == 403
    assert _customer(api, sales.sm_a, sales.b, _cp("Г")).status_code == 403
    assert api(sales.director).get(CUST).status_code == 200
    assert api(sales.op_a).get(CUST).status_code == 403
    assert AuditLog.objects.filter(action="customer.created").count() == 1


def test_one_customer_per_counterparty(api, sales):
    cp = _cp()
    assert _customer(api, sales.sm_a, sales.a, cp).status_code == 201
    r = _customer(api, sales.sm_a, sales.a, cp)
    assert r.status_code == 409 and r.data["error"]["code"] == "customer_exists"
    r = _customer(api, sales.sm_b, sales.b, cp)  # чужой филиал не раскрывается
    assert r.status_code == 409 and r.data["error"]["details"]["customer_id"] is None


def test_validation(api, sales):
    body = {"counterparty_id": "00000000-0000-0000-0000-000000000000", "branch_id": str(sales.a.pk)}
    assert api(sales.sm_a).post(CUST, body, format="json").status_code == 400
    assert api(sales.sm_a).post(CUST, {"branch_id": str(sales.a.pk)}, format="json").status_code == 400


def test_scope_and_detail(api, sales):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    assert api(sales.sm_b).get(f"{CUST}{cid}/").status_code == 404
    assert api(sales.sm_b).patch(f"{CUST}{cid}/", {"segment": "x"}, format="json").status_code == 404
    assert api(sales.sm_b).get(CUST).data["count"] == 0
    assert api(sales.director).get(f"{CUST}{cid}/").status_code == 200
    assert api(sales.director).patch(f"{CUST}{cid}/", {"segment": "x"}, format="json").status_code == 403
    d = api(sales.sm_a).get(f"{CUST}{cid}/").data
    assert d["contacts"] == [] and d["deals"] == [] and d["counterparty"]["legal_name"] is None


def test_status_flow(api, sales):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    c = api(sales.sm_a)
    assert c.patch(f"{CUST}{cid}/", {"status": "inactive"}, format="json").status_code == 409
    r = c.patch(f"{CUST}{cid}/", {"status": "active"}, format="json")
    assert r.status_code == 200 and r.data["since"] is not None
    assert c.patch(f"{CUST}{cid}/", {"status": "inactive"}, format="json").data["status"] == "inactive"
    assert AuditLog.objects.filter(action="customer.status_changed").count() == 2


def test_update_owner_and_archive(api, sales):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    r = api(sales.sm_a).patch(
        f"{CUST}{cid}/", {"owner_id": str(sales.op_a.pk), "segment": "B2B"}, format="json"
    )
    assert r.status_code == 200 and r.data["segment"] == "B2B"
    assert api(sales.sm_a).delete(f"{CUST}{cid}/").status_code == 403
    assert api(sales.director).delete(f"{CUST}{cid}/").status_code == 204
    assert api(sales.sm_a).get(f"{CUST}{cid}/").status_code == 404
    assert Customer.all_objects.get(pk=cid).is_deleted


def test_archive_blocked_by_open_deal(api, sales):
    make_pipeline(api, sales.director, sales.a)
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    d = api(sales.sm_a).post("/api/v1/deals/", {"customer_id": cid, "title": "Сделка"}, format="json")
    assert d.status_code == 201
    r = api(sales.director).delete(f"{CUST}{cid}/")
    assert r.status_code == 409 and r.data["error"]["code"] == "customer_in_use"


def test_list_filters_and_queries(api, sales, django_assert_max_num_queries):
    _customer(api, sales.sm_a, sales.a, _cp("Альфа", "1111111111"), segment="IT")
    _customer(api, sales.sm_a, sales.a, _cp("Бета", "2222222222"))
    _customer(api, sales.sm_b, sales.b, _cp("Гамма"))
    c = api(sales.sm_a)
    with django_assert_max_num_queries(8):
        r = c.get(CUST)
    assert r.data["count"] == 2 and r.data["results"][0]["open_deals"] == 0
    assert c.get(CUST, {"search": "Альф"}).data["count"] == 1
    assert c.get(CUST, {"search": "2222"}).data["count"] == 1
    assert c.get(CUST, {"segment": "IT"}).data["count"] == 1
    assert c.get(CUST, {"ordering": "name"}).data["results"][0]["counterparty"]["name"] == "Альфа"
    assert api(sales.director).get(CUST).data["count"] == 3


def test_counterparty_merge_with_customers_conflicts(api, sales):
    a, b = _cp("A", "3333333333"), _cp("B", "4444444444")
    cid = _customer(api, sales.sm_a, sales.a, a).data["id"]
    r = api(sales.director).post(
        f"/api/v1/counterparties/{b.pk}/merge/", {"target_id": str(a.pk)}, format="json"
    )
    assert r.status_code == 200  # у источника нет клиента
    c = _cp("C")
    _customer(api, sales.sm_a, sales.a, c)
    r = api(sales.director).post(
        f"/api/v1/counterparties/{c.pk}/merge/", {"target_id": str(a.pk)}, format="json"
    )
    assert r.status_code == 409
    assert Counterparty.objects.filter(pk=c.pk).exists() and Customer.objects.count() == 2
    # слияние переносит клиента на целевого
    d = _cp("D")
    did = _customer(api, sales.sm_a, sales.a, d).data["id"]
    e = _cp("E")
    r = api(sales.director).post(
        f"/api/v1/counterparties/{d.pk}/merge/", {"target_id": str(e.pk)}, format="json"
    )
    assert r.status_code == 200 and Customer.objects.get(pk=did).counterparty_id == e.pk
    assert cid


def test_counterparty_with_customer_cannot_be_archived(api, sales):
    cp = _cp()
    _customer(api, sales.sm_a, sales.a, cp)
    r = api(sales.director).delete(f"/api/v1/counterparties/{cp.pk}/")
    assert r.status_code == 409


# ------------------------------------------------------------------ контакты
def _contact(api, who, customer_id, **extra):
    return api(who).post(CONT, {"customer_id": customer_id, **extra}, format="json")


def _person_body(last="Бакиров", phone="0555010203"):
    return {"last_name": last, "first_name": "Нур", "contacts": [{"kind": "phone", "value": phone}]}


def test_contact_create_roles_scope(api, sales):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    r = _contact(api, sales.sm_a, cid, person=_person_body(), role="Бухгалтер")
    assert r.status_code == 201, r.data
    assert r.data["is_primary"] is True and r.data["role"] == "Бухгалтер"
    assert r.data["person"]["contacts"][0]["value"] == "0555010203"
    # оператору доступна работа с контактами, но клиентов он не видит: карточка клиента для него закрыта
    assert _contact(api, sales.op_a, cid, person=_person_body("Второй", "0700000001")).status_code == 201
    assert _contact(api, sales.edu_a, cid, person=_person_body("Третий", "0700000002")).status_code == 403
    assert _contact(api, sales.sm_b, cid, person=_person_body("Чужой", "0700000003")).status_code == 400
    assert api(sales.sm_b).get(CONT).data["count"] == 0
    pid = r.data["id"]
    assert api(sales.sm_b).get(f"{CONT}{pid}/").status_code == 404
    assert api(sales.director).get(f"{CONT}{pid}/").status_code == 200
    assert api(sales.director).patch(f"{CONT}{pid}/", {"role": "x"}, format="json").status_code == 403
    assert api(sales.op_a).delete(f"{CONT}{pid}/").status_code == 403
    assert api(sales.sm_a).delete(f"{CONT}{pid}/").status_code == 204
    assert AuditLog.objects.filter(action="customer_contact.archived").count() == 1


def test_contact_is_the_same_person_as_student(api, sales):
    from apps.education.models import Student

    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    student = api(sales.edu_a).post(
        "/api/v1/students/",
        {"branch_id": str(sales.a.pk), "person": _person_body("Студент", "0555777888")},
        format="json",
    )
    assert student.status_code == 201, student.data
    person_id = student.data["person_id"]
    r = _contact(api, sales.sm_a, cid, person_id=str(person_id))
    assert r.status_code == 201 and str(r.data["person"]["id"]) == str(person_id)
    assert Person.objects.filter(last_name="Студент").count() == 1 and Student.objects.count() == 1
    # изменение телефона лица видно в контакте
    api(sales.director).patch(
        f"/api/v1/persons/{person_id}/",
        {"contacts": [{"kind": "phone", "value": "0555999000"}]},
        format="json",
    )
    got = api(sales.sm_a).get(f"{CONT}{r.data['id']}/").data
    assert got["person"]["contacts"][0]["value"] == "0555999000"


def test_contact_duplicates_and_primary(api, sales):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    first = _contact(api, sales.sm_a, cid, person=_person_body()).data
    dup = _contact(api, sales.sm_a, cid, person=_person_body())
    assert dup.status_code == 409 and dup.data["error"]["code"] == "possible_duplicate"
    again = _contact(api, sales.sm_a, cid, person_id=str(first["person"]["id"]))
    assert again.status_code == 409 and again.data["error"]["code"] == "contact_exists"
    second = _contact(api, sales.sm_a, cid, person=_person_body("Второй", "0700111222"), is_primary=True).data
    assert second["is_primary"] is True
    listing = api(sales.sm_a).get(CONT, {"customer": cid}).data["results"]
    assert {x["id"]: x["is_primary"] for x in listing} == {first["id"]: False, second["id"]: True}
    r = api(sales.sm_a).patch(
        f"{CONT}{first['id']}/", {"is_primary": True, "role": "Директор"}, format="json"
    )
    assert r.status_code == 200 and r.data["is_primary"] is True
    listing = api(sales.sm_a).get(CONT, {"customer": cid}).data["results"]
    assert sum(x["is_primary"] for x in listing) == 1


def test_contact_validation_and_queries(api, sales, django_assert_max_num_queries):
    cid = _customer(api, sales.sm_a, sales.a).data["id"]
    assert _contact(api, sales.sm_a, cid).status_code == 400
    assert _contact(api, sales.sm_a, cid, person_id="00000000-0000-0000-0000-000000000000").status_code == 400
    for i in range(3):
        _contact(api, sales.sm_a, cid, person=_person_body(f"Ф{i}", f"07001000{i}0"))
    with django_assert_max_num_queries(8):
        r = api(sales.sm_a).get(CONT, {"customer": cid})
    assert r.data["count"] == 3
