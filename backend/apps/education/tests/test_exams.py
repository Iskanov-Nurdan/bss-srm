from decimal import Decimal

import pytest

from apps.audit.models import AuditLog
from apps.education.models import Lesson, LessonAttendance
from apps.education.tests.helpers import build_edu, hours_ago, make_student

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    build_edu(world)
    world.e1 = make_student(world.a, world.g1)[1]
    world.e2 = make_student(world.a, world.g1)[1]
    Lesson.objects.create(group=world.g1, teacher=world.t1, starts_at=hours_ago(900), ends_at=hours_ago(899))
    return world


def _mk(c, group, title="Срез", weight="40", max_score="100", **extra):
    return c.post(
        "/api/v1/assessments/",
        {"group_id": str(group.pk), "title": title, "weight": weight, "max_score": max_score, **extra},
        format="json",
    )


def _advance(c, aid, publish=True):
    for status in ("held", "grading"):
        assert (
            c.post(f"/api/v1/assessments/{aid}/transition/", {"status": status}, format="json").status_code
            == 200
        )
    if publish:
        assert c.post(f"/api/v1/assessments/{aid}/publish/").status_code == 200


def _grade(c, aid, enrollment, score, **extra):
    return c.put(
        f"/api/v1/assessments/{aid}/grades/",
        {"grades": [{"enrollment_id": str(enrollment.pk), "score": score, **extra}]},
        format="json",
    )


def _attend(edu, enrollment, statuses):
    """Отметки по четырём общим занятиям группы (создаются при первом вызове)."""
    lessons = list(Lesson.objects.filter(group=edu.g1).order_by("starts_at"))
    for i in range(len(lessons), len(statuses)):
        lessons.append(
            Lesson.objects.create(
                group=edu.g1, teacher=edu.t1, starts_at=hours_ago(800 - 3 * i), ends_at=hours_ago(799 - 3 * i)
            )
        )
    for lesson, st in zip(lessons, statuses):
        LessonAttendance.objects.create(
            lesson=lesson, enrollment=enrollment, status=st, marked_by=edu.mgr_a, marked_at=hours_ago(1)
        )


# ------------------------------------------------------------------ EDU-12
def test_assessment_permissions_and_weights(api, edu):
    t = api(edu.t1_user)
    assert _mk(t, edu.g1, weight="60").status_code == 201
    over = _mk(t, edu.g1, "Ещё", weight="50")
    assert over.status_code == 409 and over.data["error"]["code"] == "weight_sum_exceeded"
    assert over.data["error"]["details"]["used"] == "60.000"
    assert _mk(t, edu.g1, "Ещё", weight="40").status_code == 201
    assert _mk(t, edu.g1, "Лишний", weight="0.001").status_code == 409  # ровно 100% занято
    assert _mk(t, edu.g1, "Вес", weight="101").status_code == 400
    # смена веса тоже проверяется
    first = t.get("/api/v1/assessments/").data["results"][-1]
    assert t.patch(f"/api/v1/assessments/{first['id']}/", {"weight": "70"}, format="json").status_code == 409
    assert t.patch(f"/api/v1/assessments/{first['id']}/", {"weight": "55"}, format="json").status_code == 200
    # роли
    assert _mk(api(edu.cur_user), edu.g1, weight="0").status_code == 403
    assert api(edu.cur_user).get("/api/v1/assessments/").status_code == 200
    assert api(edu.op_a).get("/api/v1/assessments/").status_code == 403
    assert _mk(api(edu.t2_user), edu.g1, weight="0").status_code == 404
    assert t.delete(f"/api/v1/assessments/{first['id']}/").status_code == 403  # архив - менеджер
    assert api(edu.mgr_a).delete(f"/api/v1/assessments/{first['id']}/").status_code == 204
    assert _mk(t, edu.g1, "Взамен", weight="55").status_code == 201


def test_status_machine(api, edu):
    c = api(edu.t1_user)
    aid = _mk(c, edu.g1).data["id"]
    bad = c.post(f"/api/v1/assessments/{aid}/transition/", {"status": "grading"}, format="json")
    assert bad.status_code == 409 and bad.data["error"]["details"]["allowed"] == ["held"]
    assert (
        c.post(f"/api/v1/assessments/{aid}/transition/", {"status": "published"}, format="json").status_code
        == 400
    )
    assert c.post(f"/api/v1/assessments/{aid}/publish/").status_code == 409
    _advance(c, aid)
    assert (
        c.post(f"/api/v1/assessments/{aid}/transition/", {"status": "held"}, format="json").status_code == 409
    )
    assert AuditLog.objects.filter(action="assessment.status_changed").count() == 2


