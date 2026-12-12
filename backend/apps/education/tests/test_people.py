import datetime as dt

import pytest

from apps.audit.models import AuditLog
from apps.education.models import Guardian, GuardianLink, Lesson, Room, Teacher
from apps.education.tests.helpers import build_edu, hours_ago, lesson_body, make_student
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    return build_edu(world)


def _person(last="Иманов", phone="0555123456"):
    return {
        "last_name": last,
        "first_name": "Нурлан",
        "birth_date": "1985-05-05",
        "contacts": [{"kind": "phone", "value": phone}],
    }


# ------------------------------------------------------------------ преподаватели
def test_teacher_crud_and_roles(api, edu):
    c = api(edu.mgr_a)
    res = c.post(
        "/api/v1/teachers/",
        {"person": _person(), "kind": "contractor", "qualification": "Python, 8 лет"},
        format="json",
    )
    assert res.status_code == 201, res.data
    tid = res.data["id"]
    assert res.data["held_lessons"] == 0 and res.data["person"]["contacts"][0]["kind"] == "phone"
    assert (
        c.patch(f"/api/v1/teachers/{tid}/", {"qualification": "Python, Go"}, format="json").status_code == 200
    )
    # один человек - один преподаватель
    again = c.post("/api/v1/teachers/", {"person_id": res.data["person_id"]}, format="json")
    assert again.status_code == 409 and again.data["error"]["code"] == "person_already_teacher"
    # роли без права
    assert api(edu.op_a).get("/api/v1/teachers/").status_code == 403
    assert api(edu.emp_it).get("/api/v1/teachers/").status_code == 403
    assert (
        api(edu.op_a)
        .post("/api/v1/teachers/", {"person": _person("Другой", "0700000001")}, format="json")
        .status_code
        == 403
    )
    assert api(edu.deputy).get("/api/v1/teachers/").status_code == 200
    assert (
        api(edu.deputy).patch(f"/api/v1/teachers/{tid}/", {"is_active": False}, format="json").status_code
        == 403
    )
    assert api().get("/api/v1/teachers/").status_code == 401
    assert c.delete(f"/api/v1/teachers/{tid}/").status_code == 204
    assert c.get(f"/api/v1/teachers/{tid}/").status_code == 404
    assert (
        AuditLog.objects.filter(action__in=["teacher.created", "teacher.updated", "teacher.archived"]).count()
        == 3
    )


def test_contractor_account_must_be_teacher_role(api, edu):
    c = api(edu.mgr_a)
    clerk = make_user("clerk@corp.kg", "employee", edu.it)
    bad = c.post("/api/v1/teachers/", {"employee_id": str(clerk.pk), "kind": "contractor"}, format="json")
    assert bad.status_code == 400 and "employee_id" in bad.data["error"]["details"]
    ok = c.post("/api/v1/teachers/", {"employee_id": str(clerk.pk), "kind": "staff"}, format="json")
    assert ok.status_code == 201 and str(ok.data["person_id"]) == str(clerk.person_id)
    dup = c.post("/api/v1/teachers/", {"employee_id": str(clerk.pk), "kind": "staff"}, format="json")
    assert dup.status_code == 409
    assert c.post("/api/v1/teachers/", {"employee_id": str(edu.t1_user.pk)}, format="json").status_code == 409
    # учётка другого человека
    other = c.post(
        "/api/v1/teachers/",
        {"person": _person("Чужой", "0700111222"), "employee_id": str(edu.emp_it2.pk)},
        format="json",
    )
    assert other.status_code == 400


def test_teacher_sees_and_edits_only_self(api, edu):
    c = api(edu.t1_user)
    listing = c.get("/api/v1/teachers/").data
    assert listing["count"] == 1 and str(listing["results"][0]["id"]) == str(edu.t1.pk)
    assert c.get(f"/api/v1/teachers/{edu.t2.pk}/").status_code == 404
    assert (
        c.patch(f"/api/v1/teachers/{edu.t1.pk}/", {"qualification": "Senior"}, format="json").status_code
        == 200
    )
    assert c.patch(f"/api/v1/teachers/{edu.t1.pk}/", {"kind": "contractor"}, format="json").status_code == 403
    assert c.patch(f"/api/v1/teachers/{edu.t2.pk}/", {"qualification": "x"}, format="json").status_code == 404
    assert c.post("/api/v1/teachers/", {"person": _person()}, format="json").status_code == 403
    assert c.delete(f"/api/v1/teachers/{edu.t1.pk}/").status_code == 403


