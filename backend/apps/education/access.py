"""Видимость обучения: только по разрешению и только в своих филиалах (OQ-02)."""

from django.db.models import Exists, OuterRef

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import (
    Assessment,
    Enrollment,
    Grade,
    Group,
    Guardian,
    GuardianLink,
    Lesson,
    LessonAttendance,
    LessonSchedule,
    Room,
    Student,
    Teacher,
)

TEACHING_ROLES = ("teacher", "curator")


def _scoped(qs, user, view_perm, branch_lookup):
    scope = get_access_context(user).branches_for(view_perm)
    if scope is None:
        return qs
    return qs.filter(**{f"{branch_lookup}__in": scope})


def restricted_group_ids(user):
    """None - без ограничения по группам. Преподаватель и куратор (без права управлять группами) видят
    только свои: группы с их занятиями или расписанием, а у куратора - закреплённые за ним."""
    ctx = get_access_context(user)
    if ctx.role_code not in TEACHING_ROLES or ctx.has_perm("education.groups.manage"):
        return None
    mine = Teacher.objects.filter(employee_id=user.pk)
    ids = set(Lesson.objects.filter(teacher__in=mine, is_deleted=False).values_list("group_id", flat=True))
    ids |= set(
        LessonSchedule.objects.filter(teacher__in=mine, is_deleted=False).values_list("group_id", flat=True)
    )
    ids |= set(Group.objects.filter(curator_id=user.pk).values_list("pk", flat=True))
    return ids


def _by_group(qs, user, view_perm, group_lookup):
    """Записи, привязанные к группе: филиал группы по праву `view_perm` + только свои группы для преподавателя."""
    scope = get_access_context(user).branches_for(view_perm)
    if scope is not None:
        qs = qs.filter(**{f"{group_lookup}__branch_id__in": scope})
    own = restricted_group_ids(user)
    if own is not None:
        qs = qs.filter(**{f"{group_lookup}_id__in": own})
    return qs


def students_for(user):
    qs = _scoped(Student.objects.all(), user, "education.students.view", "branch_id")
    own = restricted_group_ids(user)
    if own is not None:
        qs = qs.filter(enrollments__group_id__in=own, enrollments__is_deleted=False).distinct()
    return qs


def groups_for(user):
    qs = _scoped(Group.objects.all(), user, "education.groups.view", "branch_id")
    own = restricted_group_ids(user)
    return qs if own is None else qs.filter(pk__in=own)


def enrollments_for(user):
    qs = Enrollment.objects.all()
    scope = get_access_context(user).branches_for("education.enrollments.view")
    if scope is not None:
        qs = qs.filter(group__branch_id__in=scope, student__branch_id__in=scope)
    own = restricted_group_ids(user)
    return qs if own is None else qs.filter(group_id__in=own)


def teachers_for(user):
    """Преподаватели не привязаны к филиалу (работают в нескольких): справочник виден при праве просмотра
    хотя бы в одном филиале. Сам преподаватель видит только свой профиль."""
    ctx = get_access_context(user)
    scope = ctx.branches_for("education.teachers.view")
    if scope is not None and not scope:
        return Teacher.objects.none()
    if ctx.role_code == "teacher" and not ctx.has_perm("education.teachers.create"):
        return Teacher.objects.filter(employee_id=user.pk)
    return Teacher.objects.all()


def guardians_for(user):
    """Представитель виден через студентов своего филиала; без действующих связей - всем, кто вправе
    просматривать представителей (такую запись нужно уметь найти, привязать или заархивировать)."""
    scope = get_access_context(user).branches_for("education.guardians.view")
    qs = Guardian.objects.all()
    live = GuardianLink.objects.filter(guardian=OuterRef("pk"), is_deleted=False)
    own = restricted_group_ids(user)
    if own is not None:
        return qs.filter(Exists(live.filter(student__enrollments__group_id__in=own)))
    if scope is None:
        return qs
    if not scope:
        return qs.none()
    return qs.filter(Exists(live.filter(student__branch_id__in=scope)) | ~Exists(live))


def rooms_for(user):
    return _scoped(Room.objects.all(), user, "education.classrooms.view", "branch_id")


def schedules_for(user):
    return _by_group(LessonSchedule.objects.all(), user, "education.schedules.view", "group")


def lessons_for(user):
    return _by_group(Lesson.objects.all(), user, "education.lessons.view", "group")


def attendance_for(user):
    return _by_group(LessonAttendance.objects.all(), user, "education.attendance.view", "lesson__group")


def assessments_for(user):
    return _by_group(Assessment.objects.all(), user, "education.grades.view", "group")


def grades_for(user):
    return _by_group(Grade.objects.all(), user, "education.grades.view", "assessment__group")


def is_manager(user, branch_id):
    """Менеджер в филиале записи (может управлять группами); преподаватель и куратор - нет."""
    return get_access_context(user).has_perm_in("education.groups.manage", branch_id=branch_id)


def require_in_branch(user, code, branch_id):
    """Действие над записью: запись видима (иначе 404), но без права в её филиале - 403."""
    ctx = get_access_context(user)
    if not ctx.has_perm_in(code, branch_id=branch_id):
        raise permission_denied()


def get_or_404(qs, pk):
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj
