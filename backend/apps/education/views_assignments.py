import uuid

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm as HasPerm
from apps.common import storage
from apps.common.exceptions import not_found, validation_error
from apps.common.files import validate_upload

from . import access
from . import services_assignments as svc
from .models import AssignmentFile, SubmissionFile
from .serializers import (
    AssignmentCreateSerializer,
    AssignmentPatchSerializer,
    ReviewSerializer,
    SubmitSerializer,
)
from .views import _paged, _perm, _uuid_filter


def file_payload(f, url):
    return {
        "id": f.pk,
        "filename": f.original_filename,
        "mime_type": f.mime_type,
        "size": f.size,
        "created_at": f.created_at,
        "download_url": url,
    }


def assignment_payload(a):
    return {
        "id": a.pk,
        "group_id": a.group_id,
        "lesson_id": a.lesson_id,
        "title": a.title,
        "description": a.description,
        "due_at": a.due_at,
        "max_score": a.max_score,
        "created_at": a.created_at,
        "files": [
            file_payload(f, f"/api/v1/assignments/{a.pk}/files/{f.pk}/download/") for f in a.files.all()
        ],
    }


def submission_payload(s):
    due = s.assignment.due_at
    return {
        "id": s.pk,
        "assignment_id": s.assignment_id,
        "enrollment_id": s.enrollment_id,
        "student": {"id": s.enrollment.student_id, "full_name": str(s.enrollment.student.person)},
        "status": s.status,
        "attempt": s.attempt,
        "text": s.text,
        "submitted_at": s.submitted_at,
        "is_late": bool(due and s.submitted_at > due),
        "score": s.score,
        "feedback": s.feedback,
        "reviewed_at": s.reviewed_at,
        "files": [
            {**file_payload(f, f"/api/v1/submissions/{s.pk}/files/{f.pk}/download/"), "attempt": f.attempt}
            for f in s.files.all()
        ],
    }


def _assignments(user):
    return access.assignments_for(user).select_related("group").prefetch_related("files")


def _assignment(request, pk):
    return access.get_or_404(_assignments(request.user), pk)


def _submissions(user):
    return (
        access.submissions_for(user)
        .select_related("assignment", "enrollment__student__person")
        .prefetch_related("files")
    )


def _one_file(request, field="file"):
    f = request.FILES.get(field)
    if f is None:
        raise validation_error({field: ["Файл не передан."]})
    return f


class AssignmentsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.assignments.view", "education.assignments.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _uuid_filter(request, _assignments(request.user), "group", "group_id")
        qs = _uuid_filter(request, qs, "lesson", "lesson_id")
        return _paged(request, qs.order_by("-created_at", "id"), assignment_payload)

    @extend_schema(request=AssignmentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = AssignmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        group = access.get_or_404(access.groups_for(request.user), data.pop("group_id"))
        a = svc.create_assignment(request.user, group, {**data, "lesson_id": data.get("lesson_id")})
        return Response(assignment_payload(_assignments(request.user).get(pk=a.pk)), status=201)


class AssignmentDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.assignments.update", "DELETE": "education.assignments.archive"}
        return [HasPerm(write.get(self.request.method, "education.assignments.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(assignment_payload(_assignment(request, pk)))

    @extend_schema(request=AssignmentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        a = _assignment(request, pk)
        ser = AssignmentPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        svc.update_assignment(request.user, a, dict(ser.validated_data))
        return Response(assignment_payload(_assignments(request.user).get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        svc.archive_assignment(request.user, _assignment(request, pk))
        return Response(status=204)


class AssignmentFilesView(APIView):
    permission_classes = [HasPerm("education.assignments.update")]

    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
            }
        },
        responses={201: dict},
    )
    def post(self, request, pk):
        a = _assignment(request, pk)
        f = _one_file(request)
        info = validate_upload(f)
        key = f"education/assignments/{a.pk}/{uuid.uuid4()}"
        with storage.UploadGuard() as guard:
            guard.put(key, f)
            row = svc.add_assignment_file(request.user, a, key, info)
        return Response(file_payload(row, f"/api/v1/assignments/{a.pk}/files/{row.pk}/download/"), status=201)


class AssignmentFileDetailView(APIView):
    def get_permissions(self):
        perm = (
            "education.assignments.update"
            if self.request.method == "DELETE"
            else "education.assignments.view"
        )
        return [HasPerm(perm)()]

    def _file(self, request, pk, file_id):
        a = _assignment(request, pk)
        f = AssignmentFile.objects.filter(pk=file_id, assignment=a).first()
        if f is None:
            raise not_found()
        return a, f

    @extend_schema(responses={204: None})
    def delete(self, request, pk, file_id):
        a, f = self._file(request, pk, file_id)
        key = svc.remove_assignment_file(request.user, a, f)
        storage.delete(key)
        return Response(status=204)


class AssignmentFileDownloadView(AssignmentFileDetailView):
    http_method_names = ["get", "head", "options"]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk, file_id):
        a, f = self._file(request, pk, file_id)
        svc.log_assignment_download(request.user, a, f)
        return storage.stream_file(
            user_id=request.user.pk,
            key=f.storage_key,
            filename=f.original_filename,
            mime=f.mime_type,
            size=f.size,
        )


class AssignmentSubmitView(APIView):
    """Преподаватель вносит сдачу студента: multipart, поля enrollment_id, text, files[]."""

    permission_classes = [HasPerm("education.assignments.update")]

    @extend_schema(request={"multipart/form-data": dict}, responses={201: dict})
    def post(self, request, pk):
        a = _assignment(request, pk)
        ser = SubmitSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        files = request.FILES.getlist("files")
        infos = [(f, validate_upload(f)) for f in files]
        with storage.UploadGuard() as guard:
            uploads = []
            for f, info in infos:
                key = f"education/submissions/{a.pk}/{uuid.uuid4()}"
                guard.put(key, f)
                uploads.append((key, info))
            sub = svc.submit(
                request.user, a, ser.validated_data["enrollment_id"], ser.validated_data.get("text"), uploads
            )
        return Response(submission_payload(_submissions(request.user).get(pk=sub.pk)), status=201)


class SubmissionsView(APIView):
    permission_classes = [HasPerm("education.assignments.view")]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _uuid_filter(request, _submissions(request.user), "assignment", "assignment_id")
        qs = _uuid_filter(request, qs, "enrollment", "enrollment_id")
        status = request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        return _paged(request, qs.order_by("-submitted_at", "id"), submission_payload)


class SubmissionDetailView(APIView):
    permission_classes = [HasPerm("education.assignments.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(submission_payload(access.get_or_404(_submissions(request.user), pk)))


class SubmissionReviewView(APIView):
    permission_classes = [HasPerm("education.assignments.update")]

    @extend_schema(request=ReviewSerializer, responses={200: dict})
    def post(self, request, pk):
        sub = access.get_or_404(_submissions(request.user), pk)
        ser = ReviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        svc.review(request.user, sub, d["action"], d.get("feedback"), d.get("score"))
        return Response(submission_payload(_submissions(request.user).get(pk=pk)))


class SubmissionFileDownloadView(APIView):
    permission_classes = [HasPerm("education.assignments.view")]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk, file_id):
        sub = access.get_or_404(_submissions(request.user), pk)
        f = SubmissionFile.objects.filter(pk=file_id, submission=sub).first()
        if f is None:
            raise not_found()
        svc.log_submission_download(request.user, sub, f)
        return storage.stream_file(
            user_id=request.user.pk,
            key=f.storage_key,
            filename=f.original_filename,
            mime=f.mime_type,
            size=f.size,
        )