def test_final_grade_is_computed_by_server_from_weights(api, edu):
    c = api(edu.t1_user)
    a = _mk(c, edu.g1, "A", weight="40", max_score="100").data["id"]
    b = _mk(c, edu.g1, "B", weight="60", max_score="50").data["id"]
    draft = _mk(c, edu.g1, "Черновик", weight="0", max_score="10").data["id"]
    _grade(c, a, edu.e1, "80")
    _grade(c, b, edu.e1, "25")
    _grade(c, b, edu.e2, "50")
    _grade(c, draft, edu.e1, "10")
    url = f"/api/v1/groups/{edu.g1.pk}/final-grades/"
    nothing = c.get(url).data
    assert nothing["published_weights"] == 0 and nothing["students"][0]["final_percent"] is None
    _advance(c, a)
    part = c.get(url).data
    assert part["weights_complete"] is False and Decimal(str(part["published_weights"])) == 40
    _advance(c, b)
    _advance(c, draft)
    res = c.get(url).data
    final = {str(s["enrollment_id"]): Decimal(str(s["final_percent"])) for s in res["students"]}
    assert final[str(edu.e1.pk)] == Decimal("62.00")  # (80*40 + 50*60) / 100
    assert final[str(edu.e2.pk)] == Decimal("60.00")  # пропущенная A = 0
    assert res["weights_complete"] is True and Decimal(str(res["weights_total"])) == 100
    assert api(edu.t2_user).get(url).status_code == 404
    assert api(edu.op_a).get(url).status_code == 403


# ------------------------------------------------------------------ EDU-14
def test_exam_admission_override_and_retake(api, edu):
    mgr = api(edu.mgr_a)
    assert (
        mgr.patch(
            f"/api/v1/courses/{edu.course.pk}/", {"min_attendance_percent": 70}, format="json"
        ).status_code
        == 200
    )
    _attend(edu, edu.e1, ["present", "late", "present", "absent"])  # 75%
    _attend(edu, edu.e2, ["absent", "absent", "present", "excused"])  # 33%
    t = api(edu.t1_user)
    exam = _mk(t, edu.g1, "Экзамен", weight="100", kind="exam").data
    assert exam["is_exam"] is True
    sheet = t.get(f"/api/v1/assessments/{exam['id']}/admission/").data
    by = {str(r["enrollment_id"]): r for r in sheet["students"]}
    assert by[str(edu.e1.pk)]["admitted"] is True and by[str(edu.e1.pk)]["attendance_percent"] == Decimal(
        "75.00"
    )
    assert by[str(edu.e2.pk)]["admitted"] is False and "ниже 70%" in by[str(edu.e2.pk)]["computed_reason"]
    # недопущенному нельзя поставить балл
    denied = _grade(t, exam["id"], edu.e2, "50")
    assert denied.status_code == 409 and denied.data["error"]["code"] == "not_admitted"
    assert _grade(t, exam["id"], edu.e1, "70").status_code == 200
    # решение о допуске: преподаватель не может, менеджер - только с причиной
    body = {"overrides": [{"enrollment_id": str(edu.e2.pk), "admitted": True, "reason": "справка о болезни"}]}
    assert t.put(f"/api/v1/assessments/{exam['id']}/admission/", body, format="json").status_code == 403
    no_reason = {"overrides": [{"enrollment_id": str(edu.e2.pk), "admitted": True, "reason": " "}]}
    assert (
        mgr.put(f"/api/v1/assessments/{exam['id']}/admission/", no_reason, format="json").status_code == 400
    )
    ok = mgr.put(f"/api/v1/assessments/{exam['id']}/admission/", body, format="json")
    assert ok.status_code == 200
    row = next(r for r in ok.data["students"] if str(r["enrollment_id"]) == str(edu.e2.pk))
    assert row["admitted"] is True and row["override"]["reason"] == "справка о болезни"
    assert AuditLog.objects.filter(action="exam_admission.decided").count() == 1
    assert _grade(t, exam["id"], edu.e2, "30").status_code == 200
    # ведомость есть только у экзамена
    quiz = _mk(t, edu.g1, "Тест", weight="0").data["id"]
    assert t.get(f"/api/v1/assessments/{quiz}/admission/").data["error"]["code"] == "not_an_exam"
    assert api(edu.op_a).get(f"/api/v1/assessments/{exam['id']}/admission/").status_code == 403
    assert api(edu.t2_user).get(f"/api/v1/assessments/{exam['id']}/admission/").status_code == 404
    # пересдача: только после проверки, только имеющим оценку по исходной
    assert t.post(f"/api/v1/assessments/{exam['id']}/retake/", {}, format="json").status_code == 409
    for status in ("held", "grading"):
        t.post(f"/api/v1/assessments/{exam['id']}/transition/", {"status": status}, format="json")
    retake = t.post(f"/api/v1/assessments/{exam['id']}/retake/", {}, format="json")
    assert retake.status_code == 201 and str(retake.data["retake_of_id"]) == str(exam["id"])
    assert Decimal(str(retake.data["weight"])) == 0 and retake.data["is_exam"] is False
    assert t.post(f"/api/v1/assessments/{retake.data['id']}/retake/", {}, format="json").status_code == 409
    third = make_student(edu.a, edu.g1)[1]
    no_orig = _grade(t, retake.data["id"], third, "90")
    assert no_orig.status_code == 409 and no_orig.data["error"]["code"] == "not_eligible"
    assert _grade(t, retake.data["id"], edu.e2, "65").status_code == 200
    # пересдача заменяет исходную оценку в итоге
    assert t.post(f"/api/v1/assessments/{exam['id']}/publish/").status_code == 200
    _advance(t, retake.data["id"])
    final = {
        str(s["enrollment_id"]): Decimal(str(s["final_percent"]))
        for s in t.get(f"/api/v1/groups/{edu.g1.pk}/final-grades/").data["students"]
    }
    assert final[str(edu.e1.pk)] == Decimal("70.00") and final[str(edu.e2.pk)] == Decimal("65.00")
    assert AuditLog.objects.filter(action="assessment.retake_created").count() == 1
