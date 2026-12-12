"""Преподаватели, представители и аудитории. Видимость - access.py, права на запись - здесь."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.directory import services as directory
from apps.directory.models import Person
from apps.documents.models import Document

from .access import require_in_branch
from .models import (
    Guardian,
    GuardianLink,
    Lesson,
    LessonSchedule,
    LessonStatus,
    Room,
    Student,
    Teacher,
    TeacherKind,
)
from .services import _branch


def _soft_delete(obj, actor, fields=()):
    obj.is_deleted, obj.deleted_at, obj.deleted_by = True, timezone.now(), actor
    obj.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at", *fields])


def _resolve_person(actor, data, model, conflict_code, conflict_text):
    """Существующее лицо по `person_id` либо новое через справочник; одно лицо - одна запись `model`."""
    if data.get("person_id"):
        person = Person.objects.filter(pk=data["person_id"], merged_into__isnull=True).first()
        if person is None:
            raise validation_error({"person_id": ["Человек не найден."]})
        if model.all_objects.filter(person=person).exists():
            raise conflict(conflict_text, code=conflict_code, details={"person_id": str(person.pk)})
        return person
    if not get_access_context(actor).has_perm_anywhere("platform.identity.create"):
        raise permission_denied()
    person_data = data.get("person")
    if not person_data:
        raise validation_error({"person": ["Укажите person_id или данные нового человека."]})
    return directory.create_person(actor, person_data, force=bool(data.get("force")))


# ------------------------------------------------------------------ преподаватели
def _employee(employee_id, kind, exclude=None):
    user = User.staff.filter(pk=employee_id, is_active=True).select_related("role").first()
    if user is None:
        raise validation_error({"employee_id": ["Сотрудник не найден или неактивен."]})
    if kind == TeacherKind.CONTRACTOR and user.role.code != "teacher":
        raise validation_error(
            {"employee_id": ["Внешний преподаватель может иметь учётку только с ролью teacher."]}
        )
    dup = Teacher.objects.filter(employee=user)
    if exclude is not None:
        dup = dup.exclude(pk=exclude.pk)
    if dup.exists():
        raise conflict(
            "За этой учётной записью уже закреплён преподаватель.", code="employee_already_teacher"
        )
    return user


@transaction.atomic
def create_teacher(actor, data):
    kind = data.get("kind") or TeacherKind.STAFF
    employee = _employee(data["employee_id"], kind) if data.get("employee_id") else None
    if employee is not None and not data.get("person_id") and not data.get("person"):
        data = {**data, "person_id": employee.person_id}
    person = _resolve_person(
        actor, data, Teacher, "person_already_teacher", "Этот человек уже зарегистрирован как преподаватель."
    )
    if employee is not None and employee.person_id != person.pk:
        raise validation_error({"employee_id": ["Учётная запись принадлежит другому человеку."]})
    teacher = Teacher.objects.create(
        person=person,
        employee=employee,
        kind=kind,
        qualification=data.get("qualification") or "",
        created_by=actor,
    )
    audit.log("teacher.created", teacher, actor, {"kind": kind})
    return teacher


@transaction.atomic
def update_teacher(actor, teacher, data):
    teacher = Teacher.objects.select_for_update().get(pk=teacher.pk)
    if not get_access_context(actor).has_perm_anywhere("education.teachers.create"):
        # преподаватель правит только свою квалификацию
        if teacher.employee_id != actor.pk:
            raise permission_denied()
        if set(data) - {"qualification"}:
            raise permission_denied("Преподаватель может изменить только квалификацию.")
    kind = data.get("kind", teacher.kind)
    if "employee_id" in data or "kind" in data:
        employee_id = data.get("employee_id", teacher.employee_id)
        if employee_id:
            employee = _employee(employee_id, kind, exclude=teacher)
            if employee.person_id != teacher.person_id:
                raise validation_error({"employee_id": ["Учётная запись принадлежит другому человеку."]})
    changes = {}
    for field in ("kind", "qualification", "is_active", "employee_id"):
        if field in data and getattr(teacher, field) != data[field]:
            changes[field] = [str(getattr(teacher, field)), str(data[field])]
            setattr(teacher, field, data[field])
    if changes:
        teacher.save()
        audit.log("teacher.updated", teacher, actor, changes)
    return teacher


@transaction.atomic
def archive_teacher(actor, teacher):
    teacher = Teacher.objects.select_for_update().get(pk=teacher.pk)
    busy = (
        Lesson.objects.filter(
            teacher=teacher, status=LessonStatus.PLANNED, starts_at__gte=timezone.now()
        ).exists()
        or LessonSchedule.objects.filter(teacher=teacher).exists()
    )
    if busy:
        raise conflict("У преподавателя есть расписание или будущие занятия: сначала замените его.")
    _soft_delete(teacher, actor)
    audit.log("teacher.archived", teacher, actor, {})


# ------------------------------------------------------------------ представители
@transaction.atomic
def create_guardian(actor, data):
    person = _resolve_person(
        actor,
        data,
        Guardian,
        "person_already_guardian",
        "Этот человек уже зарегистрирован как представитель.",
    )
    guardian = Guardian.objects.create(person=person, created_by=actor)
    audit.log("guardian.created", guardian, actor, {})
    return guardian


@transaction.atomic
def archive_guardian(actor, guardian):
    guardian = Guardian.objects.select_for_update().get(pk=guardian.pk)
    if guardian.links.filter(is_deleted=False).exists():
        raise conflict("У представителя есть действующие связи со студентами: сначала отзовите их.")
    _soft_delete(guardian, actor)
    audit.log("guardian.archived", guardian, actor, {})


def _consent(actor, document_id):
    if document_id is None:
        return None
    doc = Document.objects.visible_to(actor).filter(pk=document_id).first()
    if doc is None:
        raise validation_error({"consent_document_id": ["Документ не найден."]})
    return doc


def _drop_other_primary(student, keep):
    for link in (
        GuardianLink.objects.select_for_update().filter(student=student, is_primary=True).exclude(pk=keep)
    ):
        link.is_primary = False
        link.save(update_fields=["is_primary", "updated_at"])


@transaction.atomic
def create_link(actor, guardian, student, data):
    student = Student.objects.select_for_update().get(pk=student.pk)
    require_in_branch(actor, "education.guardians.create", student.branch_id)
    if GuardianLink.objects.filter(guardian=guardian, student=student).exists():
        raise conflict("Этот представитель уже связан со студентом.", code="link_exists")
    consent = _consent(actor, data.get("consent_document_id"))
    is_primary = bool(data.get("is_primary"))
    if not GuardianLink.objects.filter(student=student).exists():
        is_primary = True  # первый представитель становится основным
    if is_primary:
        _drop_other_primary(student, keep=None)
    try:
        with transaction.atomic():
            link = GuardianLink.objects.create(
                guardian=guardian,
                student=student,
                relation=data.get("relation") or "other",
                is_primary=is_primary,
                can_pay=bool(data.get("can_pay", False)),
                can_view_grades=bool(data.get("can_view_grades", True)),
                consent_document=consent,
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Связь уже существует или основной представитель уже назначен.", code="link_exists")
    audit.log(
        "guardian_link.created", link, actor, {"guardian": str(guardian.pk), "student": str(student.pk)}
    )
    return link


@transaction.atomic
def update_link(actor, link, data):
    link = GuardianLink.objects.select_for_update().select_related("student").get(pk=link.pk)
    require_in_branch(actor, "education.guardians.update", link.student.branch_id)
    changes = {}
    if "consent_document_id" in data:
        doc = _consent(actor, data["consent_document_id"])
        if (doc.pk if doc else None) != link.consent_document_id:
            changes["consent_document_id"] = [str(link.consent_document_id), str(doc.pk if doc else None)]
            link.consent_document = doc
    for field in ("relation", "is_primary", "can_pay", "can_view_grades"):
        if field in data and getattr(link, field) != data[field]:
            changes[field] = [str(getattr(link, field)), str(data[field])]
            setattr(link, field, data[field])
    if changes:
        if link.is_primary:
            _drop_other_primary(link.student, keep=link.pk)
        link.save()
        audit.log("guardian_link.updated", link, actor, changes)
    return link


@transaction.atomic
def revoke_link(actor, link):
    """Отзыв связи: доступ представителя к данным студента закрывается немедленно."""
    link = GuardianLink.objects.select_for_update().select_related("student").get(pk=link.pk)
    require_in_branch(actor, "education.guardians.archive", link.student.branch_id)
    link.revoked_at = timezone.now()
    link.is_primary = False
    _soft_delete(link, actor, fields=["revoked_at", "is_primary"])
    audit.log("guardian_link.revoked", link, actor, {})


# ------------------------------------------------------------------ аудитории
def _check_room_name(branch, name, exclude=None):
    dup = Room.objects.filter(branch=branch, name__iexact=name.strip())
    if exclude is not None:
        dup = dup.exclude(pk=exclude.pk)
    if dup.exists():
        raise conflict("В этом филиале уже есть аудитория с таким названием.")


@transaction.atomic
def create_room(actor, data):
    branch = _branch(data.get("branch_id"))
    require_in_branch(actor, "education.classrooms.create", branch.pk)
    _check_room_name(branch, data["name"])
    room = Room.objects.create(
        branch=branch,
        name=data["name"].strip(),
        kind=data.get("kind") or "classroom",
        capacity=data.get("capacity", 10),
        equipment=data.get("equipment"),
        created_by=actor,
    )
    audit.log("room.created", room, actor, {"branch": str(branch.pk)})
    return room


@transaction.atomic
def update_room(actor, room, data):
    room = Room.objects.select_for_update().get(pk=room.pk)
    require_in_branch(actor, "education.classrooms.update", room.branch_id)
    if "name" in data:
        _check_room_name(room.branch, data["name"], room)
    changes = {}
    for field, value in data.items():
        value = value.strip() if field == "name" else value
        if getattr(room, field) != value:
            changes[field] = [str(getattr(room, field)), str(value)]
            setattr(room, field, value)
    if changes:
        room.save()
        audit.log("room.updated", room, actor, changes)
    return room


@transaction.atomic
def archive_room(actor, room):
    room = Room.objects.select_for_update().get(pk=room.pk)
    require_in_branch(actor, "education.classrooms.archive", room.branch_id)
    if (
        Lesson.objects.filter(room=room, status=LessonStatus.PLANNED, starts_at__gte=timezone.now()).exists()
        or LessonSchedule.objects.filter(room=room).exists()
    ):
        raise conflict("Аудитория используется в расписании или будущих занятиях.")
    _soft_delete(room, actor)
    audit.log("room.archived", room, actor, {})
