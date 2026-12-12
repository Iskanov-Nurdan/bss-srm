import pytest

from apps.audit.models import AuditLog
from apps.crm.models import Customer, Deal, Lead
from apps.directory.models import Person
from apps.legal.models import Counterparty

from .conftest import make_pipeline

pytestmark = pytest.mark.django_db
URL = "/api/v1/leads/"


def _lead(api, who, branch, phone="0555 123 456", name="Иванов Пётр", **extra):
    body = {"branch_id": str(branch.pk), "raw_name": name, "raw_phone": phone, "source": "instagram", **extra}
    return api(who).post(URL, body, format="json")


def test_create_and_roles(api, sales):
    r = _lead(api, sales.sm_a, sales.a, interest="Python")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "new" and str(r.data["owner"]["id"]) == str(sales.sm_a.pk)
    assert _lead(api, sales.op_a, sales.a, phone="0700 111 222").status_code == 201
    assert _lead(api, sales.edu_a, sales.a, phone="0700 333 444").status_code == 403
    assert api(sales.edu_a).get(URL).status_code == 200
    assert _lead(api, sales.sm_a, sales.b, phone="0700 555 666").status_code == 403  # чужой филиал
    assert (
        _lead(api, sales.director, sales.b, phone="0700 777 888").status_code == 403
    )  # директору создание не выдано
    assert AuditLog.objects.filter(action="lead.created").count() == 2


