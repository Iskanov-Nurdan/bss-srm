import threading  # noqa: F401
from decimal import Decimal

import pytest

from apps.audit.models import AuditLog
from apps.crm.models import Customer, Deal
from apps.directory.models import Person
from apps.education.models import Course, Enrollment, Group, Student
from apps.legal.models import Counterparty

from .conftest import grant, make_pipeline

pytestmark = pytest.mark.django_db
URL = "/api/v1/deals/"


@pytest.fixture
def pipe(api, sales):
    r = make_pipeline(api, sales.director)
    sales.pipe = r.data
    sales.stage = {s["title"]: s["id"] for s in r.data["stages"]}
    sales.cust = Customer.objects.create(
        counterparty=Counterparty.objects.create(kind="company", name="ОсОО Клиент"),
        branch=sales.a,
        owner=sales.sm_a,
    )
    return sales


def _deal(api, who, sales, **extra):
    body = {"customer_id": str(sales.cust.pk), "title": "Курс Python", "amount": "15000", **extra}
    return api(who).post(URL, body, format="json")


def test_create_roles_scope(api, pipe):
    r = _deal(api, pipe.sm_a, pipe)
    assert r.status_code == 201, r.data
    assert r.data["number"] == "D-000001" and r.data["stage"]["title"] == "Новая" and r.data["version"] == 1
    assert Decimal(str(r.data["amount"])) == Decimal("15000")
    assert _deal(api, pipe.sm_a, pipe).data["number"] == "D-000002"
    assert _deal(api, pipe.op_a, pipe).status_code == 403
    assert _deal(api, pipe.director, pipe).status_code == 403
    assert _deal(api, pipe.sm_b, pipe).status_code == 400  # клиент другого филиала не виден
    did = r.data["id"]
    assert api(pipe.sm_b).get(f"{URL}{did}/").status_code == 404
    assert api(pipe.sm_b).get(URL).data["count"] == 0
    assert api(pipe.op_a).get(f"{URL}{did}/").status_code == 200
    assert api(pipe.op_a).patch(f"{URL}{did}/", {"version": 1}, format="json").status_code == 403
    assert api(pipe.edu_a).get(URL).status_code == 403
    assert api(pipe.director).get(URL).data["count"] == 2
    assert AuditLog.objects.filter(action="deal.created").count() == 2


def test_create_validation(api, pipe):
    assert api(pipe.sm_a).post(URL, {"title": "x"}, format="json").status_code == 400
    assert _deal(api, pipe.sm_a, pipe, amount="-1").status_code == 400
    assert _deal(api, pipe.sm_a, pipe, pipeline_id="00000000-0000-0000-0000-000000000000").status_code == 400
    assert _deal(api, pipe.sm_a, pipe, course_id="00000000-0000-0000-0000-000000000000").status_code == 400
    other = make_pipeline(api, pipe.director, pipe.b, title="Ош").data["id"]
    assert _deal(api, pipe.sm_a, pipe, pipeline_id=other).status_code == 400


def test_course_fills_amount(api, pipe):
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    r = _deal(api, pipe.sm_a, pipe, course_id=str(course.pk), amount="0")
    assert Decimal(str(r.data["amount"])) == Decimal("12000")


