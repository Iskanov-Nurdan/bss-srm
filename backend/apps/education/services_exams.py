"""Экзамены (допуск, пересдача) и итоговая оценка по весам. Расчёты - только на сервере."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, Q

from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error

from .access import can_grade, is_manager
from .models import (
    Assessment,
    AssessmentKind,
    AssessmentStatus,
    AttendanceStatus,
    Enrollment,
    ExamAdmission,
    Grade,
    LessonAttendance,
)

EXAM_KINDS = (AssessmentKind.EXAM, AssessmentKind.FINAL)
Q2 = Decimal("0.01")


def is_exam(assessment):
    return assessment.kind in EXAM_KINDS


def attendance_percent(group, enrollment_ids):
    """(present+late) / (present+late+absent) по отметкам; excused не считается; None - нет отметок."""
    rows = (
        LessonAttendance.objects.filter(lesson__group=group, enrollment_id__in=enrollment_ids)
        .exclude(status=AttendanceStatus.EXCUSED)
        .values("enrollment_id")
        .annotate(
            ok=Count("id", filter=Q(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.LATE])),
            total=Count("id"),
        )
    )
    return {r["enrollment_id"]: (Decimal(r["ok"] * 100) / r["total"]) if r["total"] else None for r in rows}


def admission_sheet(assessment):
    """Ведомость допуска: расчёт по правилу курса (минимум посещаемости) и решение менеджера поверх него."""
    group = assessment.group
    enrollments = list(
        Enrollment.objects.filter(group=group, status__in=["active", "completed"])
        .select_related("student__person")
        .order_by("student__person__last_name", "student__person__first_name", "id")
    )
    ids = [e.pk for e in enrollments]
    percents = attendance_percent(group, ids)
    overrides = {a.enrollment_id: a for a in ExamAdmission.objects.filter(assessment=assessment)}
    minimum = group.course.min_attendance_percent
    rows = []
    for e in enrollments:
        pct = percents.get(e.pk)
        if minimum is None:
            computed, reason = True, ""
        elif pct is None:
            computed, reason = False, "нет отметок посещаемости"
        elif pct < minimum:
            computed, reason = False, f"посещаемость {pct.quantize(Q2)}% ниже {minimum}%"
        else:
            computed, reason = True, ""
        override = overrides.get(e.pk)
        rows.append(
            {
                "enrollment": e,
                "attendance_percent": pct.quantize(Q2) if pct is not None else None,
                "computed_admitted": computed,
                "computed_reason": reason,
                "override": override,
                "admitted": override.admitted if override else computed,
            }
        )
    return rows


def require_exam(assessment):
    if not is_exam(assessment) or assessment.retake_of_id:
        raise conflict("Допуск ведётся только по экзамену или итоговой работе.", code="not_an_exam")


@transaction.atomic
def decide_admission(actor, assessment, items):
    """Решение о допуске вопреки расчёту (или в его подтверждение): только менеджер филиала, причина обязательна."""
    assessment = (
        Assessment.objects.select_for_update()
        .select_related("group__branch", "group__course")
        .get(pk=assessment.pk)
    )
    can_grade(actor, assessment.group, "education.exams.update")
    if not is_manager(actor, assessment.group.branch_id):
        raise permission_denied("Допуск вопреки правилу курса решает менеджер.")
    require_exam(assessment)
    valid = set(Enrollment.objects.filter(group=assessment.group).values_list("pk", flat=True))
    errors = {}
    for i, item in enumerate(items):
        if item["enrollment_id"] not in valid:
            errors[f"overrides.{i}.enrollment_id"] = ["Студент не зачислен в эту группу."]
        if not (item.get("reason") or "").strip():
            errors[f"overrides.{i}.reason"] = ["Укажите причину решения."]
    if errors:
        raise validation_error(errors)
    for item in items:
        obj, created = ExamAdmission.objects.update_or_create(
            assessment=assessment,
            enrollment_id=item["enrollment_id"],
            defaults={"admitted": item["admitted"], "reason": item["reason"].strip(), "decided_by": actor},
        )
        audit.log(
            "exam_admission.decided",
            obj,
            actor,
            {
                "assessment": str(assessment.pk),
                "enrollment": str(item["enrollment_id"]),
                "admitted": item["admitted"],
                "reason": obj.reason,
            },
        )
    return assessment


def check_can_grade(assessment, enrollment_ids):
    """Балл по экзамену ставится только допущенным (или с решением менеджера); пересдача - только тем, у кого
    есть оценка по исходной работе."""
    if assessment.retake_of_id:
        have = set(
            Grade.objects.filter(
                assessment_id=assessment.retake_of_id, enrollment_id__in=enrollment_ids
            ).values_list("enrollment_id", flat=True)
        )
        missing = [str(e) for e in enrollment_ids if e not in have]
        if missing:
            raise conflict(
                "Пересдача доступна только студентам с оценкой по исходной работе.",
                code="not_eligible",
                details={"enrollment_ids": missing},
            )
        return
    if not is_exam(assessment):
        return
    admitted = {r["enrollment"].pk: r["admitted"] for r in admission_sheet(assessment)}
    denied = [str(e) for e in enrollment_ids if not admitted.get(e, False)]
    if denied:
        raise conflict(
            "Студент не допущен к экзамену: нужно решение менеджера о допуске с причиной.",
            code="not_admitted",
            details={"enrollment_ids": denied},
        )


@transaction.atomic
def create_retake(actor, assessment, data):
    assessment = Assessment.objects.select_for_update().select_related("group__branch").get(pk=assessment.pk)
    can_grade(actor, assessment.group, "education.assessments.create")
    if not is_exam(assessment) or assessment.retake_of_id:
        raise conflict("Пересдача создаётся только к экзамену или итоговой работе.", code="not_an_exam")
    if assessment.status not in (AssessmentStatus.GRADING, AssessmentStatus.PUBLISHED):
        raise conflict("Пересдача возможна после проверки работ.", code="invalid_state")
    retake = Assessment.objects.create(
        group=assessment.group,
        kind=assessment.kind,
        title=(data.get("title") or f"{assessment.title} (пересдача)").strip(),
        max_score=assessment.max_score,
        weight=Decimal(0),
        held_at=data.get("held_at"),
        retake_of=assessment,
        created_by=actor,
    )
    audit.log("assessment.retake_created", retake, actor, {"of": str(assessment.pk)})
    return retake


# ------------------------------------------------------------------ итоговая оценка
def final_grades(group, enrollments):
    """Итог по группе. В расчёте только опубликованные точки; вес - процент итога. Пропущенная оценка - 0.
    Пересдача заменяет оценку исходной работы (последняя пересдача с баллом). Итог нормируется на сумму
    весов опубликованных точек; `weights_complete` - все точки опубликованы и сумма весов равна 100."""
    base = list(Assessment.objects.filter(group=group, retake_of__isnull=True).order_by("created_at", "id"))
    published = [a for a in base if a.status == AssessmentStatus.PUBLISHED]
    weights_total = sum((a.weight for a in base), Decimal(0))
    published_weight = sum((a.weight for a in published), Decimal(0))
    retakes = {}
    for r in Assessment.objects.filter(group=group, retake_of__isnull=False).order_by("created_at", "id"):
        retakes.setdefault(r.retake_of_id, []).append(r)
    enrollment_ids = [e.pk for e in enrollments]
    grades = {
        (g.assessment_id, g.enrollment_id): g
        for g in Grade.objects.filter(assessment__group=group, enrollment_id__in=enrollment_ids)
    }
    complete = (
        bool(base) and weights_total == MAX and all(a.status == AssessmentStatus.PUBLISHED for a in base)
    )
    out = []
    for e in enrollments:
        items, acc = [], Decimal(0)
        for a in published:
            g = grades.get((a.pk, e.pk))
            for r in retakes.get(a.pk, []):
                rg = grades.get((r.pk, e.pk))
                if rg is not None and rg.score is not None and r.status == AssessmentStatus.PUBLISHED:
                    g = rg
            score = g.score if g is not None else None
            percent = (score / a.max_score * 100) if score is not None else Decimal(0)
            acc += percent * a.weight
            items.append(
                {
                    "assessment_id": a.pk,
                    "title": a.title,
                    "weight": a.weight,
                    "max_score": a.max_score,
                    "score": score,
                    "percent": percent.quantize(Q2, ROUND_HALF_UP),
                }
            )
        final = (acc / published_weight).quantize(Q2, ROUND_HALF_UP) if published_weight else None
        out.append({"enrollment": e, "items": items, "final_percent": final})
    return {
        "weights_total": weights_total,
        "published_weights": published_weight,
        "weights_complete": complete,
        "students": out,
    }


MAX = Decimal(100)
