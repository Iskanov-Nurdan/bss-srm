"""Правки по ревью feat/crm-sales: каждый пункт сначала красный тест."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext

from apps.audit.models import AuditLog
from apps.common.exceptions import ApiError
from apps.crm import services
from apps.crm.models import Customer, Deal
from apps.directory.models import Person
from apps.education.models import Course, Enrollment, Group, Student
from apps.legal.models import Counterparty

from .conftest import make_pipeline

pytestmark = pytest.mark.django_db
URL = "/api/v1/deals/"


@pytest.fixture
def pipe(api, sales):
    r = make_pipeline(api, sales.director)
    sales.stage = {s["title"]: s["id"] for s in r.data["stages"]}
    sales.cust = Customer.objects.create(
        counterparty=Counterparty.objects.create(kind="company", name="ОсОО Клиент"),
        branch=sales.a,
        owner=sales.sm_a,
    )
    return sales


def _deal(api, who, sales, **extra):
    body = {"customer_id": str(sales.cust.pk), "title": "Курс", "amount": "15000", **extra}
    return api(who).post(URL, body, format="json")


def _course_deal(api, pipe, person=None):
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    person = person or Person.objects.create(last_name="Эшов", first_name="Тимур")
    did = _deal(api, pipe.sm_a, pipe, course_id=str(course.pk), student_person_id=str(person.pk)).data["id"]
    return course, person, did


# №2: цена зачисления - цена курса, а не сумма сделки
def test_enrollment_price_is_course_price(api, pipe):
    course, person, did = _course_deal(api, pipe)
    group = Group.objects.create(course=course, branch=pipe.a, name="PY-1", capacity=2, status="planned")
    r = api(pipe.sm_a).patch(f"{URL}{did}/", {"version": 1, "amount": "0"}, format="json")
    assert r.status_code == 200
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json")
    assert r.status_code == 200, r.data
    assert Enrollment.objects.get().price == Decimal("12000.00")


# №8: только KGS
def test_deal_currency_kgs_only(api, pipe):
    assert _deal(api, pipe.sm_a, pipe, currency="USD").status_code == 400
    ok = _deal(api, pipe.sm_a, pipe, currency="KGS")
    assert ok.status_code == 201
    r = api(pipe.sm_a).patch(f"{URL}{ok.data['id']}/", {"version": 1, "currency": "EUR"}, format="json")
    assert r.status_code == 400


# №6: архивный студент и гонка создания студента - понятный 409
def test_win_with_archived_student_is_409(api, pipe):
    person = Person.objects.create(last_name="Архив", first_name="Студент")
    Student.objects.create(person=person, branch=pipe.a, is_deleted=True)
    _, _, did = _course_deal(api, pipe, person)
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "student_archived"
    assert Deal.objects.get(pk=did).stage.title == "Новая"


def test_win_student_race_is_409(api, pipe, monkeypatch):
    _, _, did = _course_deal(api, pipe)

    def boom(*a, **kw):
        raise IntegrityError("duplicate key value violates unique constraint")

    monkeypatch.setattr(services.education, "create_student", boom)
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "student_exists"
    assert Deal.objects.get(pk=did).stage.title == "Новая"


# №7: студент чужого филиала - нейтральный 409
def test_win_with_student_of_other_branch_is_neutral_409(api, pipe):
    person = Person.objects.create(last_name="Чужой", first_name="Студент")
    other = Student.objects.create(person=person, branch=pipe.b)
    _, _, did = _course_deal(api, pipe, person)
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "student_unavailable"
    text = str(r.data)
    assert str(other.pk) not in text and pipe.b.name not in text and "student_id" not in text
    assert Deal.objects.get(pk=did).student_id is None


# №14 и №1: права проверяются до операций; группа чужого филиала даёт 403
def test_win_with_group_checks_permission_first(api, pipe, monkeypatch):
    course, _, did = _course_deal(api, pipe)
    group = Group.objects.create(course=course, branch=pipe.b, name="PY-1", capacity=2, status="planned")

    def forbidden(*a, **kw):
        raise AssertionError("студент не должен создаваться до проверки прав")

    monkeypatch.setattr(services.education, "create_student", forbidden)
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json")
    assert r.status_code == 403
    assert Student.objects.count() == 0 and Deal.objects.get(pk=did).stage.title == "Новая"


def test_sales_manager_enrolls_but_cannot_expel_or_set_price(api, pipe):
    """Решение заказчика 2026-12-12: продажи зачисляют по выигранной сделке, но не отчисляют."""
    course, person, did = _course_deal(api, pipe)
    group = Group.objects.create(course=course, branch=pipe.a, name="PY-1", capacity=5, status="planned")
    c = api(pipe.sm_a)
    assert c.post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json").status_code == 200
    enrollment = Enrollment.objects.get()
    r = c.post(f"/api/v1/enrollments/{enrollment.pk}/close/", {"status": "dropped"}, format="json")
    assert r.status_code == 403
    with pytest.raises(ApiError) as e:
        services.education.close_enrollment(pipe.sm_a, enrollment, "dropped")
    assert e.value.status_code == 403
    other = Student.objects.create(
        person=Person.objects.create(last_name="Второй", first_name="Т"), branch=pipe.a
    )
    with pytest.raises(ApiError) as e:
        services.education.enroll(pipe.sm_a, other, group, {"price": Decimal("1")})
    assert e.value.status_code == 403
    enrollment.refresh_from_db()
    assert enrollment.status == "active" and Enrollment.objects.count() == 1


# №10: блокировка сделки только своей строки
def test_deal_lock_is_of_self(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    with CaptureQueriesContext(connection) as ctx:
        r = api(pipe.sm_a).post(
            f"{URL}{did}/move/", {"stage_id": pipe.stage["Переговоры"], "version": 1}, format="json"
        )
    assert r.status_code == 200
    locks = [q["sql"] for q in ctx.captured_queries if "FOR UPDATE" in q["sql"]]
    assert locks and all("FOR UPDATE OF" in q for q in locks)


# №13: смена статуса лида не пишет двойной аудит
def test_lead_status_change_single_audit(api, pipe):
    r = api(pipe.sm_a).post(
        "/api/v1/leads/",
        {"branch_id": str(pipe.a.pk), "raw_name": "Иванов Пётр", "raw_phone": "0555000999", "source": "x"},
        format="json",
    )
    lid = r.data["id"]
    api(pipe.sm_a).patch(f"/api/v1/leads/{lid}/", {"status": "contacted"}, format="json")
    assert AuditLog.objects.filter(action="lead.status_changed").count() == 1
    assert AuditLog.objects.filter(action="lead.updated").count() == 0


# №15: архивный клиент не позволяет архивировать контрагента
def test_archived_customer_still_blocks_counterparty_archive(api, pipe):
    cp = Counterparty.objects.create(kind="company", name="К2")
    cid = (
        api(pipe.sm_a)
        .post(
            "/api/v1/customers/", {"counterparty_id": str(cp.pk), "branch_id": str(pipe.a.pk)}, format="json"
        )
        .data["id"]
    )
    assert api(pipe.director).delete(f"/api/v1/customers/{cid}/").status_code == 204
    assert api(pipe.director).delete(f"/api/v1/counterparties/{cp.pk}/").status_code == 409


# №5: порядок номеров после миллиона
def test_deal_number_sorts_numerically(api, pipe):
    first = _deal(api, pipe.sm_a, pipe)
    Deal.objects.filter(pk=first.data["id"]).update(number="D-999999")
    second = _deal(api, pipe.sm_a, pipe)
    assert second.data["number"] == "D-1000000"
    assert _deal(api, pipe.sm_a, pipe).data["number"] == "D-1000001"
