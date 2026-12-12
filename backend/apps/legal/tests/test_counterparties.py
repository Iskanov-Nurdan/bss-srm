import pytest

from apps.audit.models import AuditLog
from apps.directory.models import Person
from apps.legal.models import Counterparty
from apps.legal.references import register_counterparty_reference
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
URL = "/api/v1/counterparties/"


@pytest.fixture
def lw(world):
    world.sales = make_user("sales@corp.kg", "sales_manager")
    world.oper = make_user("oper@corp.kg", "operator")
    world.edu = make_user("edu@corp.kg", "education_manager")
    return world


def _create(api, who, inn="01234567890123", name="ОсОО Ромашка", **extra):
    return api(who).post(URL, {"kind": "company", "name": name, "inn": inn, **extra}, format="json")


def test_create_and_get(api, lw):
    r = _create(api, lw.sales, bank_details={"bank": "Оптима", "account": "1"}, is_supplier=True)
    assert r.status_code == 201, r.data
    assert r.data["inn"] == "01234567890123" and r.data["is_supplier"] is True
    got = api(lw.oper).get(f"{URL}{r.data['id']}/")
    assert got.status_code == 200 and got.data["bank_details"]["bank"] == "Оптима"
    assert AuditLog.objects.filter(action="counterparty.created").count() == 1


def test_roles(api, lw):
    cid = _create(api, lw.sales).data["id"]
    assert api(lw.oper).post(URL, {"kind": "company", "name": "X"}, format="json").status_code == 403
    assert api(lw.oper).patch(f"{URL}{cid}/", {"name": "Y"}, format="json").status_code == 403
    assert api(lw.sales).delete(f"{URL}{cid}/").status_code == 403
    assert api(lw.sales).post(f"{URL}{cid}/merge/", {"target_id": cid}, format="json").status_code == 403
    assert api(lw.edu).get(URL).status_code == 403
    assert api(lw.director).get(URL).status_code == 200
    assert api(lw.sales).patch(f"{URL}{cid}/", {"address": "Бишкек"}, format="json").status_code == 200


def test_unknown_is_404(api, lw):
    assert api(lw.sales).get(f"{URL}00000000-0000-0000-0000-000000000000/").status_code == 404


