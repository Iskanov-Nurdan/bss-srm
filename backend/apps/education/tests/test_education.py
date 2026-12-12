import pytest

from apps.audit.models import AuditLog
from apps.directory.models import Person
from apps.education.models import Enrollment, Student
from apps.organizations.models import Branch, Company, Organization
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Академия")
    a = Branch.objects.create(company=company, name="Бишкек")
    b = Branch.objects.create(company=company, name="Ош")
    world.a, world.b = a, b
    world.mgr_a = make_user("mgr.a@corp.kg", "education_manager", branch=a, company=company)
    world.op_a = make_user("op.a@corp.kg", "operator", branch=a, company=company)
    world.mgr_b = make_user("mgr.b@corp.kg", "education_manager", branch=b, company=company)
    world.nobranch = make_user("mgr.none@corp.kg", "education_manager")
    return world


def _course(api, who, name="Python", price="15000"):
    return api(who).post(
        "/api/v1/courses/", {"name": name, "base_price": price, "duration_hours": 80}, format="json"
    )


def _group(api, who, course_id, branch, name="PY-1", **extra):
    return api(who).post(
        "/api/v1/groups/",
        {"course_id": str(course_id), "branch_id": str(branch.pk), "name": name, "capacity": 2, **extra},
        format="json",
    )


def _student(api, who, branch, last="Токтогулов", phone="0555111222", **extra):
    body = {
        "branch_id": str(branch.pk),
        "person": {
            "last_name": last,
            "first_name": "Азамат",
            "birth_date": "2008-03-04",
            "contacts": [{"kind": "phone", "value": phone}],
        },
        **extra,
    }
    return api(who).post("/api/v1/students/", body, format="json")


def _setup(api, edu):
    course = _course(api, edu.mgr_a).data["id"]
    group = _group(api, edu.mgr_a, course, edu.a).data["id"]
    return course, group


# ------------------------------------------------------------------ студенты
def test_create_student_and_branch_scope(api, edu):
    res = _student(api, edu.op_a, edu.a)
    assert res.status_code == 201, res.data
    sid = res.data["id"]
    assert res.data["status"] == "applicant" and res.data["person"]["contacts"][0]["kind"] == "phone"
    assert res.data["history"][0]["to_status"] == "applicant"
    # свой филиал виден, чужой - нет (404), список чужого филиала пуст
    assert api(edu.mgr_a).get(f"/api/v1/students/{sid}/").status_code == 200
    assert api(edu.mgr_b).get(f"/api/v1/students/{sid}/").status_code == 404
    assert api(edu.mgr_b).get("/api/v1/students/").data["count"] == 0
    assert api(edu.director).get("/api/v1/students/").data["count"] == 1
    # регистрация в чужом филиале запрещена, а у сотрудника без филиала - тем более
    assert _student(api, edu.op_a, edu.b, last="Другой", phone="0700000001").status_code == 403
    assert api(edu.nobranch).get("/api/v1/students/").data["count"] == 0
    assert _student(api, edu.nobranch, edu.a, last="Третий", phone="0700000002").status_code == 403
    assert AuditLog.objects.filter(action="student.created").count() == 1


def test_student_permissions_by_role(api, edu):
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    for who in (edu.emp_it, edu.head_it, edu.observer):
        assert api(who).get("/api/v1/students/").status_code == 403
    assert api(edu.deputy).get("/api/v1/students/").status_code == 200
    assert api(edu.deputy).patch(f"/api/v1/students/{sid}/", {"note": "x"}, format="json").status_code == 403
    assert api(edu.op_a).delete(f"/api/v1/students/{sid}/").status_code == 403  # оператор не архивирует
    assert api().get("/api/v1/students/").status_code == 401


