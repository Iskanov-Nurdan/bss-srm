from decimal import Decimal

import pytest
from django.db import connection

from apps.audit.models import AuditLog
from apps.common.models import ImmutableError
from apps.education.models import Grade, GradeHistory
from apps.education.tests.helpers import build_edu, make_student

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    build_edu(world)
    world.e1 = make_student(world.a, world.g1)[1]
    world.e2 = make_student(world.a, world.g1)[1]
    world.e_other = make_student(world.a, world.g2)[1]
    # преподаватель t1 ведёт g1 (через занятие), t2 - g2
    from apps.education.models import Lesson
    from apps.education.tests.helpers import hours_ago

    Lesson.objects.create(group=world.g1, teacher=world.t1, starts_at=hours_ago(5), ends_at=hours_ago(4))
    Lesson.objects.create(group=world.g2, teacher=world.t2, starts_at=hours_ago(5), ends_at=hours_ago(4))
    return world


def _assessment(c, group, **extra):
    return c.post(
        "/api/v1/assessments/",
        {
            "group_id": str(group.pk),
            "title": "Срез 1",
            "kind": "midterm",
            "max_score": "100",
            "weight": "2",
            **extra,
        },
        format="json",
    )


def _publish(c, aid):
    for status in ("held", "grading"):
        assert (
            c.post(f"/api/v1/assessments/{aid}/transition/", {"status": status}, format="json").status_code
            == 200
        )
    return c.post(f"/api/v1/assessments/{aid}/publish/")


def _put(c, aid, *items):
    return c.put(f"/api/v1/assessments/{aid}/grades/", {"grades": list(items)}, format="json")


def _item(enrollment, score, **extra):
    return {"enrollment_id": str(enrollment.pk), "score": score, **extra}


def test_assessment_roles_and_scope(api, edu):
    res = _assessment(api(edu.t1_user), edu.g1)
    assert res.status_code == 201, res.data
    aid = res.data["id"]
    assert _assessment(api(edu.t1_user), edu.g2).status_code == 404  # группа коллеги не видна
    assert _assessment(api(edu.cur_user), edu.g1).status_code == 403  # куратор только смотрит
    assert _assessment(api(edu.mgr_b), edu.g1).status_code == 404
    assert api(edu.t2_user).get(f"/api/v1/assessments/{aid}/").status_code == 404
    assert api(edu.cur_user).get(f"/api/v1/assessments/{aid}/").status_code == 200
    assert api(edu.op_a).get("/api/v1/assessments/").status_code == 403
    assert api(edu.mgr_a).get("/api/v1/assessments/").data["count"] == 1
    assert _assessment(api(edu.mgr_a), edu.g1, max_score="0").status_code == 400
    assert (
        api(edu.t1_user)
        .patch(f"/api/v1/assessments/{aid}/", {"title": "Срез I"}, format="json")
        .data["title"]
        == "Срез I"
    )


def test_bulk_grades_and_history(api, edu):
    c = api(edu.t1_user)
    aid = _assessment(c, edu.g1).data["id"]
    res = _put(c, aid, _item(edu.e1, "80", comment="хорошо"), _item(edu.e2, "55.5", mark="C"))
    assert res.status_code == 200, res.data
    grades = {str(g["enrollment_id"]): g for g in res.data["grades"]}
    assert grades[str(edu.e1.pk)]["lock_version"] == 1 and Decimal(
        str(grades[str(edu.e2.pk)]["score"])
    ) == Decimal("55.5")
    # правка с актуальным lock_version
    gid = grades[str(edu.e1.pk)]["id"]
    upd = c.patch(
        f"/api/v1/grades/{gid}/", {"score": "90", "lock_version": 1, "reason": "пересчёт"}, format="json"
    )
    assert upd.status_code == 200 and upd.data["lock_version"] == 2
    # устаревший lock_version - 409 version_conflict, ничего не меняется
    stale = c.patch(f"/api/v1/grades/{gid}/", {"score": "10", "lock_version": 1}, format="json")
    assert stale.status_code == 409 and stale.data["error"]["code"] == "version_conflict"
    assert Decimal(str(c.get(f"/api/v1/grades/{gid}/").data["score"])) == Decimal("90")
    assert (
        c.patch(f"/api/v1/grades/{gid}/", {"score": "10"}, format="json").status_code == 400
    )  # нужен lock_version
    history = c.get(f"/api/v1/grades/{gid}/history/").data
    assert [(h["old_score"], h["new_score"]) for h in history] == [
        (None, Decimal("80.000")),
        (Decimal("80.000"), Decimal("90.000")),
    ]
    assert history[1]["reason"] == "пересчёт"
    assert (
        AuditLog.objects.filter(action="grade.set").count() == 2
        and AuditLog.objects.filter(action="grade.changed").count() == 1
    )


def test_bulk_is_all_or_nothing_and_validation(api, edu):
    c = api(edu.t1_user)
    aid = _assessment(c, edu.g1).data["id"]
    bad = _put(c, aid, _item(edu.e1, "70"), _item(edu.e2, "150"))
    assert bad.status_code == 400 and "grades.1.score" in bad.data["error"]["details"]
    assert Grade.objects.count() == 0
    assert _put(c, aid, _item(edu.e_other, "70")).status_code == 400  # студент не из этой группы
    assert _put(c, aid, _item(edu.e1, "70"), _item(edu.e1, "71")).status_code == 400
    assert _put(c, aid, {"enrollment_id": str(edu.e1.pk)}).status_code == 400  # ни балла, ни отметки
    assert _put(c, aid, _item(edu.e1, "-1")).status_code == 400
    assert _put(c, aid).status_code == 400
    assert _put(c, aid, _item(edu.e1, None, mark="зачёт")).status_code == 200