def test_inn_unique(api, lw):
    _create(api, lw.sales)
    r = _create(api, lw.sales, name="Дубль")
    assert r.status_code == 409 and r.data["error"]["code"] == "inn_exists"
    other = _create(api, lw.sales, inn="99999999999999", name="Другой").data["id"]
    r = api(lw.sales).patch(f"{URL}{other}/", {"inn": "01234567890123"}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "inn_exists"


def test_validation(api, lw):
    assert _create(api, lw.sales, inn="12ab").status_code == 400
    assert api(lw.sales).post(URL, {"kind": "company"}, format="json").status_code == 400
    assert api(lw.sales).post(URL, {"kind": "bogus", "name": "x"}, format="json").status_code == 400
    r = api(lw.sales).post(URL, {"kind": "person"}, format="json")
    assert r.status_code == 400
    r = _create(api, lw.sales, inn=None, name="Без ИНН")
    r2 = _create(api, lw.sales, inn="", name="Без ИНН 2")
    assert r.status_code == 201 and r2.status_code == 201  # пустой ИНН не конфликтует


def test_person_counterparty(api, lw):
    body = {
        "kind": "person",
        "person": {
            "last_name": "Исаев",
            "first_name": "Бек",
            "contacts": [{"kind": "phone", "value": "0555000111"}],
        },
    }
    r = api(lw.sales).post(URL, body, format="json")
    assert r.status_code == 201 and r.data["name"] == "Исаев Бек" and r.data["person_id"]
    pid = r.data["person_id"]
    again = api(lw.sales).post(URL, {"kind": "person", "person_id": pid}, format="json")
    assert again.status_code == 409 and again.data["error"]["code"] == "counterparty_exists"
    dup = api(lw.sales).post(URL, body, format="json")
    assert dup.status_code == 409  # possible_duplicate из справочника лиц
    assert Person.objects.filter(last_name="Исаев").count() == 1


def test_company_cannot_have_person(api, lw):
    p = Person.objects.create(last_name="А", first_name="Б")
    r = _create(api, lw.sales, person_id=str(p.pk))
    assert r.status_code == 400


def test_list_filters_and_queries(api, lw, django_assert_max_num_queries):
    _create(api, lw.sales, inn="1111111111", name="Альфа", is_supplier=True)
    _create(api, lw.sales, inn="2222222222", name="Бета", is_customer=True)
    _create(api, lw.sales, inn=None, name="Гамма")
    c = api(lw.sales)
    with django_assert_max_num_queries(8):
        r = c.get(URL)
    assert r.data["count"] == 3
    assert [x["name"] for x in r.data["results"]] == ["Альфа", "Бета", "Гамма"]
    assert c.get(URL, {"search": "2222"}).data["count"] == 1
    assert c.get(URL, {"search": "альф"}).data["count"] == 1
    assert c.get(URL, {"is_supplier": "true"}).data["count"] == 1
    assert c.get(URL, {"inn": "2222222222"}).data["results"][0]["name"] == "Бета"
    assert c.get(URL, {"ordering": "-name"}).data["results"][0]["name"] == "Гамма"


def test_update_audit_and_deactivate(api, lw):
    cid = _create(api, lw.sales).data["id"]
    r = api(lw.sales).patch(f"{URL}{cid}/", {"is_active": False, "legal_name": "ОсОО"}, format="json")
    assert r.status_code == 200 and r.data["is_active"] is False
    assert AuditLog.objects.filter(action="counterparty.updated").exists()
    assert api(lw.sales).patch(f"{URL}{cid}/", {"name": " "}, format="json").status_code == 400


def test_archive_frees_inn(api, lw):
    cid = _create(api, lw.sales).data["id"]
    assert api(lw.director).delete(f"{URL}{cid}/").status_code == 204
    assert api(lw.sales).get(f"{URL}{cid}/").status_code == 404
    assert _create(api, lw.sales).status_code == 201
    assert AuditLog.objects.filter(action="counterparty.archived").count() == 1


def test_merge_moves_references(api, lw):
    src = Counterparty.objects.create(
        kind="company", name="Старый", inn="3333333333", address="Ош", is_supplier=True
    )
    dst = Counterparty.objects.create(kind="company", name="Новый")
    r = api(lw.director).post(f"{URL}{src.pk}/merge/", {"target_id": str(dst.pk)}, format="json")
    assert r.status_code == 200
    assert r.data["inn"] == "3333333333" and r.data["address"] == "Ош" and r.data["is_supplier"] is True
    assert api(lw.director).get(f"{URL}{src.pk}/").status_code == 404
    assert Counterparty.all_objects.get(pk=src.pk).merged_into_id == dst.pk
    log = AuditLog.objects.get(action="counterparty.merged")
    assert log.changes["source"] == str(src.pk)
    # повтор: источник уже объединён
    again = api(lw.director).post(f"{URL}{src.pk}/merge/", {"target_id": str(dst.pk)}, format="json")
    assert again.status_code == 404


def test_merge_validation(api, lw):
    a = Counterparty.objects.create(kind="company", name="A")
    p = Person.objects.create(last_name="П", first_name="Л")
    b = Counterparty.objects.create(kind="person", name="П Л", person=p)
    d = api(lw.director)
    assert d.post(f"{URL}{a.pk}/merge/", {"target_id": str(a.pk)}, format="json").status_code == 400
    r = d.post(f"{URL}{a.pk}/merge/", {"target_id": str(b.pk)}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "kind_mismatch"
    ghost = "00000000-0000-0000-0000-000000000000"
    assert d.post(f"{URL}{a.pk}/merge/", {"target_id": ghost}, format="json").status_code == 404


def test_registered_reference_blocks_archive_and_is_moved_on_merge(api, lw):
    from apps.directory.models import Person as P

    # Person.merged_into не FK на Counterparty; проверяем механику реестра на Counterparty.merged_into
    register_counterparty_reference(Counterparty, "merged_into")
    try:
        a = Counterparty.objects.create(kind="company", name="A", inn="4444444444")
        b = Counterparty.objects.create(kind="company", name="B", inn="5555555555")
        Counterparty.objects.create(kind="company", name="C", merged_into=a)
        assert api(lw.director).delete(f"{URL}{a.pk}/").status_code == 409
        r = api(lw.director).post(f"{URL}{a.pk}/merge/", {"target_id": str(b.pk)}, format="json")
        assert r.status_code == 200
        assert Counterparty.objects.get(name="C").merged_into_id == b.pk
        assert P  # импорт используется
    finally:
        from apps.legal import references

        references._REFERENCES.remove((Counterparty, "merged_into", None))