def test_student_duplicates(api, edu):
    first = _student(api, edu.mgr_a, edu.a).data
    again = _student(api, edu.mgr_a, edu.a, last="Иное", phone="0555111222")
    assert again.status_code == 409 and again.data["error"]["code"] == "possible_duplicate"
    # то же лицо второй раз студентом не станет, даже с force
    by_id = api(edu.mgr_a).post(
        "/api/v1/students/", {"branch_id": str(edu.a.pk), "person_id": first["person_id"]}, format="json"
    )
    assert by_id.status_code == 409 and by_id.data["error"]["code"] == "person_already_student"
    forced = _student(api, edu.mgr_a, edu.a, last="Иное", phone="0555111222", force=True)
    assert forced.status_code == 201 and Student.objects.count() == 2
    # существующий человек (например, сотрудник) может стать студентом
    emp = api(edu.mgr_a).post(
        "/api/v1/students/",
        {"branch_id": str(edu.a.pk), "person_id": str(edu.emp_it.person_id)},
        format="json",
    )
    assert emp.status_code == 201
    assert (
        api(edu.mgr_a).post("/api/v1/students/", {"branch_id": str(edu.a.pk)}, format="json").status_code
        == 400
    )


def test_student_search_and_filters(api, edu):
    _student(api, edu.mgr_a, edu.a, last="Асанов", phone="0555000111")
    _student(api, edu.mgr_a, edu.a, last="Бекова", phone="0700222333", birth_date=None)
    c = api(edu.mgr_a)
    assert c.get("/api/v1/students/", {"search": "асан"}).data["count"] == 1
    assert c.get("/api/v1/students/", {"search": "0700222333"}).data["count"] == 1
    assert c.get("/api/v1/students/", {"status": "active"}).data["count"] == 0
    assert c.get("/api/v1/students/", {"branch": "не-uuid"}).status_code == 400
    assert (
        c.get("/api/v1/students/", {"ordering": "name"}).data["results"][0]["full_name"].startswith("Асанов")
    )


def test_student_transitions(api, edu):
    course, group = _setup(api, edu)
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    url = f"/api/v1/students/{sid}/transition/"
    c = api(edu.mgr_a)
    bad = c.post(url, {"status": "graduated"}, format="json")
    assert bad.status_code == 409 and bad.data["error"]["code"] == "invalid_transition"
    enr = c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json")
    assert enr.status_code == 201
    assert c.get(f"/api/v1/students/{sid}/").data["status"] == "active"  # зачисление активировало абитуриента
    assert c.post(url, {"status": "paused"}, format="json").data["status"] == "paused"
    assert c.post(url, {"status": "active"}, format="json").status_code == 200
    done = c.post(url, {"status": "graduated", "reason": "выпуск"}, format="json")
    assert done.status_code == 200 and done.data["enrollments"][0]["status"] == "completed"
    assert done.data["enrollments"][0]["end_date"] is not None
    assert [h["to_status"] for h in done.data["history"]] == [
        "applicant",
        "active",
        "paused",
        "active",
        "graduated",
    ]
    assert c.post(url, {"status": "archived"}, format="json").status_code == 200
    assert c.post(url, {"status": "active"}, format="json").status_code == 409
    assert api(edu.mgr_b).post(url, {"status": "active"}, format="json").status_code == 404


def test_archive_student(api, edu):
    course, group = _setup(api, edu)
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    c = api(edu.mgr_a)
    enr = c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json").data
    assert c.delete(f"/api/v1/students/{sid}/").status_code == 409
    assert (
        c.post(f"/api/v1/enrollments/{enr['id']}/close/", {"status": "dropped"}, format="json").status_code
        == 200
    )
    assert c.delete(f"/api/v1/students/{sid}/").status_code == 204
    assert c.get(f"/api/v1/students/{sid}/").status_code == 404
    # лицо студента теперь связано с архивной записью: справочник не даст его удалить
    pid = Student.all_objects.get(pk=sid).person_id
    assert api(edu.director).delete(f"/api/v1/persons/{pid}/").status_code == 409