def test_foreign_and_role_access_to_grades(api, edu):
    aid = _assessment(api(edu.t1_user), edu.g1).data["id"]
    _put(api(edu.t1_user), aid, _item(edu.e1, "80"))
    gid = Grade.objects.get().pk
    body = {"score": "1", "lock_version": 1}
    assert (
        api(edu.t2_user).patch(f"/api/v1/grades/{gid}/", body, format="json").status_code == 404
    )  # изменение чужой оценки
    assert api(edu.t2_user).get(f"/api/v1/grades/{gid}/history/").status_code == 404
    assert api(edu.cur_user).get(f"/api/v1/grades/{gid}/").status_code == 200
    assert api(edu.cur_user).patch(f"/api/v1/grades/{gid}/", body, format="json").status_code == 403
    assert (
        api(edu.cur_user)
        .put(f"/api/v1/assessments/{aid}/grades/", {"grades": [_item(edu.e2, "5")]}, format="json")
        .status_code
        == 403
    )
    assert api(edu.mgr_b).patch(f"/api/v1/grades/{gid}/", body, format="json").status_code == 404
    assert api(edu.emp_it).get("/api/v1/grades/").status_code == 403
    assert api().get("/api/v1/grades/").status_code == 401
    assert (
        api(edu.mgr_a).patch(f"/api/v1/grades/{gid}/", body, format="json").status_code == 200
    )  # менеджер может
    created = api(edu.mgr_a).post(
        "/api/v1/grades/", {"assessment_id": str(aid), **_item(edu.e2, "60")}, format="json"
    )
    assert created.status_code == 201
    dup = api(edu.mgr_a).post(
        "/api/v1/grades/", {"assessment_id": str(aid), **_item(edu.e2, "61")}, format="json"
    )
    assert dup.status_code == 409 and dup.data["error"]["code"] == "grade_exists"
    assert api(edu.t1_user).get("/api/v1/grades/", {"assessment": str(aid)}).data["count"] == 2


def test_published_requires_reason(api, edu):
    c = api(edu.t1_user)
    aid = _assessment(c, edu.g1).data["id"]
    _put(c, aid, _item(edu.e1, "80"))
    gid = Grade.objects.get().pk
    assert api(edu.cur_user).post(f"/api/v1/assessments/{aid}/publish/").status_code == 403
    assert c.post(f"/api/v1/assessments/{aid}/publish/").status_code == 409  # сначала held и grading
    assert _publish(c, aid).data["status"] == "published"
    assert c.post(f"/api/v1/assessments/{aid}/publish/").status_code == 409
    no_reason = c.patch(f"/api/v1/grades/{gid}/", {"score": "85", "lock_version": 1}, format="json")
    assert no_reason.status_code == 400 and "grades.0.reason" in no_reason.data["error"]["details"]
    ok = c.patch(
        f"/api/v1/grades/{gid}/",
        {"score": "85", "lock_version": 1, "reason": "ошибка проверки"},
        format="json",
    )
    assert ok.status_code == 200
    # новая оценка в опубликованной точке - тоже изменение
    assert _put(c, aid, _item(edu.e2, "70")).status_code == 400
    assert _put(c, aid, _item(edu.e2, "70", reason="пропустил")).status_code == 200
    assert c.patch(f"/api/v1/assessments/{aid}/", {"max_score": "50"}, format="json").status_code == 409
    assert AuditLog.objects.filter(action="assessment.published").count() == 1


def test_grade_history_is_immutable(api, edu):
    c = api(edu.t1_user)
    aid = _assessment(c, edu.g1).data["id"]
    _put(c, aid, _item(edu.e1, "80"))
    entry = GradeHistory.objects.get()
    with pytest.raises(ImmutableError):
        entry.reason = "подделка"
        entry.save()
    with pytest.raises(ImmutableError):
        GradeHistory.objects.all().update(reason="x")
    with pytest.raises(ImmutableError):
        entry.delete()
    # и на уровне БД
    from django.db import ProgrammingError, transaction

    with pytest.raises(ProgrammingError), transaction.atomic(), connection.cursor() as cur:
        cur.execute("UPDATE education_gradehistory SET reason = 'x'")
    with pytest.raises(ProgrammingError), transaction.atomic(), connection.cursor() as cur:
        cur.execute("DELETE FROM education_gradehistory")


def test_max_score_cannot_drop_below_existing(api, edu):
    c = api(edu.mgr_a)
    aid = _assessment(c, edu.g1).data["id"]
    _put(c, aid, _item(edu.e1, "80"))
    assert c.patch(f"/api/v1/assessments/{aid}/", {"max_score": "70"}, format="json").status_code == 400
    assert c.delete(f"/api/v1/assessments/{aid}/").status_code == 409
    assert api(edu.t1_user).delete(f"/api/v1/assessments/{aid}/").status_code == 403