def test_teacher_workload_from_held_lessons_and_free_search(api, edu):
    held = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=hours_ago(30), ends_at=hours_ago(28), status="held"
    )
    Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=hours_ago(20), ends_at=hours_ago(19)
    )  # planned
    c = api(edu.mgr_a)
    row = next(r for r in c.get("/api/v1/teachers/").data["results"] if str(r["id"]) == str(edu.t1.pk))
    assert row["held_lessons"] == 1 and row["held_hours"] == 2.0
    start, end = hours_ago(29).isoformat(), hours_ago(28.5).isoformat()
    free = c.get("/api/v1/teachers/", {"free_from": start, "free_to": end}).data["results"]
    assert [str(r["id"]) for r in free] == [str(edu.t2.pk)]  # t1 занят
    assert held.pk
    assert c.get("/api/v1/teachers/", {"free_from": "вчера", "free_to": "завтра"}).status_code == 400


def test_archive_teacher_blocked_by_schedule(api, edu):
    api(edu.mgr_a).post(
        "/api/v1/lesson-schedules/",
        {
            "group_id": str(edu.g1.pk),
            "weekday": 1,
            "start_time": "18:00",
            "end_time": "19:30",
            "teacher_id": str(edu.t1.pk),
            "valid_from": "2027-03-01",
        },
        format="json",
    )
    assert api(edu.mgr_a).delete(f"/api/v1/teachers/{edu.t1.pk}/").status_code == 409


# ------------------------------------------------------------------ представители
def _guardian(c, last="Орозова", phone="0555777888"):
    return c.post("/api/v1/guardians/", {"person": _person(last, phone)}, format="json")


def test_guardian_links_primary_and_scope(api, edu):
    student, _ = make_student(edu.a)
    other_branch_student, _ = make_student(edu.b)
    c = api(edu.op_a)
    g1 = _guardian(c)
    assert g1.status_code == 201, g1.data
    g2 = _guardian(c, "Орозов", "0700999888")
    body = {
        "guardian_id": g1.data["id"],
        "student_id": str(student.pk),
        "relation": "mother",
        "can_pay": True,
    }
    link1 = c.post("/api/v1/guardian-links/", body, format="json")
    assert link1.status_code == 201 and link1.data["is_primary"] is True  # первый - основной
    link2 = c.post(
        "/api/v1/guardian-links/",
        {
            "guardian_id": g2.data["id"],
            "student_id": str(student.pk),
            "relation": "father",
            "is_primary": True,
        },
        format="json",
    )
    assert link2.status_code == 201 and link2.data["is_primary"] is True
    assert (
        c.get(f"/api/v1/guardian-links/{link1.data['id']}/").data["is_primary"] is False
    )  # основным стал отец
    assert GuardianLink.objects.filter(student=student, is_primary=True).count() == 1
    dup = c.post("/api/v1/guardian-links/", body, format="json")
    assert dup.status_code == 409 and dup.data["error"]["code"] == "link_exists"
    # студент чужого филиала невидим
    assert (
        c.post(
            "/api/v1/guardian-links/",
            {"guardian_id": g1.data["id"], "student_id": str(other_branch_student.pk)},
            format="json",
        ).status_code
        == 404
    )
    # представитель виден только своему филиалу
    assert api(edu.mgr_a).get(f"/api/v1/guardians/{g1.data['id']}/").status_code == 200
    assert api(edu.mgr_b).get(f"/api/v1/guardians/{g1.data['id']}/").status_code == 404
    assert api(edu.mgr_b).get("/api/v1/guardians/").data["count"] == 0
    assert api(edu.mgr_a).get("/api/v1/guardians/", {"student": str(student.pk)}).data["count"] == 2
    detail = api(edu.mgr_a).get(f"/api/v1/guardians/{g1.data['id']}/").data
    assert detail["students"][0]["full_name"].startswith(student.person.last_name)
    assert (
        api(edu.mgr_a)
        .patch(f"/api/v1/guardian-links/{link1.data['id']}/", {"can_view_grades": False}, format="json")
        .data["can_view_grades"]
        is False
    )