def test_move_student_between_branches(api, edu):
    course, group = _setup(api, edu)
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    c = api(edu.director)
    assert (
        c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json").status_code
        == 201
    )
    assert c.patch(f"/api/v1/students/{sid}/", {"branch_id": str(edu.b.pk)}, format="json").status_code == 409
    assert (
        c.patch(f"/api/v1/students/{sid}/", {"note": "связаться вечером"}, format="json").status_code == 200
    )


# ------------------------------------------------------------------ курсы
def test_courses(api, edu):
    created = _course(api, edu.mgr_a)
    assert created.status_code == 201 and str(created.data["base_price"]) == "15000.00"
    cid = created.data["id"]
    assert _course(api, edu.mgr_a, name="python").status_code == 409  # название без учёта регистра
    assert _course(api, edu.mgr_a, name="Java", price="-1").status_code == 400
    assert _course(api, edu.op_a, name="Go").status_code == 403  # оператор каталог не ведёт
    assert api(edu.op_a).get("/api/v1/courses/").data["count"] == 1
    assert (
        api(edu.mgr_a).patch(f"/api/v1/courses/{cid}/", {"base_price": "17000"}, format="json").status_code
        == 200
    )
    group = _group(api, edu.mgr_a, cid, edu.a)
    assert group.status_code == 201
    assert api(edu.mgr_a).delete(f"/api/v1/courses/{cid}/").status_code == 409
    assert api(edu.emp_it).get("/api/v1/courses/").status_code == 403


# ------------------------------------------------------------------ группы
def test_groups_scope_and_validation(api, edu):
    course = _course(api, edu.mgr_a).data["id"]
    assert _group(api, edu.mgr_a, course, edu.b).status_code == 403  # чужой филиал
    ok = _group(api, edu.mgr_a, course, edu.a)
    assert ok.status_code == 201 and ok.data["free"] == 2 and ok.data["taken"] == 0
    assert _group(api, edu.mgr_a, course, edu.a).status_code == 409  # то же имя в филиале
    assert _group(api, edu.mgr_b, course, edu.b).status_code == 201  # то же имя в другом филиале можно
    bad = _group(api, edu.mgr_a, course, edu.a, name="PY-2", start_date="2026-05-01", end_date="2026-04-01")
    assert bad.status_code == 400 and "end_date" in bad.data["error"]["details"]
    assert api(edu.mgr_b).get(f"/api/v1/groups/{ok.data['id']}/").status_code == 404
    assert api(edu.mgr_a).get("/api/v1/groups/").data["count"] == 1
    assert api(edu.director).get("/api/v1/groups/").data["count"] == 2
    assert api(edu.op_a).post("/api/v1/groups/", {}, format="json").status_code == 403


def test_group_lifecycle(api, edu):
    course, group = _setup(api, edu)
    c = api(edu.mgr_a)
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    enr = c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json")
    assert enr.status_code == 201
    assert c.patch(f"/api/v1/groups/{group}/", {"capacity": 1}, format="json").status_code == 200
    s2 = _student(api, edu.mgr_a, edu.a, last="Второй", phone="0700000005").data["id"]
    full = c.post("/api/v1/enrollments/", {"student_id": s2, "group_id": group}, format="json")
    assert full.status_code == 409 and full.data["error"]["code"] == "group_full"
    assert c.patch(f"/api/v1/groups/{group}/", {"capacity": 0}, format="json").status_code == 400
    url = f"/api/v1/groups/{group}/transition/"
    assert c.post(url, {"status": "finished"}, format="json").status_code == 409  # сначала запуск
    assert c.post(url, {"status": "cancelled"}, format="json").status_code == 409  # есть студенты
    assert c.post(url, {"status": "active"}, format="json").data["status"] == "active"
    assert c.delete(f"/api/v1/groups/{group}/").status_code == 409
    done = c.post(url, {"status": "finished"}, format="json")
    assert done.status_code == 200
    assert Enrollment.objects.get(pk=enr.data["id"]).status == "completed"
    assert c.patch(f"/api/v1/groups/{group}/", {"name": "новое"}, format="json").status_code == 409
    assert (
        c.post("/api/v1/enrollments/", {"student_id": s2, "group_id": group}, format="json").status_code
        == 409
    )


