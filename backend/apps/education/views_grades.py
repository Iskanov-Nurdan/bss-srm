from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm as HasPerm

from . import access, services_assess, services_exams
from .models import Assessment, Grade
from .serializers import (
    AdmissionDecisionSerializer,
    AssessmentCreateSerializer,
    AssessmentPatchSerializer,
    AssessmentTransitionSerializer,
    GradeCreateSerializer,
    GradePatchSerializer,
    GradesBulkSerializer,
    RetakeSerializer,
)
from .views import _group, _paged, _perm, _uuid_filter


def assessment_payload(a):
    return {
        "id": a.pk,
        "group": {"id": a.group_id, "name": a.group.name},
        "kind": a.kind,
        "title": a.title,
        "max_score": a.max_score,
        "weight": a.weight,
        "held_at": a.held_at,
        "status": a.status,
        "published_at": a.published_at,
        "retake_of_id": a.retake_of_id,
        "is_exam": a.kind in ("exam", "final") and a.retake_of_id is None,
    }


def grade_payload(g):
    return {
        "id": g.pk,
        "assessment_id": g.assessment_id,
        "enrollment_id": g.enrollment_id,
        "student": {"id": g.enrollment.student_id, "full_name": str(g.enrollment.student.person)},
        "score": g.score,
        "mark": g.mark,
        "comment": g.comment,
        "lock_version": g.lock_version,
        "updated_at": g.updated_at,
    }


def history_payload(h):
    return {
        "id": h.pk,
        "old_score": h.old_score,
        "new_score": h.new_score,
        "old_mark": h.old_mark,
        "new_mark": h.new_mark,
        "reason": h.reason,
        "changed_by_id": h.created_by_id,
        "created_at": h.created_at,
    }


def _assessments():
    return Assessment.objects.select_related("group")


def _assessment(request, pk):
    return access.get_or_404(
        _assessments().filter(pk__in=access.assessments_for(request.user).values("pk")), pk
    )


def _grades():
    return Grade.objects.select_related("enrollment__student__person")


class AssessmentsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.assessments.view", "education.assessments.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _assessments().filter(pk__in=access.assessments_for(request.user).values("pk"))
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        qs = _uuid_filter(request, qs, "group", "group_id")
        return _paged(request, qs.order_by("-created_at", "id"), assessment_payload)

    @extend_schema(request=AssessmentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = AssessmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        group = access.get_or_404(access.groups_for(request.user), d.pop("group_id"))
        assessment = services_assess.create_assessment(request.user, group, d)
        return Response(assessment_payload(_assessments().get(pk=assessment.pk)), status=201)


class AssessmentDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.assessments.update", "DELETE": "education.assessments.archive"}
        return [HasPerm(write.get(self.request.method, "education.assessments.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(assessment_payload(_assessment(request, pk)))

    @extend_schema(request=AssessmentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        assessment = _assessment(request, pk)
        ser = AssessmentPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_assess.update_assessment(request.user, assessment, dict(ser.validated_data))
        return Response(assessment_payload(_assessments().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_assess.archive_assessment(request.user, _assessment(request, pk))
        return Response(status=204)


class AssessmentPublishView(APIView):
    permission_classes = [HasPerm("education.assessments.update")]

    @extend_schema(responses={200: dict})
    def post(self, request, pk):
        services_assess.publish_assessment(request.user, _assessment(request, pk))
        return Response(assessment_payload(_assessments().get(pk=pk)))


class AssessmentGradesView(APIView):
    """GET - ведомость; PUT - ввод оценок по группе одним запросом (всё или ничего)."""

    def get_permissions(self):
        return _perm(self.request, "education.grades.view", "education.grades.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        assessment = _assessment(request, pk)
        qs = _grades().filter(assessment=assessment, pk__in=access.grades_for(request.user).values("pk"))
        return Response(
            {
                "assessment": assessment_payload(assessment),
                "grades": [
                    grade_payload(g) for g in qs.order_by("enrollment__student__person__last_name", "id")
                ],
            }
        )

    @extend_schema(request=GradesBulkSerializer, responses={200: dict})
    def put(self, request, pk):
        assessment = _assessment(request, pk)
        ser = GradesBulkSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        items = [{**i, "enrollment_id": i["enrollment_id"]} for i in ser.validated_data["grades"]]
        services_assess.set_grades(request.user, assessment, items)
        return self.get(request, pk)


class GradesView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.grades.view", "education.grades.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _grades().filter(pk__in=access.grades_for(request.user).values("pk"))
        qs = _uuid_filter(request, qs, "assessment", "assessment_id")
        qs = _uuid_filter(request, qs, "student", "enrollment__student_id")
        qs = _uuid_filter(request, qs, "group", "assessment__group_id")
        return _paged(request, qs.order_by("-updated_at", "id"), grade_payload)

    @extend_schema(request=GradeCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = GradeCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        assessment = access.get_or_404(access.assessments_for(request.user), d.pop("assessment_id"))
        (grade,) = services_assess.set_grades(request.user, assessment, [d], create_only=True)
        return Response(grade_payload(_grades().get(pk=grade.pk)), status=201)


def _grade(request, pk):
    return access.get_or_404(_grades().filter(pk__in=access.grades_for(request.user).values("pk")), pk)


class GradeDetailView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.grades.view", "education.grades.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(grade_payload(_grade(request, pk)))

    @extend_schema(request=GradePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        grade = _grade(request, pk)
        ser = GradePatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        item = {
            "enrollment_id": grade.enrollment_id,
            "score": grade.score,
            "mark": grade.mark,
            "comment": grade.comment,
            **ser.validated_data,
        }
        services_assess.set_grades(request.user, grade.assessment, [item])
        return Response(grade_payload(_grades().get(pk=pk)))


class GradeHistoryView(APIView):
    permission_classes = [HasPerm("education.grades.view")]

    @extend_schema(responses={200: list})
    def get(self, request, pk):
        grade = _grade(request, pk)
        return Response([history_payload(h) for h in grade.history.all()])


class AssessmentTransitionView(APIView):
    permission_classes = [HasPerm("education.assessments.update")]

    @extend_schema(request=AssessmentTransitionSerializer, responses={200: dict})
    def post(self, request, pk):
        assessment = _assessment(request, pk)
        ser = AssessmentTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services_assess.transition_assessment(request.user, assessment, ser.validated_data["status"])
        return Response(assessment_payload(_assessments().get(pk=pk)))


def admission_payload(row):
    e, o = row["enrollment"], row["override"]
    return {
        "enrollment_id": e.pk,
        "student": {"id": e.student_id, "full_name": str(e.student.person)},
        "attendance_percent": row["attendance_percent"],
        "computed_admitted": row["computed_admitted"],
        "computed_reason": row["computed_reason"] or None,
        "override": {"admitted": o.admitted, "reason": o.reason, "decided_by_id": o.decided_by_id}
        if o
        else None,
        "admitted": row["admitted"],
    }


class AssessmentAdmissionView(APIView):
    """GET - ведомость допуска; PUT - решения менеджера (допуск вопреки правилу курса) с обязательной причиной."""

    def get_permissions(self):
        return _perm(self.request, "education.exams.view", "education.exams.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        assessment = _assessment(request, pk)
        access.require_in_branch(request.user, "education.exams.view", assessment.group.branch_id)
        services_exams.require_exam(assessment)
        minimum = assessment.group.course.min_attendance_percent
        rows = services_exams.admission_sheet(assessment)
        return Response(
            {
                "assessment": assessment_payload(assessment),
                "min_attendance_percent": minimum,
                "students": [admission_payload(r) for r in rows],
            }
        )

    @extend_schema(request=AdmissionDecisionSerializer, responses={200: dict})
    def put(self, request, pk):
        assessment = _assessment(request, pk)
        ser = AdmissionDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services_exams.decide_admission(
            request.user, assessment, [dict(i) for i in ser.validated_data["overrides"]]
        )
        return self.get(request, pk)


class AssessmentRetakeView(APIView):
    permission_classes = [HasPerm("education.assessments.create")]

    @extend_schema(request=RetakeSerializer, responses={201: dict})
    def post(self, request, pk):
        assessment = _assessment(request, pk)
        ser = RetakeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        retake = services_exams.create_retake(request.user, assessment, dict(ser.validated_data))
        return Response(assessment_payload(_assessments().get(pk=retake.pk)), status=201)


class GroupFinalGradesView(APIView):
    """Итоговая оценка считается только сервером по опубликованным контрольным точкам и их весам."""

    permission_classes = [HasPerm("education.grades.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        group = _group(request, pk)
        access.require_in_branch(request.user, "education.grades.view", group.branch_id)
        enrollments = list(
            access.enrollments_for(request.user)
            .filter(group=group)
            .select_related("student__person")
            .order_by("student__person__last_name", "student__person__first_name", "id")
        )
        result = services_exams.final_grades(group, enrollments)
        return Response(
            {
                "group_id": group.pk,
                "weights_total": result["weights_total"],
                "published_weights": result["published_weights"],
                "weights_complete": result["weights_complete"],
                "students": [
                    {
                        "enrollment_id": r["enrollment"].pk,
                        "student": {
                            "id": r["enrollment"].student_id,
                            "full_name": str(r["enrollment"].student.person),
                        },
                        "items": r["items"],
                        "final_percent": r["final_percent"],
                    }
                    for r in result["students"]
                ],
            }
        )
