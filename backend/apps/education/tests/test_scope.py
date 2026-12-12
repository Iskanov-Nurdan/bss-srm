"""Область «только свои группы» определяется по филиалу и праву, а не по основной роли."""

import pytest

from apps.accounts.models import Role, RoleAssignment
from apps.education.models import (
    Assessment,
    Grade,
    Group,
    Guardian,
    GuardianLink,
    Lesson,
    LessonAttendance,
    Teacher,
)
from apps.education.tests.helpers import build_edu, hours_ago, make_student
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


def _fill_group(edu, group, teacher, branch, name):
    """Студент, занятие, отметка, оценка и представитель в группе."""
    student, enrollment = make_student(branch, group, last=name)
    lesson = Lesson.objects.create(group=group, teacher=teacher, starts_at=hours_ago(5), ends_at=hours_ago(4))
    LessonAttendance.objects.create(
        lesson=lesson, enrollment=enrollment, status="present", marked_by=edu.mgr_a, marked_at=hours_ago(4)
    )
    assessment = Assessment.objects.create(group=group, title=f"Срез {name}")
    Grade.objects.create(assessment=assessment, enrollment=enrollment, score=5, graded_by=edu.mgr_a)
    from apps.directory.models import Person

    guardian = Guardian.objects.create(
        person=Person.objects.create(last_name=f"Родитель {name}", first_name="Р")
    )
    GuardianLink.objects.create(guardian=guardian, student=student)
    return student, guardian, assessment


def _assign(user, code, branch):
    RoleAssignment.objects.create(
        user=user, role=Role.objects.get(code=code), scope_type="branch", scope_id=branch.pk
    )


def _visible(api, user):
    c = api(user)

    def ids(url):
        res = c.get(url)
        return {str(r["id"]) for r in res.data["results"]} if res.status_code == 200 else set()

    return {
        "students": ids("/api/v1/students/"),
        "groups": ids("/api/v1/groups/"),
        "grades": {str(r["assessment_id"]) for r in c.get("/api/v1/grades/").data["results"]},
        "attendance": ids("/api/v1/lesson-attendance/"),
        "guardians": ids("/api/v1/guardians/"),
    }


@pytest.fixture
def scope(world):
    build_edu(world)
    world.g_b = Group.objects.create(course=world.course, branch=world.b, name="PY-B", capacity=20)
    t_b = Teacher.objects.create(person=make_user("tb@corp.kg", "teacher", branch=world.b).person)
    world.own = _fill_group(world, world.g1, world.t1, world.a, "Свой")
    world.other = _fill_group(world, world.g2, world.t2, world.a, "Чужой")
    world.in_b = _fill_group(world, world.g_b, t_b, world.b, "Ошский")
    return world


def test_additional_teacher_assignment_restricts_to_own_groups(api, scope):
    """Основная роль employee, teacher назначен на филиал А: видны только свои группы."""
    user = make_user("emp.teacher@corp.kg", "employee", scope.it)
    Teacher.objects.create(person=user.person, employee=user)
    Lesson.objects.create(
        group=scope.g1,
        teacher=Teacher.objects.get(employee=user),
        starts_at=hours_ago(50),
        ends_at=hours_ago(49),
    )
    _assign(user, "teacher", scope.a)
    seen = _visible(api, user)
    assert seen["students"] == {str(scope.own[0].pk)}
    assert seen["groups"] == {str(scope.g1.pk)}
    assert seen["grades"] == {str(scope.own[2].pk)}
    assert len(seen["attendance"]) == 1
    assert seen["guardians"] == set()  # у преподавателя нет права просмотра представителей
    assert api(user).get(f"/api/v1/students/{scope.other[0].pk}/").status_code == 404
    assert api(user).get(f"/api/v1/assessments/{scope.other[2].pk}/").status_code == 404


def test_teacher_with_manager_in_other_branch_stays_restricted_in_own(api, scope):
    """Преподаватель филиала А и менеджер филиала Б: в Б видит всё, в А - только свои группы."""
    user = make_user("t.mgr@corp.kg", "teacher", branch=scope.a, company=scope.company)
    Lesson.objects.create(
        group=scope.g1,
        teacher=Teacher.objects.create(person=user.person, employee=user),
        starts_at=hours_ago(50),
        ends_at=hours_ago(49),
    )
    _assign(user, "education_manager", scope.b)
    seen = _visible(api, user)
    assert seen["students"] == {str(scope.own[0].pk), str(scope.in_b[0].pk)}
    assert seen["groups"] == {str(scope.g1.pk), str(scope.g_b.pk)}
    assert seen["grades"] == {str(scope.own[2].pk), str(scope.in_b[2].pk)}
    assert seen["guardians"] == {str(scope.in_b[1].pk)}  # в А право просмотра представителей не действует
    assert api(user).get(f"/api/v1/groups/{scope.g2.pk}/").status_code == 404
    # менеджерские действия - только в Б
    body = {"title": "Новый", "group_id": str(scope.g2.pk)}
    assert api(user).post("/api/v1/assessments/", body, format="json").status_code == 404
    assert (
        api(user)
        .post("/api/v1/assessments/", {**body, "group_id": str(scope.g_b.pk)}, format="json")
        .status_code
        == 201
    )


def test_operator_and_manager_still_see_whole_branch(api, scope):
    for user in (scope.op_a, scope.mgr_a):
        seen = _visible(api, user) if user is scope.mgr_a else None
        assert api(user).get("/api/v1/students/").data["count"] == 2
        assert api(user).get("/api/v1/groups/").data["count"] == 2
        assert api(user).get("/api/v1/guardians/").data["count"] == 2
        assert seen is None or len(seen["grades"]) == 2
    assert api(scope.director).get("/api/v1/students/").data["count"] == 3


def test_curator_assignment_sees_curated_group_only(api, scope):
    user = make_user("emp.cur@corp.kg", "employee", scope.it)
    _assign(user, "curator", scope.a)
    Group.objects.filter(pk=scope.g1.pk).update(curator=user)
    seen = _visible(api, user)
    assert seen["groups"] == {str(scope.g1.pk)} and seen["students"] == {str(scope.own[0].pk)}
    assert seen["guardians"] == {str(scope.own[1].pk)}
