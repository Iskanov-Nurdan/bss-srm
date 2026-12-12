"""Посещаемость занятий, контрольные точки и оценки с неизменяемой историей."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error

from .access import is_manager, require_in_branch, restricted_group_ids
from .models import (
    Assessment,
    AssessmentStatus,
    Enrollment,
    Grade,
    GradeHistory,
    Group,
    LessonAttendance,
    LessonStatus,
)
from .services_lessons import _lock, authorize_lesson
from .services_people import _soft_delete


# ------------------------------------------------------------------ посещаемость
def _enrollments_on(lesson):
    """Зачисления, действовавшие на дату занятия (в поясе филиала)."""
    day = lesson.starts_at.astimezone(lesson.group.branch.tz).date()
    return Enrollment.objects.filter(group=lesson.group, start_date__lte=day).filter(
        Q(end_date__isnull=True) | Q(end_date__gte=day)
    )


@transaction.atomic
def mark_attendance(actor, lesson, records):
    """Отмечает присутствие пачкой: одна транзакция, повторная отметка меняет статус (с записью в аудит)."""
    lesson = _lock(lesson)
    authorize_lesson(actor, lesson)
    if lesson.status not in (LessonStatus.PLANNED, LessonStatus.HELD):
        raise conflict("Занятие отменено или перенесено: посещаемость не отмечается.", code="invalid_state")
    if lesson.starts_at > timezone.now():
        raise conflict("Занятие ещё не началось.", code="invalid_state")
    valid = {e.pk: e for e in _enrollments_on(lesson)}
    seen, errors = set(), {}
    for i, rec in enumerate(records):
        eid = rec["enrollment_id"]
        if eid not in valid:
            errors[f"records.{i}.enrollment_id"] = ["Студент не зачислен в группу на дату занятия."]
        elif eid in seen:
            errors[f"records.{i}.enrollment_id"] = ["Студент указан дважды."]
        seen.add(eid)
    if errors:
        raise validation_error(errors)
    existing = {
        a.enrollment_id: a for a in LessonAttendance.objects.select_for_update().filter(lesson=lesson)
    }
    now, created, changed = timezone.now(), 0, []
    for rec in records:
        row = existing.get(rec["enrollment_id"])
        note = rec.get("note") or ""
        if row is None:
            LessonAttendance.objects.create(
                lesson=lesson,
                enrollment=valid[rec["enrollment_id"]],
                status=rec["status"],
                note=note,
                marked_by=actor,
                marked_at=now,
            )
            created += 1
        elif (row.status, row.note) != (rec["status"], note):
            changed.append({"enrollment": str(row.enrollment_id), "from": row.status, "to": rec["status"]})
            row.status, row.note, row.marked_by, row.marked_at = rec["status"], note, actor, now
            row.save(update_fields=["status", "note", "marked_by", "marked_at", "updated_at"])
    if created:
        audit.log("lesson_attendance.marked", lesson, actor, {"created": created})
    if changed:
        audit.log("lesson_attendance.changed", lesson, actor, {"changes": changed})
    return lesson


# ------------------------------------------------------------------ контрольные точки
def can_grade(actor, group, perm):
    """Ставить и менять оценки может менеджер филиала или преподаватель этой группы."""
    require_in_branch(actor, perm, group.branch_id)
    own = restricted_group_ids(actor)
    if own is not None and group.pk not in own:
        raise permission_denied()


@transaction.atomic
def create_assessment(actor, group, data):
    group = Group.objects.select_for_update().select_related("branch").get(pk=group.pk)
    can_grade(actor, group, "education.grades.create")
    assessment = Assessment.objects.create(
        group=group,
        kind=data.get("kind") or "test",
        title=data["title"].strip(),
        max_score=data.get("max_score", Decimal(100)),
        weight=data.get("weight", Decimal(1)),
        held_at=data.get("held_at"),
        created_by=actor,
    )
    audit.log("assessment.created", assessment, actor, {"group": str(group.pk)})
    return assessment


@transaction.atomic
def update_assessment(actor, assessment, data):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.grades.update")
    published = assessment.status == AssessmentStatus.PUBLISHED
    if published and set(data) & {"max_score", "weight", "kind"}:
        raise conflict(
            "Результаты опубликованы: максимальный балл и вес менять нельзя.", code="invalid_state"
        )
    if "max_score" in data:
        top = (
            assessment.grades.exclude(score__isnull=True)
            .order_by("-score")
            .values_list("score", flat=True)
            .first()
        )
        if top is not None and data["max_score"] < top:
            raise validation_error({"max_score": [f"Уже выставлен балл {top}."]})
    changes = {}
    for field, value in data.items():
        if getattr(assessment, field) != value:
            changes[field] = [str(getattr(assessment, field)), str(value)]
            setattr(assessment, field, value)
    if changes:
        assessment.save()
        audit.log("assessment.updated", assessment, actor, changes)
    return assessment


@transaction.atomic
def publish_assessment(actor, assessment):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.grades.update")
    if assessment.status == AssessmentStatus.PUBLISHED:
        raise conflict("Результаты уже опубликованы.", code="invalid_state")
    assessment.status, assessment.published_at = AssessmentStatus.PUBLISHED, timezone.now()
    assessment.save(update_fields=["status", "published_at", "updated_at"])
    audit.log("assessment.published", assessment, actor, {})
    return assessment


@transaction.atomic
def archive_assessment(actor, assessment):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    if not is_manager(actor, assessment.group.branch_id):
        raise permission_denied()
    if assessment.grades.exists():
        raise conflict("По контрольной точке уже есть оценки.", code="invalid_state")
    _soft_delete(assessment, actor)


# ------------------------------------------------------------------ оценки
def _check_values(i, assessment, item):
    score, mark = item.get("score"), item.get("mark") or ""
    if score is None and not mark:
        raise validation_error({f"grades.{i}.score": ["Укажите балл или отметку."]})
    if score is not None and not (0 <= score <= assessment.max_score):
        raise validation_error({f"grades.{i}.score": [f"Балл от 0 до {assessment.max_score}."]})


@transaction.atomic
def set_grades(actor, assessment, items, *, create_only=False):
    """Пакетная запись оценок: всё или ничего. Существующую оценку меняют только с актуальным lock_version
    (иначе 409 version_conflict); в опубликованной контрольной точке любое изменение требует причины.
    Каждое изменение пишется в неизменяемую GradeHistory и в аудит."""
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.grades.update")
    valid = {e.pk: e for e in Enrollment.objects.filter(group=assessment.group)}
    existing = {g.enrollment_id: g for g in Grade.objects.select_for_update().filter(assessment=assessment)}
    published = assessment.status == AssessmentStatus.PUBLISHED
    seen, saved = set(), []
    for i, item in enumerate(items):
        eid = item["enrollment_id"]
        if eid not in valid:
            raise validation_error({f"grades.{i}.enrollment_id": ["Студент не зачислен в эту группу."]})
        if eid in seen:
            raise validation_error({f"grades.{i}.enrollment_id": ["Студент указан дважды."]})
        seen.add(eid)
        _check_values(i, assessment, item)
        reason = (item.get("reason") or "").strip()
        grade = existing.get(eid)
        if grade is None:
            if published and not reason:
                raise validation_error(
                    {f"grades.{i}.reason": ["Опубликованную контрольную точку меняют с причиной."]}
                )
            saved.append(_create_grade(actor, assessment, valid[eid], item, reason))
            continue
        if create_only:
            raise conflict("Оценка уже выставлена.", code="grade_exists")
        if item.get("lock_version") is None:
            raise validation_error({f"grades.{i}.lock_version": ["Укажите lock_version."]})
        if item["lock_version"] != grade.lock_version:
            raise conflict(
                "Оценку уже изменили: обновите данные.",
                code="version_conflict",
                details={"enrollment_id": str(eid), "lock_version": grade.lock_version},
            )
        new_mark, new_comment = item.get("mark") or "", item.get("comment") or ""
        if (grade.score, grade.mark, grade.comment) == (item.get("score"), new_mark, new_comment):
            saved.append(grade)
            continue
        if published and not reason:
            raise validation_error({f"grades.{i}.reason": ["Опубликованную оценку меняют с причиной."]})
        GradeHistory.objects.create(
            grade=grade,
            old_score=grade.score,
            new_score=item.get("score"),
            old_mark=grade.mark,
            new_mark=new_mark,
            reason=reason,
            created_by=actor,
        )
        before = {"score": str(grade.score), "mark": grade.mark}
        grade.score, grade.mark, grade.comment = item.get("score"), new_mark, new_comment
        grade.graded_by, grade.lock_version = actor, grade.lock_version + 1
        grade.save()
        audit.log(
            "grade.changed",
            grade,
            actor,
            {"from": before, "to": {"score": str(grade.score), "mark": new_mark}, "reason": reason},
        )
        saved.append(grade)
    return saved


def _create_grade(actor, assessment, enrollment, item, reason):
    try:
        with transaction.atomic():
            grade = Grade.objects.create(
                assessment=assessment,
                enrollment=enrollment,
                score=item.get("score"),
                mark=item.get("mark") or "",
                comment=item.get("comment") or "",
                graded_by=actor,
            )
    except IntegrityError as exc:
        raise conflict("Оценку уже выставили.", code="version_conflict") from exc
    GradeHistory.objects.create(
        grade=grade, new_score=grade.score, new_mark=grade.mark, reason=reason, created_by=actor
    )
    audit.log("grade.set", grade, actor, {"score": str(grade.score), "mark": grade.mark})
    return grade