def test_scope_404(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    assert api(sales.sm_b).get(f"{URL}{lid}/").status_code == 404
    assert api(sales.sm_b).patch(f"{URL}{lid}/", {"interest": "x"}, format="json").status_code == 404
    assert api(sales.sm_b).delete(f"{URL}{lid}/").status_code == 404
    assert api(sales.sm_b).post(f"{URL}{lid}/convert/", {}, format="json").status_code == 404
    assert api(sales.sm_b).get(URL).data["count"] == 0
    assert api(sales.sm_none).get(URL).data["count"] == 0
    assert api(sales.director).get(f"{URL}{lid}/").status_code == 200
    assert api(sales.edu_a).get(f"{URL}{lid}/").status_code == 200
    assert api(sales.edu_a).patch(f"{URL}{lid}/", {"interest": "x"}, format="json").status_code == 403


def test_validation(api, sales):
    assert (
        api(sales.sm_a).post(URL, {"branch_id": str(sales.a.pk), "source": "x"}, format="json").status_code
        == 400
    )
    assert (
        api(sales.sm_a).post(URL, {"branch_id": str(sales.a.pk), "raw_name": "A"}, format="json").status_code
        == 400
    )
    bad = {"branch_id": "00000000-0000-0000-0000-000000000000", "raw_name": "A", "source": "x"}
    assert api(sales.sm_a).post(URL, bad, format="json").status_code == 400


def test_duplicate_phone(api, sales):
    first = _lead(api, sales.sm_a, sales.a, phone="0555 123 456").data["id"]
    dup = _lead(api, sales.op_a, sales.a, phone="+996 555-123-456")
    assert dup.status_code == 409 and dup.data["error"]["code"] == "possible_duplicate"
    assert dup.data["error"]["details"]["lead_ids"] == [str(first)]
    assert _lead(api, sales.op_a, sales.a, phone="0555123456", force=True).status_code == 201
    # лид другого филиала не раскрывается
    assert _lead(api, sales.sm_b, sales.b, phone="0555123456").status_code == 201
    assert Lead.objects.count() == 3


def test_person_in_directory_reported(api, sales):
    from apps.directory.services import create_person

    p = create_person(
        sales.director,
        {"last_name": "Т", "first_name": "К", "contacts": [{"kind": "phone", "value": "0777000111"}]},
    )
    lead = _lead(api, sales.sm_a, sales.a, phone="0777000111")
    assert lead.status_code == 201  # дубль только среди лидов блокирует; лицо - предупреждение при конверсии
    assert Person.objects.filter(pk=p.pk).exists()


def test_status_flow(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    c = api(sales.sm_a)
    assert c.patch(f"{URL}{lid}/", {"status": "contacted"}, format="json").data["status"] == "contacted"
    assert c.patch(f"{URL}{lid}/", {"status": "new"}, format="json").status_code == 409
    assert c.patch(f"{URL}{lid}/", {"status": "converted"}, format="json").status_code == 409
    r = c.patch(f"{URL}{lid}/", {"status": "disqualified"}, format="json")
    assert r.status_code == 400  # нужна причина
    r = c.patch(
        f"{URL}{lid}/", {"status": "disqualified", "disqualify_reason": "Не дозвонились"}, format="json"
    )
    assert r.status_code == 200 and r.data["disqualify_reason"] == "Не дозвонились"
    assert c.patch(f"{URL}{lid}/", {"interest": "x"}, format="json").data is not None
    assert AuditLog.objects.filter(action="lead.status_changed").count() == 2


def test_closed_lead_not_editable(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    api(sales.sm_a).patch(f"{URL}{lid}/", {"status": "disqualified", "disqualify_reason": "x"}, format="json")
    r = api(sales.sm_a).patch(f"{URL}{lid}/", {"interest": "x"}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "lead_closed"


def test_owner_assignment(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    r = api(sales.sm_a).patch(f"{URL}{lid}/", {"owner_id": str(sales.op_a.pk)}, format="json")
    assert r.status_code == 200 and str(r.data["owner"]["id"]) == str(sales.op_a.pk)
    ghost = "00000000-0000-0000-0000-000000000000"
    assert api(sales.sm_a).patch(f"{URL}{lid}/", {"owner_id": ghost}, format="json").status_code == 400


def test_archive(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    assert api(sales.op_a).delete(f"{URL}{lid}/").status_code == 403
    assert api(sales.sm_a).delete(f"{URL}{lid}/").status_code == 204
    assert api(sales.sm_a).get(f"{URL}{lid}/").status_code == 404


def test_list_filters_and_queries(api, sales, django_assert_max_num_queries):
    _lead(api, sales.sm_a, sales.a, phone="0555 100 100", name="Алия Бекова")
    _lead(api, sales.sm_a, sales.a, phone="0555 200 200", name="Бакыт Исаев")
    _lead(api, sales.sm_b, sales.b, phone="0555 300 300", name="Чужой Лид")
    c = api(sales.sm_a)
    with django_assert_max_num_queries(8):
        r = c.get(URL)
    assert r.data["count"] == 2
    assert c.get(URL, {"search": "алия"}).data["count"] == 1
    assert c.get(URL, {"search": "0555 200"}).data["count"] == 1
    assert c.get(URL, {"status": "qualified"}).data["count"] == 0
    assert c.get(URL, {"ordering": "name"}).data["results"][0]["raw_name"] == "Алия Бекова"
    assert api(sales.director).get(URL).data["count"] == 3


# ------------------------------------------------------------------ конверсия
def _convert(api, who, lid, **body):
    return api(who).post(f"{URL}{lid}/convert/", body, format="json")


def test_convert(api, sales):
    make_pipeline(api, sales.director, sales.a)
    lid = _lead(api, sales.sm_a, sales.a, interest="Python").data["id"]
    r = _convert(api, sales.sm_a, lid)
    assert r.status_code == 200, r.data
    assert (
        r.data["lead"]["status"] == "converted"
        and r.data["lead"]["converted_deal_id"] == r.data["deal"]["id"]
    )
    deal = Deal.objects.get()
    assert deal.stage.title == "Новая" and deal.branch_id == sales.a.pk and deal.number == "D-000001"
    assert deal.student_person is not None and str(deal.student_person) == "Иванов Пётр"
    customer = Customer.objects.get()
    assert customer.branch_id == sales.a.pk and customer.counterparty.kind == "person"
    assert Counterparty.objects.count() == 1
    assert AuditLog.objects.filter(action="lead.converted").count() == 1
    again = _convert(api, sales.sm_a, lid)
    assert again.status_code == 409 and again.data["error"]["code"] == "already_converted"
    assert Deal.objects.count() == 1 and Customer.objects.count() == 1


def test_convert_no_pipeline_rolls_back(api, sales):
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    before = Person.objects.count()
    r = _convert(api, sales.sm_a, lid)
    assert r.status_code == 409 and r.data["error"]["code"] == "no_pipeline"
    assert (
        Person.objects.count() == before
        and Counterparty.objects.count() == 0
        and Customer.objects.count() == 0
    )
    assert Lead.objects.get().status == "new"


def test_convert_roles_and_validation(api, sales):
    make_pipeline(api, sales.director, sales.a)
    lid = _lead(api, sales.sm_a, sales.a, name="Одинслово").data["id"]
    assert _convert(api, sales.op_a, lid).status_code == 403  # у оператора нет прав на клиентов и сделки
    assert _convert(api, sales.edu_a, lid).status_code == 403
    r = _convert(api, sales.sm_a, lid)
    assert r.status_code == 400 and "raw_name" in r.data["error"]["details"]


def test_convert_existing_person_and_duplicate(api, sales):
    make_pipeline(api, sales.director, sales.a)
    l1 = _lead(api, sales.sm_a, sales.a, phone="0555 900 900", name="Сыдыков Эрлан").data["id"]
    assert _convert(api, sales.sm_a, l1).status_code == 200
    # второй лид с тем же телефоном (force) -> справочник находит дубль лица
    l2 = _lead(api, sales.sm_a, sales.a, phone="0555 900 900", name="Сыдыков Эрлан", force=True).data["id"]
    r = _convert(api, sales.sm_a, l2)
    assert r.status_code == 409 and r.data["error"]["code"] == "possible_duplicate"
    person_id = str(Person.objects.get(last_name="Сыдыков").pk)
    r = _convert(api, sales.sm_a, l2, person_id=person_id)
    assert r.status_code == 200
    assert Person.objects.filter(last_name="Сыдыков").count() == 1
    assert Customer.objects.count() == 1 and Deal.objects.count() == 2  # тот же клиент, вторая сделка


def test_convert_picks_org_pipeline_and_checks_branch(api, sales):
    pb = make_pipeline(api, sales.director, sales.b).data["id"]
    lid = _lead(api, sales.sm_a, sales.a).data["id"]
    # воронка чужого филиала недоступна менеджеру филиала A
    assert _convert(api, sales.sm_a, lid, pipeline_id=pb).status_code == 400
    make_pipeline(api, sales.director, title="Общая")
    assert _convert(api, sales.sm_a, lid).status_code == 200
