import pytest

from apps.audit.models import AuditLog
from apps.education.models import Course, Enrollment, Group
from apps.education.tests.helpers import build_edu, make_student

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    build_edu(world)
    world.js = Course.objects.create(name="JavaScript", base_price=1)
    world.sql = Course.objects.create(name="SQL", base_price=1)
    return world


def _program(c, edu, **extra):
    body = {
        "name": "Fullstack",
        "completion_rules": "Пройти все обязательные курсы",
        "courses": [
            {"course_id": str(edu.course.pk)},
            {"course_id": str(edu.js.pk)},
            {"course_id": str(edu.sql.pk), "is_required": False},
        ],
        **extra,
    }
    return c.post("/api/v1/programs/", body, format="json")


def test_program_crud_roles_and_validation(api, edu):
    c = api(edu.mgr_a)
    res = _program(c, edu)
    assert res.status_code == 201, res.data
    pid = res.data["id"]
    assert [x["course"]["name"] for x in res.data["courses"]] == ["Python", "JavaScript", "SQL"]
    assert res.data["courses"][2]["is_required"] is False
    assert _program(c, edu, name="fullstack").status_code == 409
    assert (
        _program(c, edu, name="Дубль курса", courses=[{"course_id": str(edu.js.pk)}] * 2).status_code == 400
    )
    bad_course = _program(
        c, edu, name="Нет курса", courses=[{"course_id": "00000000-0000-0000-0000-000000000000"}]
    )
    assert bad_course.status_code == 400 and "courses.0.course_id" in bad_course.data["error"]["details"]
    # роли: просмотр для оператора и преподавателя, запись - менеджер
    for viewer in (edu.op_a, edu.t1_user, edu.deputy, edu.mgr_b):
        assert api(viewer).get(f"/api/v1/programs/{pid}/").status_code == 200
    for writer in (edu.op_a, edu.t1_user, edu.cur_user):
        assert api(writer).patch(f"/api/v1/programs/{pid}/", {"name": "X"}, format="json").status_code == 403
    assert api(edu.t1_user).post("/api/v1/programs/", {"name": "Y"}, format="json").status_code == 403
    assert api(edu.emp_it).get("/api/v1/programs/").status_code == 403
    assert api(edu.cur_user).get("/api/v1/programs/").status_code == 403
    patched = c.patch(f"/api/v1/programs/{pid}/", {"courses": [{"course_id": str(edu.js.pk)}]}, format="json")
    assert patched.status_code == 200 and len(patched.data["courses"]) == 1
    assert c.get("/api/v1/programs/", {"search": "full"}).data["count"] == 1
    assert c.delete(f"/api/v1/programs/{pid}/").status_code == 204
    assert c.get(f"/api/v1/programs/{pid}/").status_code == 404
    assert AuditLog.objects.filter(action__startswith="program.").count() == 3


def test_group_program_binding_deactivation_and_archive(api, edu):
    c = api(edu.mgr_a)
    pid = _program(c, edu).data["id"]
    other = _program(c, edu, name="Только SQL", courses=[{"course_id": str(edu.sql.pk)}]).data["id"]
    gid = str(edu.g1.pk)
    assert (
        c.patch(f"/api/v1/groups/{gid}/", {"program_id": other}, format="json").status_code == 400
    )  # курс не входит
    assert c.patch(f"/api/v1/groups/{gid}/", {"program_id": pid}, format="json").data["program_id"] == pid
    # деактивация не затрагивает идущие группы
    assert c.patch(f"/api/v1/programs/{pid}/", {"is_active": False}, format="json").status_code == 200
    assert str(c.get(f"/api/v1/groups/{gid}/").data["program_id"]) == str(pid)
    assert (
        c.patch(f"/api/v1/groups/{edu.g2.pk}/", {"program_id": pid}, format="json").status_code == 400
    )  # неактивная
    assert c.delete(f"/api/v1/programs/{pid}/").status_code == 409  # есть группа в наборе
    assert c.get(f"/api/v1/programs/{pid}/").data["open_groups"] == 1
    Group.objects.filter(pk=edu.g1.pk).update(status="finished")
    assert c.delete(f"/api/v1/programs/{pid}/").status_code == 204
    assert c.patch(f"/api/v1/groups/{gid}/", {"program_id": None}, format="json").status_code in (200, 409)


def test_student_progress(api, edu):
    c = api(edu.mgr_a)
    pid = _program(c, edu).data["id"]
    student, enrollment = make_student(edu.a, edu.g1)
    url = f"/api/v1/programs/{pid}/progress/"
    res = c.get(url, {"student": str(student.pk)}).data
    assert [i["state"] for i in res["items"]] == ["in_progress", "not_started", "not_started"]
    assert res["completed"] is False and res["required_total"] == 2
    Enrollment.objects.filter(pk=enrollment.pk).update(status="completed")
    g_js = Group.objects.create(course=edu.js, branch=edu.a, name="JS-1")
    Enrollment.objects.create(
        student=student, group=g_js, start_date="2024-01-01", price=0, status="completed"
    )
    done = c.get(url, {"student": str(student.pk)}).data
    assert done["completed"] is True and done["required_completed"] == 2
    assert c.get(url).status_code == 400
    other, _ = make_student(edu.b)
    assert c.get(url, {"student": str(other.pk)}).status_code == 404  # студент чужого филиала
    assert api(edu.t2_user).get(url, {"student": str(student.pk)}).status_code == 404  # не его группа
