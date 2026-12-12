"""Бизнес-логика обучения. Права проверяются здесь по филиалу записи; видимость - в access.py."""

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.directory import services as directory
from apps.directory.models import Person
from apps.organizations.models import Branch

from .access import require_in_branch
from .models import (
    Course,
    Enrollment,
    EnrollmentStatus,
    Group,
    GroupStatus,
    Student,
    StudentStatus,
    StudentStatusHistory,
)

S = StudentStatus
STUDENT_TRANSITIONS = {
    S.APPLICANT: {S.ACTIVE},
    S.ACTIVE: {S.PAUSED, S.GRADUATED, S.EXPELLED},
    S.PAUSED: {S.ACTIVE},
    S.GRADUATED: {S.ARCHIVED},
    S.EXPELLED: {S.ARCHIVED},
    S.ARCHIVED: set(),
}
G = GroupStatus
ENROLLMENT_ACTION = {"completed": "enrollment.completed", "dropped": "enrollment.dropped"}
GROUP_TRANSITIONS = {
    G.PLANNED: {G.ACTIVE, G.CANCELLED},
    G.ACTIVE: {G.FINISHED, G.CANCELLED},
    G.FINISHED: set(),
    G.CANCELLED: set(),
}


def local_today():
    from apps.timekeeping.services import local_date

    return local_date(timezone.now())


def _branch(branch_id):
    branch = Branch.objects.filter(pk=branch_id).first() if branch_id else None
    if branch is None or not branch.is_active:
        raise validation_error({"branch_id": ["Филиал не найден или неактивен."]})
    return branch


# ------------------------------------------------------------------ студенты
@transaction.atomic
def create_student(actor, data):
    branch = _branch(data.get("branch_id"))
    require_in_branch(actor, "education.students.create", branch.pk)
    if data.get("person_id"):
        person = Person.objects.filter(pk=data["person_id"], merged_into__isnull=True).first()
        if person is None:
            raise validation_error({"person_id": ["Человек не найден."]})
        if Student.all_objects.filter(person=person).exists():
            raise conflict(
                "Этот человек уже зарегистрирован как студент.",
                code="person_already_student",
                details={"person_id": str(person.pk)},
            )
    else:
        if not get_access_context(actor).has_perm_anywhere("platform.identity.create"):
            raise permission_denied()
        person_data = data.get("person")
        if not person_data:
            raise validation_error({"person": ["Укажите person_id или данные нового человека."]})
        person = directory.create_person(actor, person_data, force=bool(data.get("force")))
    student = Student.objects.create(
        person=person,
        branch=branch,
        source=data.get("source") or "",
        note=data.get("note") or "",
        created_by=actor,
    )
    StudentStatusHistory.objects.create(
        student=student, from_status="", to_status=student.status, changed_by=actor
    )
    audit.log("student.created", student, actor, {"branch": str(branch.pk)})
    return student


@transaction.atomic
def update_student(actor, student, data):
    student = Student.objects.select_for_update().get(pk=student.pk)
    require_in_branch(actor, "education.students.update", student.branch_id)
    changes = {}
    if "branch_id" in data and data["branch_id"] != student.branch_id:
        new = _branch(data["branch_id"])
        require_in_branch(actor, "education.students.update", new.pk)
        if student.enrollments.filter(status=EnrollmentStatus.ACTIVE).exists():
            raise conflict("Нельзя сменить филиал студента с действующими зачислениями.")
        changes["branch_id"] = [str(student.branch_id), str(new.pk)]
        student.branch = new
    for f in ("source", "note"):
        if f in data and (data[f] or "") != getattr(student, f):
            changes[f] = [getattr(student, f), data[f] or ""]
            setattr(student, f, data[f] or "")
    if changes:
        student.save()
        audit.log("student.updated", student, actor, changes)
    return student


def _close_enrollments(student, status, actor, today):
    for e in student.enrollments.select_for_update().filter(status=EnrollmentStatus.ACTIVE):
        e.status, e.end_date = status, today
        e.save(update_fields=["status", "end_date", "updated_at"])
        audit.log(ENROLLMENT_ACTION[status], e, actor, {"reason": "student_status"})


@transaction.atomic
def transition_student(actor, student, to_status, reason=""):
    student = Student.objects.select_for_update().get(pk=student.pk)
    require_in_branch(actor, "education.students.update", student.branch_id)
    if to_status not in STUDENT_TRANSITIONS[student.status]:
        raise conflict(
            f"Переход «{student.status}» → «{to_status}» невозможен.",
            code="invalid_transition",
            details={"allowed": sorted(STUDENT_TRANSITIONS[student.status])},
        )
    old, student.status = student.status, to_status
    student.save(update_fields=["status", "updated_at"])
    StudentStatusHistory.objects.create(
        student=student, from_status=old, to_status=to_status, reason=reason, changed_by=actor
    )
    if to_status in (S.GRADUATED, S.EXPELLED):
        status = EnrollmentStatus.COMPLETED if to_status == S.GRADUATED else EnrollmentStatus.DROPPED
        _close_enrollments(student, status, actor, local_today())
    audit.log("student.status_changed", student, actor, {"status": [old, to_status], "reason": reason})
    return student