# ------------------------------------------------------------------ зачисления
def test_enrollment_rules(api, edu):
    course, group = _setup(api, edu)
    c = api(edu.op_a)
    sid = _student(api, edu.op_a, edu.a).data["id"]
    first = c.post(
        "/api/v1/enrollments/", {"student_id": sid, "group_id": group, "price": "9000"}, format="json"
    )
    assert first.status_code == 201 and str(first.data["price"]) == "9000.00"
    again = c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json")
    assert again.status_code == 409 and again.data["error"]["code"] == "already_enrolled"
    # цена по умолчанию - из курса
    s2 = _student(api, edu.op_a, edu.a, last="Другой", phone="0700000006").data["id"]
    default = c.post("/api/v1/enrollments/", {"student_id": s2, "group_id": group}, format="json")
    assert str(default.data["price"]) == "15000.00"
    # филиал Б не видит ни группу, ни студента: 404, а не 403
    assert (
        api(edu.mgr_b)
        .post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json")
        .status_code
        == 404
    )
    # директор зачисляет студента филиала А в группу филиала Б: разные филиалы
    gb = _group(api, edu.mgr_b, course, edu.b, name="B-1").data["id"]
    cross = api(edu.director).post("/api/v1/enrollments/", {"student_id": sid, "group_id": gb}, format="json")
    assert cross.status_code == 400
    listing = c.get("/api/v1/enrollments/", {"group": group})
    assert listing.data["count"] == 2
    assert len(c.get(f"/api/v1/groups/{group}/students/").data) == 2
    assert api(edu.mgr_b).get("/api/v1/enrollments/").data["count"] == 0


def test_close_enrollment_and_reenroll(api, edu):
    course, group = _setup(api, edu)
    c = api(edu.mgr_a)
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    eid = c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json").data["id"]
    assert c.post(f"/api/v1/enrollments/{eid}/close/", {"status": "bogus"}, format="json").status_code == 400
    assert (
        c.post(f"/api/v1/enrollments/{eid}/close/", {"status": "dropped"}, format="json").status_code == 200
    )
    assert (
        c.post(f"/api/v1/enrollments/{eid}/close/", {"status": "dropped"}, format="json").status_code == 409
    )
    assert (
        api(edu.mgr_b)
        .post(f"/api/v1/enrollments/{eid}/close/", {"status": "dropped"}, format="json")
        .status_code
        == 404
    )
    # после закрытия можно зачислить снова
    assert (
        c.post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json").status_code
        == 201
    )
    assert (
        api(edu.deputy)
        .post(f"/api/v1/enrollments/{eid}/close/", {"status": "dropped"}, format="json")
        .status_code
        == 403
    )


def test_list_query_counts(api, edu, django_assert_max_num_queries):
    course, group = _setup(api, edu)
    for i in range(6):
        sid = _student(api, edu.mgr_a, edu.a, last=f"Студент{i}", phone=f"07000001{i}0").data["id"]
        if i < 2:
            api(edu.mgr_a).post("/api/v1/enrollments/", {"student_id": sid, "group_id": group}, format="json")
    c = api(edu.mgr_a)
    with django_assert_max_num_queries(14):
        assert c.get("/api/v1/students/").data["count"] == 6
    with django_assert_max_num_queries(12):
        assert c.get("/api/v1/groups/").data["count"] == 1
    with django_assert_max_num_queries(12):
        assert c.get("/api/v1/enrollments/").data["count"] == 2


def test_person_merge_keeps_student_link(api, edu):
    sid = _student(api, edu.mgr_a, edu.a).data["id"]
    src = Student.objects.get(pk=sid).person_id
    target = Person.objects.create(last_name="Токтогулов", first_name="Азамат")
    res = api(edu.director).post(
        f"/api/v1/persons/{src}/merge/", {"target_id": str(target.pk)}, format="json"
    )
    assert res.status_code == 200
    assert Student.objects.get(pk=sid).person_id == target.pk
