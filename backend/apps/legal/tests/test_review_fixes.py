"""Правки по ревью feat/crm-sales для контрагентов."""

import pytest
from django.db import IntegrityError, transaction

from apps.audit.models import AuditLog
from apps.common.exceptions import ApiError
from apps.crm.models import Customer, Lead
from apps.directory import services as directory
from apps.directory.models import Person
from apps.legal import services as legal
from apps.legal.models import Counterparty
from apps.organizations.models import Branch, Company, Organization
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
URL = "/api/v1/counterparties/"


@pytest.fixture
def lw(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Академия")
    world.a = Branch.objects.create(company=company, name="Бишкек")
    world.b = Branch.objects.create(company=company, name="Ош")
    world.sm_a = make_user("sm.a@corp.kg", "sales_manager", branch=world.a, company=company)
    return world


def _pc(name="П Л", **kw):
    p = Person.objects.create(last_name=name, first_name="Тест")
    return p, Counterparty.objects.create(kind="person", name=name, person=p, **kw)


# №3
def test_one_active_counterparty_per_person():
    p, _ = _pc()
    with pytest.raises(IntegrityError), transaction.atomic():
        Counterparty.objects.create(kind="person", name="дубль", person=p)


def test_create_person_counterparty_race_is_409(api, lw, monkeypatch):
    p = Person.objects.create(last_name="Гонка", first_name="Т")
    Counterparty.objects.create(kind="person", name="Гонка Т", person=p)
    monkeypatch.setattr(legal, "_person_taken", lambda person: False)  # проверка «проскочила» параллельно
    r = api(lw.sm_a).post(URL, {"kind": "person", "person_id": str(p.pk)}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "counterparty_exists"


def test_archived_person_counterparty_frees_person(api, lw):
    p, cp = _pc()
    assert api(lw.director).delete(f"{URL}{cp.pk}/").status_code == 204
    r = api(lw.sm_a).post(URL, {"kind": "person", "person_id": str(p.pk)}, format="json")
    assert r.status_code == 201


def test_convert_reuses_counterparty_created_concurrently(api, lw, monkeypatch):
    from apps.crm.tests.conftest import make_pipeline

    make_pipeline(api, lw.director, lw.a)
    p, cp = _pc("Сидоров")
    monkeypatch.setattr(legal, "counterparty_for_person", lambda person: None)
    monkeypatch.setattr(legal, "_person_taken", lambda person: False)
    lead = Lead.objects.create(person=p, raw_name="Сидоров Тест", source="x", branch=lw.a, owner=lw.sm_a)
    r = api(lw.sm_a).post(f"/api/v1/leads/{lead.pk}/convert/", {}, format="json")
    assert r.status_code == 200, r.data
    assert Counterparty.objects.filter(person=p).count() == 1
    assert Customer.objects.get().counterparty_id == cp.pk


# №4
def test_merge_of_different_persons_is_409(api, lw):
    _, a = _pc("Первый")
    _, b = _pc("Второй")
    r = api(lw.director).post(f"{URL}{a.pk}/merge/", {"target_id": str(b.pk)}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "persons_differ"
    assert Counterparty.objects.count() == 2


def test_merge_with_force_then_merge_persons(api, lw):
    from apps.directory.services import archive_person

    pa, a = _pc("Первый")
    pb, b = _pc("Второй")
    r = api(lw.director).post(f"{URL}{a.pk}/merge/", {"target_id": str(b.pk), "force": True}, format="json")
    assert r.status_code == 200, r.data
    log = AuditLog.objects.get(action="counterparty.merged")
    assert log.changes["source_person_id"] == str(pa.pk) and log.changes["target_person_id"] == str(pb.pk)
    # лица теперь сливаются: уникальность действует только на неархивных контрагентах
    directory.merge_persons(lw.director, pb, pa)
    b.refresh_from_db()
    assert b.person_id == pa.pk and not Person.all_objects.get(pk=b.person_id).is_deleted  # живое лицо
    assert Person.all_objects.get(pk=pb.pk).merged_into_id == pa.pk
    with pytest.raises(ApiError) as e:  # контрагент не даёт заархивировать лицо
        archive_person(lw.director, pa)
    assert e.value.status_code == 409


def test_archive_person_blocked_by_counterparty(api, lw):
    p, _ = _pc("Связанный")
    r = api(lw.director).delete(f"/api/v1/persons/{p.pk}/")
    assert r.status_code == 409


def test_merge_audits_lost_values_masked(api, lw):
    src = Counterparty.objects.create(
        kind="company",
        name="Старое имя",
        legal_name="ОсОО Старое",
        address="Ош",
        inn="5555555555",
        bank_details={"account": "1234567890123456", "bank": "Оптима"},
    )
    dst = Counterparty.objects.create(
        kind="company",
        name="Новое имя",
        legal_name="ОсОО Новое",
        address="Бишкек",
        inn="6666666666",
        bank_details={"account": "9999999999"},
    )
    r = api(lw.director).post(f"{URL}{src.pk}/merge/", {"target_id": str(dst.pk)}, format="json")
    assert r.status_code == 200
    log = AuditLog.objects.get(action="counterparty.merged")
    lost = log.changes["lost"]
    assert lost["name"] == "Старое имя" and lost["address"] == "Ош" and lost["inn"] == "5555555555"
    assert lost["legal_name"] == "ОсОО Старое"
    assert lost["bank_details"]["account"] == "***3456"
    assert "1234567890123456" not in str(log.changes)


def test_merge_with_invisible_customers_is_403(lw):
    from apps.crm.models import Customer

    src = Counterparty.objects.create(kind="company", name="С")
    dst = Counterparty.objects.create(kind="company", name="Ц")
    Customer.objects.create(counterparty=src, branch=lw.b)
    with pytest.raises(ApiError) as e:
        legal.merge_counterparties(lw.sm_a, src, dst)
    assert e.value.status_code == 403 and str(lw.b.pk) not in str(e.value.message) + str(e.value.details)
    assert Customer.objects.get().counterparty_id == src.pk
    legal.merge_counterparties(lw.director, src, dst)  # у директора область - вся организация
    assert Customer.objects.get().counterparty_id == dst.pk
