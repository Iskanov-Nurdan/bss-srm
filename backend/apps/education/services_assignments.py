"""Задания и проверка работ (отдельно от рабочих задач `tasks`). Сдачу пока вносит преподаватель: портала нет."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, validation_error

from .access import can_grade
from .models import (
    Assignment,
    AssignmentFile,
    Enrollment,
    EnrollmentStatus,
    Lesson,
    Submission,
    SubmissionFile,
    SubmissionStatus,
)
from .services_people import _soft_delete

MAX_SUBMISSION_FILES = 10


def _check_lesson(group, lesson_id):
    if lesson_id is None:
        return None
    lesson = Lesson.objects.filter(pk=lesson_id, group=group).first()
    if lesson is None:
        raise validation_error({"lesson_id": ["Занятие не найдено в этой группе."]})
    return lesson


def _lock(assignment):
    return (
        Assignment.objects.select_for_update(of=("self",))
        .select_related("group__branch")
        .get(pk=assignment.pk)
    )


def _file_row(model, owner_field, owner, actor, key, info, **extra):
    return model.objects.create(
        **{owner_field: owner},
        storage_key=key,
        original_filename=info.filename,
        mime_type=info.mime,
        size=info.size,
        sha256=info.sha256,
        uploaded_by=actor,
        **extra,
    )


@transaction.atomic
def create_assignment(actor, group, data):
    can_grade(actor, group, "education.assignments.create")
    lesson = _check_lesson(group, data.get("lesson_id"))
    assignment = Assignment.objects.create(
        group=group,
        lesson=lesson,
        title=data["title"].strip(),
        description=data.get("description") or "",
        due_at=data.get("due_at"),
        max_score=data.get("max_score"),
        created_by=actor,
    )
    audit.log("assignment.created", assignment, actor, {"group": str(group.pk)})
    return assignment


@transaction.atomic
def update_assignment(actor, assignment, data):
    assignment = _lock(assignment)
    can_grade(actor, assignment.group, "education.assignments.update")
    if "lesson_id" in data:
        assignment.lesson = _check_lesson(assignment.group, data.pop("lesson_id"))
    changes = {}
    for f in ("title", "description", "due_at", "max_score"):
        if f in data and getattr(assignment, f) != data[f]:
            changes[f] = [str(getattr(assignment, f)), str(data[f])]
            setattr(assignment, f, data[f].strip() if f == "title" else data[f])
    if (
        "max_score" in changes
        and assignment.submissions.filter(score__isnull=False, is_deleted=False).exists()
    ):
        raise conflict("Максимальный балл нельзя менять после выставления оценок.", code="invalid_state")
    assignment.save()
    if changes:
        audit.log("assignment.updated", assignment, actor, changes)
    return assignment


@transaction.atomic
def archive_assignment(actor, assignment):
    assignment = _lock(assignment)
    can_grade(actor, assignment.group, "education.assignments.archive")
    if assignment.submissions.filter(is_deleted=False).exists():
        raise conflict("По заданию уже есть сдачи.", code="has_submissions")
    _soft_delete(assignment, actor)
    audit.log("assignment.archived", assignment, actor, {})


@transaction.atomic
def add_assignment_file(actor, assignment, key, info):
    assignment = _lock(assignment)
    can_grade(actor, assignment.group, "education.assignments.update")
    row = _file_row(AssignmentFile, "assignment", assignment, actor, key, info)
    audit.log("assignment.file_added", assignment, actor, {"file": str(row.pk), "name": info.filename})
    return row


@transaction.atomic
def remove_assignment_file(actor, assignment, file_obj):
    assignment = _lock(assignment)
    can_grade(actor, assignment.group, "education.assignments.update")
    file_obj.delete()
    audit.log(
        "assignment.file_removed",
        assignment,
        actor,
        {"file": str(file_obj.pk), "name": file_obj.original_filename},
    )
    return file_obj.storage_key  # объект в S3 удаляет вызывающий после коммита


def log_assignment_download(actor, assignment, file_obj):
    audit.log(
        "assignment.file_downloaded",
        assignment,
        actor,
        {"file": str(file_obj.pk), "name": file_obj.original_filename},
    )


@transaction.atomic
def submit(actor, assignment, enrollment_id, text, uploads):
    """Ввод сдачи преподавателем. `uploads` - [(key, UploadInfo)], уже записанные в S3 вызывающим."""
    assignment = _lock(assignment)
    can_grade(actor, assignment.group, "education.assignments.update")
    enrollment = Enrollment.objects.filter(pk=enrollment_id, group=assignment.group).first()
    if enrollment is None:
        raise validation_error({"enrollment_id": ["Студент не зачислен в эту группу."]})
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise conflict("Сдача принимается только от студента с активным зачислением.", code="invalid_state")
    text = (text or "").strip()
    if not text and not uploads:
        raise validation_error({"text": ["Укажите текст ответа или приложите файл."]})
    if len(uploads) > MAX_SUBMISSION_FILES:
        raise validation_error({"files": [f"Не больше {MAX_SUBMISSION_FILES} файлов."]})
    now = timezone.now()
    sub = Submission.objects.select_for_update().filter(assignment=assignment, enrollment=enrollment).first()
    if sub is None:
        sub = Submission.objects.create(
            assignment=assignment, enrollment=enrollment, text=text, submitted_at=now, entered_by=actor
        )
    elif sub.status == SubmissionStatus.RETURNED:
        sub.attempt += 1
        sub.status, sub.text, sub.submitted_at, sub.entered_by = SubmissionStatus.SUBMITTED, text, now, actor
        sub.score = sub.reviewed_by = sub.reviewed_at = None
        sub.save()
    else:
        raise conflict(
            "Работа уже сдана; повторная сдача возможна после возврата на доработку.", code="invalid_state"
        )
    for key, info in uploads:
        _file_row(SubmissionFile, "submission", sub, actor, key, info, attempt=sub.attempt)
    audit.log(
        "submission.submitted",
        sub,
        actor,
        {
            "assignment": str(assignment.pk),
            "enrollment": str(enrollment.pk),
            "attempt": sub.attempt,
            "files": len(uploads),
        },
    )
    return sub


@transaction.atomic
def review(actor, submission, action, feedback, score):
    submission = (
        Submission.objects.select_for_update(of=("self",))
        .select_related("assignment__group__branch")
        .get(pk=submission.pk)
    )
    assignment = submission.assignment
    can_grade(actor, assignment.group, "education.assignments.update")
    if submission.status != SubmissionStatus.SUBMITTED:
        raise conflict(
            "Проверять можно только сданную работу.",
            code="invalid_state",
            details={"status": submission.status},
        )
    feedback = (feedback or "").strip()
    if action == "return":
        if not feedback:
            raise validation_error({"feedback": ["Укажите, что нужно доработать."]})
        submission.status = SubmissionStatus.RETURNED
    else:
        if score is not None:
            if score < 0 or (assignment.max_score is not None and score > assignment.max_score):
                raise validation_error({"score": ["Балл вне допустимого диапазона."]})
        submission.status = SubmissionStatus.ACCEPTED
        submission.score = Decimal(score) if score is not None else None
    submission.feedback = feedback
    submission.reviewed_by, submission.reviewed_at = actor, timezone.now()
    submission.save()
    audit.log(
        "submission.returned" if action == "return" else "submission.accepted",
        submission,
        actor,
        {"assignment": str(assignment.pk), "attempt": submission.attempt, "score": str(submission.score)},
    )
    return submission


def log_submission_download(actor, submission, file_obj):
    audit.log(
        "submission.file_downloaded",
        submission,
        actor,
        {"file": str(file_obj.pk), "name": file_obj.original_filename},
    )
