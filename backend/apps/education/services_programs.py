"""Образовательные программы: состав курсов, архив, прогресс студента."""

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, validation_error

from .models import Course, Enrollment, EnrollmentStatus, GroupStatus, Program, ProgramCourse
from .services_people import _soft_delete


def _check_name(name, exclude=None):
    dup = Program.objects.filter(name__iexact=name.strip())
    if exclude is not None:
        dup = dup.exclude(pk=exclude.pk)
    if dup.exists():
        raise conflict("Программа с таким названием уже есть.")


def _set_courses(program, items):
    ids = [i["course_id"] for i in items]
    if len(ids) != len(set(ids)):
        raise validation_error({"courses": ["Курс указан дважды."]})
    found = {c.pk for c in Course.objects.filter(pk__in=ids)}
    missing = [i for i, cid in enumerate(ids) if cid not in found]
    if missing:
        raise validation_error({f"courses.{i}.course_id": ["Курс не найден."] for i in missing})
    program.program_courses.all().delete()
    ProgramCourse.objects.bulk_create(
        ProgramCourse(
            program=program, course_id=i["course_id"], position=n, is_required=i.get("is_required", True)
        )
        for n, i in enumerate(items, start=1)
    )


@transaction.atomic
def create_program(actor, data):
    _check_name(data["name"])
    program = Program.objects.create(
        name=data["name"].strip(),
        description=data.get("description") or "",
        duration_hours=data.get("duration_hours"),
        completion_rules=data.get("completion_rules") or "",
        created_by=actor,
    )
    _set_courses(program, data.get("courses") or [])
    audit.log("program.created", program, actor, {"courses": len(data.get("courses") or [])})
    return program


@transaction.atomic
def update_program(actor, program, data):
    program = Program.objects.select_for_update().get(pk=program.pk)
    if "name" in data:
        _check_name(data["name"], program)
    changes = {}
    for f in ("name", "description", "duration_hours", "completion_rules", "is_active"):
        if f in data:
            value = data[f].strip() if f == "name" else data[f]
            if getattr(program, f) != value:
                changes[f] = [str(getattr(program, f)), str(value)]
                setattr(program, f, value)
    if changes:
        program.save()  # деактивация не затрагивает идущие группы: они остаются привязанными
    if "courses" in data:
        _set_courses(program, data["courses"])
        changes["courses"] = len(data["courses"])
    if changes:
        audit.log("program.updated", program, actor, changes)
    return program


@transaction.atomic
def archive_program(actor, program):
    program = Program.objects.select_for_update().get(pk=program.pk)
    if program.groups.filter(status__in=[GroupStatus.PLANNED, GroupStatus.ACTIVE]).exists():
        raise conflict("У программы есть группы в наборе или в процессе обучения.")
    _soft_delete(program, actor)
    audit.log("program.archived", program, actor, {})


def check_group_program(program_id, course):
    """Группа может быть привязана к активной программе, в состав которой входит её курс."""
    if program_id is None:
        return None
    program = Program.objects.filter(pk=program_id, is_active=True).first()
    if program is None:
        raise validation_error({"program_id": ["Программа не найдена или неактивна."]})
    if not program.program_courses.filter(course=course).exists():
        raise validation_error({"program_id": ["Курс группы не входит в состав программы."]})
    return program


def progress(program, student):
    """Прогресс студента: по каждому курсу - завершён / в процессе / не начат; программа завершена, когда
    завершены все обязательные курсы."""
    enrollments = Enrollment.objects.filter(student=student, group__course__program_links__program=program)
    best = {}
    for e in enrollments.select_related("group"):
        cid = e.group.course_id
        rank = {EnrollmentStatus.COMPLETED: 2, EnrollmentStatus.ACTIVE: 1}.get(e.status, 0)
        if rank > best.get(cid, (0, None))[0]:
            best[cid] = (rank, e)
    items = []
    for pc in program.program_courses.select_related("course"):
        rank, e = best.get(pc.course_id, (0, None))
        state = {2: "completed", 1: "in_progress"}.get(rank, "not_started")
        items.append(
            {
                "course": {"id": pc.course_id, "name": pc.course.name},
                "position": pc.position,
                "is_required": pc.is_required,
                "state": state,
                "enrollment_id": e.pk if e else None,
            }
        )
    required = [i for i in items if i["is_required"]]
    completed = sum(i["state"] == "completed" for i in required)
    return {
        "items": items,
        "required_total": len(required),
        "required_completed": completed,
        "completed": bool(required) and completed == len(required),
        "checked_at": timezone.now(),
    }