def test_guardian_roles_revoke_and_archive(api, edu):
    student, _ = make_student(edu.a)
    c = api(edu.mgr_a)
    gid = _guardian(c).data["id"]
    link = c.post(
        "/api/v1/guardian-links/", {"guardian_id": gid, "student_id": str(student.pk)}, format="json"
    ).data
    assert c.delete(f"/api/v1/guardians/{gid}/").status_code == 409  # есть связь
    # оператор связи не отзывает; куратор не пишет
    assert api(edu.op_a).delete(f"/api/v1/guardian-links/{link['id']}/").status_code == 403
    assert (
        api(edu.cur_user)
        .post("/api/v1/guardians/", {"person": _person("Ж", "0700555444")}, format="json")
        .status_code
        == 403
    )
    assert api(edu.emp_it).get("/api/v1/guardians/").status_code == 403
    assert c.delete(f"/api/v1/guardian-links/{link['id']}/").status_code == 204
    assert c.get("/api/v1/guardian-links/").data["count"] == 0  # доступ закрыт сразу
    assert GuardianLink.all_objects.get(pk=link["id"]).revoked_at is not None
    assert c.delete(f"/api/v1/guardians/{gid}/").status_code == 204
    assert Guardian.all_objects.get(pk=gid).is_deleted
    assert AuditLog.objects.filter(action="guardian_link.revoked").count() == 1


def test_curator_sees_guardians_of_own_groups_only(api, edu):
    s_own, _ = make_student(edu.a, edu.g1)
    s_other, _ = make_student(edu.a, edu.g2)
    c = api(edu.mgr_a)
    own = _guardian(c).data["id"]
    other = _guardian(c, "Другая", "0700000999").data["id"]
    c.post("/api/v1/guardian-links/", {"guardian_id": own, "student_id": str(s_own.pk)}, format="json")
    c.post("/api/v1/guardian-links/", {"guardian_id": other, "student_id": str(s_other.pk)}, format="json")
    cur = api(edu.cur_user)
    assert [str(g["id"]) for g in cur.get("/api/v1/guardians/").data["results"]] == [str(own)]
    assert cur.get(f"/api/v1/guardians/{other}/").status_code == 404
    assert [str(x["id"]) for x in cur.get("/api/v1/students/").data["results"]] == [str(s_own.pk)]


# ------------------------------------------------------------------ аудитории
def test_rooms_crud_scope_and_free_search(api, edu):
    c = api(edu.op_a)
    res = c.post(
        "/api/v1/rooms/",
        {"branch_id": str(edu.a.pk), "name": "Ауд. 101", "capacity": 20, "equipment": ["проектор"]},
        format="json",
    )
    assert res.status_code == 201, res.data
    rid = res.data["id"]
    assert (
        c.post("/api/v1/rooms/", {"branch_id": str(edu.a.pk), "name": "ауд. 101"}, format="json").status_code
        == 409
    )
    assert (
        c.post("/api/v1/rooms/", {"branch_id": str(edu.b.pk), "name": "Чужая"}, format="json").status_code
        == 403
    )
    assert (
        c.post(
            "/api/v1/rooms/", {"branch_id": str(edu.a.pk), "name": "Нет", "capacity": 0}, format="json"
        ).status_code
        == 400
    )
    assert api(edu.mgr_b).get(f"/api/v1/rooms/{rid}/").status_code == 404
    assert api(edu.mgr_b).get("/api/v1/rooms/").data["count"] == 0
    assert api(edu.t1_user).get("/api/v1/rooms/").data["count"] == 1  # преподаватель видит аудитории филиала
    assert api(edu.t1_user).patch(f"/api/v1/rooms/{rid}/", {"capacity": 5}, format="json").status_code == 403
    assert c.patch(f"/api/v1/rooms/{rid}/", {"capacity": 25}, format="json").data["capacity"] == 25
    assert c.get("/api/v1/rooms/", {"capacity_min": 30}).data["count"] == 0
    room = Room.objects.get(pk=rid)
    Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, room=room, starts_at=hours_ago(10), ends_at=hours_ago(9)
    )
    busy = {"free_from": hours_ago(9.5).isoformat(), "free_to": hours_ago(9.2).isoformat()}
    assert c.get("/api/v1/rooms/", busy).data["count"] == 0
    free = {"free_from": hours_ago(8).isoformat(), "free_to": hours_ago(7).isoformat()}
    assert c.get("/api/v1/rooms/", free).data["count"] == 1
    assert api(edu.mgr_a).delete(f"/api/v1/rooms/{rid}/").status_code == 204
    assert Teacher.objects.count() == 2 and dt.date.today()
    assert lesson_body  # импорт используется в других файлах