@transaction.atomic
def archive_student(actor, student):
    student = Student.objects.select_for_update().get(pk=student.pk)
    require_in_branch(actor, "education.students.archive", student.branch_id)
    if student.enrollments.filter(status=EnrollmentStatus.ACTIVE).exists():
        raise conflict("У студента есть действующие зачисления.")
    student.is_deleted, student.deleted_at, student.deleted_by = True, timezone.now(), actor
    student.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
    audit.log("student.archived", student, actor, {})


# ------------------------------------------------------------------ курсы
def _check_course(data, instance=None):
    name = data.get("name", instance.name if instance else None)
    if name is not None:
        dup = Course.objects.filter(name__iexact=name.strip())
        if instance:
            dup = dup.exclude(pk=instance.pk)
        if dup.exists():
            raise conflict("Курс с таким названием уже есть.")


@transaction.atomic
def create_course(actor, data):
    _check_course(data)
    course = Course.objects.create(**{**data, "name": data["name"].strip()})
    audit.log("course.created", course, actor, {"name": course.name})
    return course


@transaction.atomic
def update_course(actor, course, data):
    course = Course.objects.select_for_update().get(pk=course.pk)
    _check_course(data, course)
    changes = {}
    for f, v in data.items():
        if getattr(course, f) != v:
            changes[f] = [str(getattr(course, f)), str(v)]
            setattr(course, f, v)
    if changes:
        course.save()
        audit.log("course.updated", course, actor, changes)
    return course


@transaction.atomic
def archive_course(actor, course):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if course.groups.filter(status__in=[G.PLANNED, G.ACTIVE]).exists():
        raise conflict("У курса есть группы в наборе или в процессе обучения.")
    course.is_deleted, course.deleted_at, course.deleted_by = True, timezone.now(), actor
    course.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
    audit.log("course.archived", course, actor, {})


# ------------------------------------------------------------------ группы
def check_group_program(program_id, course):
    from .services_programs import check_group_program as check

    return check(program_id, course)


def _check_curator(curator_id):
    if curator_id is None:
        return None
    from apps.accounts.models import User

    user = User.staff.filter(pk=curator_id, is_active=True).first()
    if user is None:
        raise validation_error({"curator_id": ["Куратор не найден или неактивен."]})
    return user


def _check_group_dates(start, end):
    if start and end and end < start:
        raise validation_error({"end_date": ["Окончание раньше начала."]})


@transaction.atomic
def create_group(actor, data):
    branch = _branch(data.get("branch_id"))
    require_in_branch(actor, "education.groups.manage", branch.pk)
    course = Course.objects.filter(pk=data.get("course_id"), is_active=True).first()
    if course is None:
        raise validation_error({"course_id": ["Курс не найден или неактивен."]})
    _check_group_dates(data.get("start_date"), data.get("end_date"))
    if Group.objects.filter(branch=branch, name__iexact=data["name"].strip()).exists():
        raise conflict("В этом филиале уже есть группа с таким названием.")
    group = Group.objects.create(
        course=course,
        branch=branch,
        name=data["name"].strip(),
        capacity=data.get("capacity", 15),
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        curator=_check_curator(data.get("curator_id")),
        program=check_group_program(data.get("program_id"), course),
    )
    audit.log("group.created", group, actor, {"course": str(course.pk), "branch": str(branch.pk)})
    return group


@transaction.atomic
def update_group(actor, group, data):
    group = Group.objects.select_for_update().get(pk=group.pk)
    require_in_branch(actor, "education.groups.manage", group.branch_id)
    if group.status in (G.FINISHED, G.CANCELLED):
        raise conflict("Группа закрыта, изменять её нельзя.")
    if "capacity" in data:
        taken = group.enrollments.filter(status=EnrollmentStatus.ACTIVE).count()
        if data["capacity"] < taken:
            raise validation_error({"capacity": [f"В группе уже {taken} студентов."]})
    _check_group_dates(data.get("start_date", group.start_date), data.get("end_date", group.end_date))
    if "name" in data:
        dup = Group.objects.filter(branch=group.branch, name__iexact=data["name"].strip()).exclude(
            pk=group.pk
        )
        if dup.exists():
            raise conflict("В этом филиале уже есть группа с таким названием.")
    if "curator_id" in data:
        _check_curator(data["curator_id"])
    if "program_id" in data:
        check_group_program(data["program_id"], group.course)
    changes = {}
    for f, v in data.items():
        v = v.strip() if f == "name" else v
        if getattr(group, f) != v:
            changes[f] = [str(getattr(group, f)), str(v)]
            setattr(group, f, v)
    if changes:
        group.save()
        audit.log("group.updated", group, actor, changes)
    return group