def test_move_and_version_lock(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    c = api(pipe.sm_a)
    r = c.post(f"{URL}{did}/move/", {"stage_id": pipe.stage["Переговоры"], "version": 1}, format="json")
    assert r.status_code == 200 and r.data["stage"]["title"] == "Переговоры" and r.data["version"] == 2
    # второй менеджер двигает по устаревшей версии
    r = c.post(f"{URL}{did}/move/", {"stage_id": pipe.stage["Новая"], "version": 1}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "version_conflict"
    assert r.data["error"]["details"]["version"] == 2
    assert c.get(f"{URL}{did}/").data["stage"]["title"] == "Переговоры"
    # обязательна версия, этап чужой воронки и финальные этапы закрыты
    assert c.post(f"{URL}{did}/move/", {"stage_id": pipe.stage["Новая"]}, format="json").status_code == 400
    other = make_pipeline(api, pipe.director, title="Другая").data["stages"][0]["id"]
    assert c.post(f"{URL}{did}/move/", {"stage_id": other, "version": 2}, format="json").status_code == 400
    r = c.post(f"{URL}{did}/move/", {"stage_id": pipe.stage["Выиграна"], "version": 2}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "final_stage"
    assert (
        c.post(f"{URL}{did}/move/", {"stage_id": pipe.stage["Переговоры"], "version": 2}, format="json").data[
            "version"
        ]
        == 2
    )
    assert AuditLog.objects.filter(action="deal.moved").count() == 1


def test_patch_with_version(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    c = api(pipe.sm_a)
    r = c.patch(
        f"{URL}{did}/",
        {"version": 1, "title": "Новое", "amount": "20000", "expected_close": "2027-01-15"},
        format="json",
    )
    assert r.status_code == 200 and r.data["title"] == "Новое" and r.data["version"] == 2
    assert c.patch(f"{URL}{did}/", {"version": 1, "title": "Х"}, format="json").status_code == 409
    assert c.patch(f"{URL}{did}/", {"title": "Х"}, format="json").status_code == 400
    r = c.patch(f"{URL}{did}/", {"version": 2, "owner_id": str(pipe.op_a.pk)}, format="json")
    assert str(r.data["owner"]["id"]) == str(pipe.op_a.pk)
    assert AuditLog.objects.filter(action="deal.updated").count() == 2


def test_lose(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    c = api(pipe.sm_a)
    assert c.post(f"{URL}{did}/lose/", {}, format="json").status_code == 400
    r = c.post(f"{URL}{did}/lose/", {"reason": "Дорого"}, format="json")
    assert r.status_code == 200 and r.data["stage"]["is_lost"] and r.data["lost_reason"] == "Дорого"
    assert r.data["closed_at"] is not None
    assert c.post(f"{URL}{did}/lose/", {"reason": "Дорого"}, format="json").status_code == 200  # идемпотентно
    assert c.post(f"{URL}{did}/win/", {}, format="json").status_code == 409
    assert c.patch(f"{URL}{did}/", {"version": 2, "title": "x"}, format="json").status_code == 409
    assert AuditLog.objects.filter(action="deal.lost").count() == 1


def test_win_without_course_activates_customer(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 200 and r.data["stage"]["is_won"] and r.data["student_id"] is None
    cust = Customer.objects.get(pk=pipe.cust.pk)
    assert cust.status == "active" and cust.since is not None
    assert Student.objects.count() == 0


def test_win_creates_student_once(api, pipe):
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    person = Person.objects.create(last_name="Эшов", first_name="Тимур")
    did = _deal(api, pipe.sm_a, pipe, course_id=str(course.pk), student_person_id=str(person.pk)).data["id"]
    c = api(pipe.sm_a)
    r = c.post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["student_id"] is not None and r.data["version"] == 2
    student = Student.objects.get()
    assert (
        student.person_id == person.pk
        and student.branch_id == pipe.a.pk
        and student.source.startswith("crm:D-")
    )
    # повторный вызов ничего не создаёт и ничего не меняет
    r2 = c.post(f"{URL}{did}/win/", {}, format="json")
    assert r2.status_code == 200 and r2.data["version"] == 2 and r2.data["student_id"] == r.data["student_id"]
    assert Student.objects.count() == 1
    assert AuditLog.objects.filter(action="deal.won").count() == 1
    assert AuditLog.objects.filter(action="student.created").count() == 1


def test_win_links_existing_student(api, pipe):
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    person = Person.objects.create(last_name="Эшов", first_name="Тимур")
    existing = Student.objects.create(person=person, branch=pipe.a)
    did = _deal(api, pipe.sm_a, pipe, course_id=str(course.pk), student_person_id=str(person.pk)).data["id"]
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {}, format="json")
    assert r.status_code == 200 and str(r.data["student_id"]) == str(existing.pk)
    assert Student.objects.count() == 1


def test_win_enrolls_into_group(api, pipe):
    grant(pipe.sm_a, "education_manager", pipe.a)
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    other = Course.objects.create(name="Java", base_price=Decimal("1"))
    group = Group.objects.create(course=course, branch=pipe.a, name="PY-1", capacity=1, status="planned")
    wrong = Group.objects.create(course=other, branch=pipe.a, name="JV-1", capacity=1, status="planned")
    person = Person.objects.create(last_name="Эшов", first_name="Тимур")
    did = _deal(
        api, pipe.sm_a, pipe, course_id=str(course.pk), student_person_id=str(person.pk), amount="9000"
    ).data["id"]
    c = api(pipe.sm_a)
    assert c.post(f"{URL}{did}/win/", {"group_id": str(wrong.pk)}, format="json").status_code == 400
    assert Student.objects.count() == 0  # откат целиком
    r = c.post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json")
    assert r.status_code == 200, r.data
    e = Enrollment.objects.get()
    assert e.group_id == group.pk and e.price == Decimal("12000")  # цена курса, не сумма сделки
    assert Student.objects.get().status == "active"
    assert c.post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json").status_code == 200
    assert Enrollment.objects.count() == 1


def test_win_group_full_rolls_back(api, pipe):
    grant(pipe.sm_a, "education_manager", pipe.a)
    course = Course.objects.create(name="Python", base_price=Decimal("12000"))
    group = Group.objects.create(course=course, branch=pipe.a, name="PY-1", capacity=1, status="planned")
    busy = Student.objects.create(
        person=Person.objects.create(last_name="Занят", first_name="Т"), branch=pipe.a
    )
    api(pipe.edu_a).post(
        "/api/v1/enrollments/", {"student_id": str(busy.pk), "group_id": str(group.pk)}, format="json"
    )
    person = Person.objects.create(last_name="Эшов", first_name="Тимур")
    did = _deal(api, pipe.sm_a, pipe, course_id=str(course.pk), student_person_id=str(person.pk)).data["id"]
    r = api(pipe.sm_a).post(f"{URL}{did}/win/", {"group_id": str(group.pk)}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "group_full"
    assert Student.objects.filter(person=person).count() == 0
    assert Deal.objects.get(pk=did).stage.title == "Новая"


def test_win_group_without_course_is_400(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    r = api(pipe.sm_a).post(
        f"{URL}{did}/win/", {"group_id": "00000000-0000-0000-0000-000000000000"}, format="json"
    )
    assert r.status_code == 400


def test_roles_on_win_lose_and_archive(api, pipe):
    did = _deal(api, pipe.sm_a, pipe).data["id"]
    assert api(pipe.op_a).post(f"{URL}{did}/win/", {}, format="json").status_code == 403
    assert api(pipe.op_a).post(f"{URL}{did}/lose/", {"reason": "x"}, format="json").status_code == 403
    assert api(pipe.sm_b).post(f"{URL}{did}/win/", {}, format="json").status_code == 404
    assert api(pipe.sm_a).delete(f"{URL}{did}/").status_code == 403
    assert api(pipe.director).delete(f"{URL}{did}/").status_code == 204
    assert api(pipe.sm_a).get(f"{URL}{did}/").status_code == 404
    won = _deal(api, pipe.sm_a, pipe).data["id"]
    api(pipe.sm_a).post(f"{URL}{won}/win/", {}, format="json")
    assert api(pipe.director).delete(f"{URL}{won}/").status_code == 409


def test_list_filters_totals_and_queries(api, pipe, django_assert_max_num_queries):
    a = _deal(api, pipe.sm_a, pipe, title="Альфа", amount="100").data["id"]
    _deal(api, pipe.sm_a, pipe, title="Бета", amount="200")
    g = _deal(api, pipe.sm_a, pipe, title="Гамма", amount="300").data["id"]
    api(pipe.sm_a).post(f"{URL}{a}/win/", {}, format="json")
    api(pipe.sm_a).post(f"{URL}{g}/lose/", {"reason": "x"}, format="json")
    c = api(pipe.sm_a)
    with django_assert_max_num_queries(9):
        r = c.get(URL)
    assert r.data["count"] == 3 and Decimal(str(r.data["total_amount"])) == Decimal("600")
    assert c.get(URL, {"state": "open"}).data["count"] == 1
    assert c.get(URL, {"state": "won"}).data["count"] == 1
    assert c.get(URL, {"state": "lost"}).data["count"] == 1
    assert c.get(URL, {"search": "D-000002"}).data["count"] == 1
    assert c.get(URL, {"search": "Клиент"}).data["count"] == 3
    assert c.get(URL, {"stage": pipe.stage["Новая"]}).data["count"] == 1
    assert c.get(URL, {"ordering": "-amount"}).data["results"][0]["title"] == "Гамма"
    assert c.get(URL, {"pipeline": "not-a-uuid"}).status_code == 400
    pipeline = c.get(f"/api/v1/pipelines/{pipe.pipe['id']}/").data
    assert pipeline["stats"] == {"deals": 3, "open": 1, "won": 1, "lost": 1, "win_rate": 0.5}


def test_customer_detail_shows_deal_history(api, pipe):
    _deal(api, pipe.sm_a, pipe)
    d = api(pipe.sm_a).get(f"/api/v1/customers/{pipe.cust.pk}/").data
    assert len(d["deals"]) == 1 and d["deals"][0]["number"] == "D-000001"
