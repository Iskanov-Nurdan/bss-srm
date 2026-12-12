from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, HasScopedPerm

from . import access, services_programs
from .models import Program
from .serializers import ProgramCreateSerializer, ProgramPatchSerializer
from .views import _paged, _perm


def program_payload(p):
    return {
        "id": p.pk,
        "name": p.name,
        "description": p.description,
        "duration_hours": p.duration_hours,
        "completion_rules": p.completion_rules,
        "is_active": p.is_active,
        "courses": [
            {
                "course": {"id": pc.course_id, "name": pc.course.name},
                "position": pc.position,
                "is_required": pc.is_required,
            }
            for pc in p.program_courses.all()
        ],
        "open_groups": sum(g.status in ("planned", "active") for g in p.groups.all() if not g.is_deleted),
    }


def _programs():
    return Program.objects.prefetch_related("program_courses__course", "groups")


def _program(pk):
    return access.get_or_404(_programs(), pk)


class ProgramsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.programs.view", "education.programs.create", plain_write=True)

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _programs()
        p = request.query_params
        if p.get("is_active") in ("1", "true", "0", "false"):
            qs = qs.filter(is_active=p["is_active"] in ("1", "true"))
        if p.get("search"):
            qs = qs.filter(name__icontains=p["search"].strip())
        return _paged(request, qs.order_by("name", "id"), program_payload)

    @extend_schema(request=ProgramCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = ProgramCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        program = services_programs.create_program(request.user, _clean(ser.validated_data))
        return Response(program_payload(_programs().get(pk=program.pk)), status=201)


def _clean(data):
    data = dict(data)
    if "courses" in data:
        data["courses"] = [{**c, "course_id": c["course_id"]} for c in data["courses"]]
    return data


class ProgramDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.programs.update", "DELETE": "education.programs.archive"}
        if self.request.method in write:
            return [HasPerm(write[self.request.method])()]
        return [HasScopedPerm("education.programs.view")()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(program_payload(_program(pk)))

    @extend_schema(request=ProgramPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        program = _program(pk)
        ser = ProgramPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_programs.update_program(request.user, program, _clean(ser.validated_data))
        return Response(program_payload(_programs().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_programs.archive_program(request.user, _program(pk))
        return Response(status=204)


class ProgramProgressView(APIView):
    """Прогресс студента по программе: `?student=<id>`; студент должен быть виден пользователю."""

    permission_classes = [HasScopedPerm("education.programs.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        from apps.common.exceptions import validation_error

        program = _program(pk)
        student_id = request.query_params.get("student")
        if not student_id:
            raise validation_error({"student": ["Укажите студента."]})
        student = access.get_or_404(access.students_for(request.user), student_id)
        return Response(
            {
                "program_id": program.pk,
                "student": {"id": student.pk, "full_name": str(student.person)},
                **services_programs.progress(program, student),
            }
        )