@transaction.atomic
def transition_group(actor, group, to_status):
    group = Group.objects.select_for_update().get(pk=group.pk)
    require_in_branch(actor, "education.groups.manage", group.branch_id)
    if to_status not in GROUP_TRANSITIONS[group.status]:
        raise conflict(
            f"Переход «{group.status}» → «{to_status}» невозможен.",
            code="invalid_transition",
            details={"allowed": sorted(GROUP_TRANSITIONS[group.status])},
        )
    active = group.enrollments.select_for_update().filter(status=EnrollmentStatus.ACTIVE)
    if to_status == G.CANCELLED and active.exists():
        raise conflict("Нельзя отменить группу со студентами: сначала завершите зачисления.")
    old, group.status = group.status, to_status
    group.save(update_fields=["status", "updated_at"])
    if to_status == G.FINISHED:
        for e in active:
            e.status, e.end_date = EnrollmentStatus.COMPLETED, local_today()
            e.save(update_fields=["status", "end_date", "updated_at"])
            audit.log("enrollment.completed", e, actor, {"reason": "group_finished"})
    audit.log("group.status_changed", group, actor, {"status": [old, to_status]})
    return group


@transaction.atomic
def archive_group(actor, group):
    group = Group.objects.select_for_update().get(pk=group.pk)
    require_in_branch(actor, "education.groups.manage", group.branch_id)
    if group.enrollments.filter(status=EnrollmentStatus.ACTIVE).exists():
        raise conflict("В группе есть действующие зачисления.")
    group.is_deleted, group.deleted_at, group.deleted_by = True, timezone.now(), actor
    group.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
    audit.log("group.archived", group, actor, {})


# ------------------------------------------------------------------ зачисления
@transaction.atomic
def enroll(actor, student, group, data):
    # группа блокируется первой: параллельные зачисления выстраиваются в очередь и считают места честно
    group = Group.objects.select_for_update().select_related("course").get(pk=group.pk)
    student = Student.objects.select_for_update().get(pk=student.pk)
    require_in_branch(actor, "education.enrollments.create", group.branch_id)
    if student.branch_id != group.branch_id:
        raise validation_error({"group_id": ["Студент и группа относятся к разным филиалам."]})
    if student.status not in (S.APPLICANT, S.ACTIVE):
        raise conflict(
            "Зачислять можно только абитуриента или действующего студента.", code="student_not_enrollable"
        )
    if group.status not in (G.PLANNED, G.ACTIVE):
        raise conflict("Группа закрыта для зачисления.", code="group_closed")
    taken = group.enrollments.filter(status=EnrollmentStatus.ACTIVE).count()
    if taken >= group.capacity:
        raise conflict(
            "В группе нет свободных мест.", code="group_full", details={"capacity": group.capacity}
        )
    price = data.get("price")
    if price is None:
        price = group.course.base_price
    elif price != group.course.base_price:
        # иначе право «зачислить» позволяло бы продавать обучение в обход согласования скидки
        require_in_branch(actor, "education.enrollments.manage", group.branch_id)
    start = data.get("start_date") or group.start_date or local_today()
    try:
        with transaction.atomic():
            enrollment = Enrollment.objects.create(
                student=student,
                group=group,
                start_date=start,
                price=price,
                note=data.get("note") or "",
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Студент уже зачислен в эту группу.", code="already_enrolled")
    if student.status == S.APPLICANT:
        student.status = S.ACTIVE
        student.save(update_fields=["status", "updated_at"])
        StudentStatusHistory.objects.create(
            student=student,
            from_status=S.APPLICANT,
            to_status=S.ACTIVE,
            reason="зачисление",
            changed_by=actor,
        )
    audit.log("enrollment.created", enrollment, actor, {"group": str(group.pk), "price": str(price)})
    return enrollment


@transaction.atomic
def close_enrollment(actor, enrollment, to_status):
    enrollment = Enrollment.objects.select_for_update().select_related("group").get(pk=enrollment.pk)
    require_in_branch(actor, "education.enrollments.manage", enrollment.group.branch_id)
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise conflict("Зачисление уже закрыто.", code="invalid_transition")
    enrollment.status, enrollment.end_date = to_status, local_today()
    enrollment.save(update_fields=["status", "end_date", "updated_at"])
    audit.log(ENROLLMENT_ACTION[to_status], enrollment, actor, {})
    return enrollment


def active_count(group_qs):
    return group_qs.annotate(
        taken=Count(
            "enrollments",
            filter=Q(enrollments__status=EnrollmentStatus.ACTIVE, enrollments__is_deleted=False),
        )
    )
