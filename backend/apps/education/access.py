"""Видимость обучения: только по разрешению и только в своих филиалах (OQ-02)."""

from django.db.models import Exists, OuterRef, Q

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import (
    Assessment,
    Assignment,
    Enrollment,
    Grade,
    Group,
    Guardian,
    GuardianLink,
    LearningMaterial,
    Lesson,
    LessonAttendance,
    LessonSchedule,
    Room,
    Student,
    Submission,
    Teacher,
)


def _scoped(qs, user, view_perm, branch_lookup):
    scope = get_access_context(user).branches_for(view_perm)
    if scope is None:
        return qs
    return qs.filter(**{f"{branch_lookup}__in": scope})


ALL_GROUPS = "education.scope.all_groups"


def own_group_ids(user):
    """Группы, которые ведёт или курирует пользователь: с его занятиями или расписанием, закреплённые за ним."""
    mine = Teacher.objects.filter(employee_id=user.pk)
    ids = set(Lesson.objects.filter(teacher__in=mine, is_deleted=False).values_list("group_id", flat=True))
    ids |= set(
        LessonSchedule.objects.filter(teacher__in=mine, is_deleted=False).values_list("group_id", flat=True)
    )
    ids |= set(Group.objects.filter(curator_id=user.pk).values_list("pk", flat=True))
    return ids


def _group_q(user, view_perm, prefix=""):
    """Условие на группу (`prefix` - путь до неё). Филиал должен входить в область права `view_perm`; в филиалах,
    где нет назначения с правом `education.scope.all_groups`, видны только свои группы. Решение принимается
    по филиалу и по праву, а не по основной роли: дополнительные назначения учитываются автоматически."""
    ctx = get_access_context(user)
    view, full = ctx.branches_for(view_perm), ctx.branches_for(ALL_GROUPS)
    base = Q() if view is None else Q(**{f"{prefix}branch_id__in": view})
    if full is None or (view is not None and view <= full):
        return base
    return base & (Q(**{f"{prefix}branch_id__in": full}) | Q(**{f"{prefix}pk__in": own_group_ids(user)}))


def can_access_group(user, group):
    """Группа целиком доступна в её филиале (иначе - только если пользователь её ведёт или курирует)."""
    full = get_access_context(user).branches_for(ALL_GROUPS)
    return full is None or group.branch_id in full or group.pk in own_group_ids(user)


def students_for(user):
    ctx = get_access_context(user)
    view, full = ctx.branches_for("education.students.view"), ctx.branches_for(ALL_GROUPS)
    qs = _scoped(Student.objects.all(), user, "education.students.view", "branch_id")
    if full is None or (view is not None and view <= full):
        return qs
    own = own_group_ids(user)
    return qs.filter(
        Q(branch_id__in=full) | Q(enrollments__group_id__in=own, enrollments__is_deleted=False)
    ).distinct()


def groups_for(user):
    return Group.objects.filter(_group_q(user, "education.groups.view"))


def enrollments_for(user):
    qs = Enrollment.objects.filter(_group_q(user, "education.enrollments.view", "group__"))
    scope = get_access_context(user).branches_for("education.enrollments.view")
    return qs if scope is None else qs.filter(student__branch_id__in=scope)


def teachers_for(user):
    """Преподаватели не привязаны к филиалу (работают в нескольких): справочник виден при праве просмотра
    хотя бы в одном филиале. Тот, у кого нигде нет права видеть все группы, видит только свой профиль."""
    ctx = get_access_context(user)
    scope = ctx.branches_for("education.teachers.view")
    if scope is not None and not scope:
        return Teacher.objects.none()
    if not get_access_context(user).has_perm_anywhere(ALL_GROUPS):
        return Teacher.objects.filter(employee_id=user.pk)
    return Teacher.objects.all()


def guardians_for(user):
    """Представитель виден через своих студентов (филиал в области права, а вне права видеть все группы - только
    студенты своих групп); без действующих связей - всем, кто вправе просматривать представителей."""
    ctx = get_access_context(user)
    scope = ctx.branches_for("education.guardians.view")
    if scope is not None and not scope:
        return Guardian.objects.none()
    live = GuardianLink.objects.filter(guardian=OuterRef("pk"), is_deleted=False)
    if scope is not None:
        live = live.filter(student__branch_id__in=scope)
    full = ctx.branches_for(ALL_GROUPS)
    if full is not None and not (scope is not None and scope <= full):
        live = live.filter(
            Q(student__branch_id__in=full)
            | Q(
                student__enrollments__group_id__in=own_group_ids(user), student__enrollments__is_deleted=False
            )
        )
    return Guardian.objects.filter(
        Exists(live) | ~Exists(GuardianLink.objects.filter(guardian=OuterRef("pk"), is_deleted=False))
    )


def rooms_for(user):
    return _scoped(Room.objects.all(), user, "education.classrooms.view", "branch_id")


def _by_group(qs, user, view_perm, group_path):
    return qs.filter(_group_q(user, view_perm, f"{group_path}__"))


def schedules_for(user):
    return _by_group(LessonSchedule.objects.all(), user, "education.schedules.view", "group")


def lessons_for(user):
    return _by_group(Lesson.objects.all(), user, "education.lessons.view", "group")


def attendance_for(user):
    return _by_group(LessonAttendance.objects.all(), user, "education.attendance.view", "lesson__group")


def assessments_for(user):
    return _by_group(Assessment.objects.all(), user, "education.assessments.view", "group")


def grades_for(user):
    return _by_group(Grade.objects.all(), user, "education.grades.view", "assessment__group")


def can_grade(actor, group, perm):
    """Писать в группе (оценки, контрольные точки, задания, материалы): право в филиале группы и сама группа
    доступна целиком (менеджер) или ведётся пользователем (преподаватель)."""
    require_in_branch(actor, perm, group.branch_id)
    if not can_access_group(actor, group):
        raise permission_denied()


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


def assignments_for(user):
    return _by_group(Assignment.objects.all(), user, "education.assignments.view", "group")


def submissions_for(user):
    return _by_group(Submission.objects.all(), user, "education.assignments.view", "assignment__group")


def materials_for(user):
    """Материалы групп - по области группы; материалы курса (без группы) видны при праве просмотра."""
    perm = "education.learning_materials.view"
    ctx = get_access_context(user)
    if not ctx.has_perm_anywhere(perm):
        return LearningMaterial.objects.none()
    in_groups = _group_q(user, perm, "group__")
    if not in_groups:  # без ограничений; пустой Q() в объединении оставил бы только материалы курса
        return LearningMaterial.objects.all()
    return LearningMaterial.objects.filter(Q(group__isnull=True) | in_groups)
