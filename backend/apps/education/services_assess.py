"""Посещаемость занятий, контрольные точки и оценки с неизменяемой историей."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, validation_error

from .access import can_grade, require_in_branch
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
from .services_exams import check_can_grade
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
ASSESSMENT_TRANSITIONS = {
    AssessmentStatus.PLANNED: {AssessmentStatus.HELD},
    AssessmentStatus.HELD: {AssessmentStatus.GRADING},
    AssessmentStatus.GRADING: {AssessmentStatus.PUBLISHED},
    AssessmentStatus.PUBLISHED: set(),
}
MAX_WEIGHT_SUM = Decimal(100)


def _check_weights(group, weight, exclude=None):
    """Сумма весов контрольных точек группы (без пересдач) не больше 100%."""
    others = Assessment.objects.filter(group=group, retake_of__isnull=True)
    if exclude is not None:
        others = others.exclude(pk=exclude.pk)
    total = others.aggregate(t=Sum("weight"))["t"] or Decimal(0)
    if total + weight > MAX_WEIGHT_SUM:
        raise conflict(
            f"Сумма весов не может быть больше {MAX_WEIGHT_SUM}%: уже занято {total}%.",
            code="weight_sum_exceeded",
            details={"used": str(total), "limit": str(MAX_WEIGHT_SUM)},
        )


@transaction.atomic
def create_assessment(actor, group, data):
    group = Group.objects.select_for_update().select_related("branch").get(pk=group.pk)
    can_grade(actor, group, "education.assessments.create")
    weight = data.get("weight", Decimal(1))
    _check_weights(group, weight)
    assessment = Assessment.objects.create(
        group=group,
        kind=data.get("kind") or "test",
        title=data["title"].strip(),
        max_score=data.get("max_score", Decimal(100)),
        weight=weight,
        held_at=data.get("held_at"),
        created_by=actor,
    )
    audit.log("assessment.created", assessment, actor, {"group": str(group.pk), "weight": str(weight)})
    return assessment


@transaction.atomic
def update_assessment(actor, assessment, data):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    Group.objects.select_for_update().get(pk=assessment.group_id)  # веса группы считаются под блокировкой
    can_grade(actor, assessment.group, "education.assessments.update")
    published = assessment.status == AssessmentStatus.PUBLISHED
    if published and set(data) & {"max_score", "weight", "kind"}:
        raise conflict(
            "Результаты опубликованы: максимальный балл и вес менять нельзя.", code="invalid_state"
        )
    if assessment.retake_of_id and set(data) & {"weight", "kind"}:
        raise conflict("У пересдачи вес и вид задаются исходной точкой.", code="invalid_state")
    if "weight" in data:
        _check_weights(assessment.group, data["weight"], exclude=assessment)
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


def _invalid_transition(assessment, to_status):
    return conflict(
        f"Переход «{assessment.status}» → «{to_status}» невозможен.",
        code="invalid_state",
        details={"allowed": sorted(ASSESSMENT_TRANSITIONS[assessment.status])},
    )


@transaction.atomic
def transition_assessment(actor, assessment, to_status):
    """planned → held → grading; публикация - отдельным действием `publish_assessment`."""
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.assessments.update")
    if to_status == AssessmentStatus.PUBLISHED or to_status not in ASSESSMENT_TRANSITIONS[assessment.status]:
        raise _invalid_transition(assessment, to_status)
    old, assessment.status = assessment.status, to_status
    if to_status == AssessmentStatus.HELD and assessment.held_at is None:
        assessment.held_at = timezone.now()
    assessment.save(update_fields=["status", "held_at", "updated_at"])
    audit.log("assessment.status_changed", assessment, actor, {"status": [old, to_status]})
    return assessment


@transaction.atomic
def publish_assessment(actor, assessment):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.assessments.update")
    if assessment.status != AssessmentStatus.GRADING:
        raise _invalid_transition(assessment, AssessmentStatus.PUBLISHED)
    assessment.status, assessment.published_at = AssessmentStatus.PUBLISHED, timezone.now()
    assessment.save(update_fields=["status", "published_at", "updated_at"])
    audit.log("assessment.published", assessment, actor, {})
    return assessment


@transaction.atomic
def archive_assessment(actor, assessment):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    require_in_branch(actor, "education.assessments.archive", assessment.group.branch_id)
    if assessment.grades.exists() or assessment.retakes.exists():
        raise conflict("По контрольной точке уже есть оценки или пересдачи.", code="invalid_state")
    _soft_delete(assessment, actor)
    audit.log("assessment.archived", assessment, actor, {})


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
    assessment = (
        Assessment.objects.select_for_update(of=("self",))
        .select_related("group__branch", "group__course")
        .get(pk=assessment.pk)
    )
    can_grade(actor, assessment.group, "education.grades.update")
    valid = {e.pk: e for e in Enrollment.objects.filter(group=assessment.group)}
    existing = {g.enrollment_id: g for g in Grade.objects.select_for_update().filter(assessment=assessment)}
    published = assessment.status == AssessmentStatus.PUBLISHED
    check_can_grade(assessment, [i["enrollment_id"] for i in items if i["enrollment_id"] in valid])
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
