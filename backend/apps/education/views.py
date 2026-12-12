from django.db.models import Count, Q
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, HasScopedPerm
from apps.common.exceptions import validation_error
from apps.common.filters import apply_ordering
from apps.common.pagination import StandardPagination
from apps.directory.normalize import normalize
from apps.directory.views import person_payload

from . import access, services
from .models import Course, Enrollment, EnrollmentStatus, Group, Student
from .serializers import (
    CourseSerializer,
    EnrollmentCloseSerializer,
    EnrollmentCreateSerializer,
    GroupCreateSerializer,
    GroupPatchSerializer,
    GroupTransitionSerializer,
    StudentCreateSerializer,
    StudentPatchSerializer,
    StudentTransitionSerializer,
)

ACTIVE = Q(enrollments__status=EnrollmentStatus.ACTIVE, enrollments__is_deleted=False)


def _perm(request, read, write, methods=("GET",), plain_write=False):
    """`plain_write` - общий для организации справочник (курсы): право, выданное лишь на филиал, не годится."""
    if request.method in methods:
        return [HasScopedPerm(read)()]
    return [(HasPerm if plain_write else HasScopedPerm)(write)()]


def _paged(request, qs, build):
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response([build(x) for x in page])


def _uuid_filter(request, qs, param, field):
    value = request.query_params.get(param)
    if value:
        try:
            return qs.filter(**{field: value})
        except Exception:  # noqa: BLE001 - некорректный UUID превращается в 400 общим обработчиком
            raise validation_error({param: ["Некорректное значение."]})
    return qs


# ------------------------------------------------------------------ payloads
def student_payload(s, full=False):
    data = {
        "id": s.pk,
        "person_id": s.person_id,
        "full_name": str(s.person),
        "birth_date": s.person.birth_date,
        "phones": [c.value for c in s.person.contacts.all() if c.kind == "phone" and not c.is_deleted],
        "branch": {"id": s.branch_id, "name": s.branch.name},
        "status": s.status,
        "source": s.source,
        "created_at": s.created_at,
    }
    if full:
        data["person"] = person_payload(s.person)
        data["note"] = s.note
        data["history"] = [
            {
                "from_status": h.from_status or None,
                "to_status": h.to_status,
                "reason": h.reason,
                "created_at": h.created_at,
            }
            for h in s.history.all()
        ]
        data["enrollments"] = [enrollment_payload(e) for e in s.enrollments.all() if not e.is_deleted]
    return data


def course_payload(c):
    return {
        "id": c.pk,
        "name": c.name,
        "description": c.description,
        "duration_hours": c.duration_hours,
        "base_price": c.base_price,
        "is_active": c.is_active,
        "min_attendance_percent": c.min_attendance_percent,
    }


def group_payload(g):
    taken = getattr(g, "taken", None)
    if taken is None:
        taken = g.enrollments.filter(status=EnrollmentStatus.ACTIVE).count()
    return {
        "id": g.pk,
        "name": g.name,
        "course": {"id": g.course_id, "name": g.course.name},
        "branch": {"id": g.branch_id, "name": g.branch.name},
        "capacity": g.capacity,
        "taken": taken,
        "free": max(g.capacity - taken, 0),
        "start_date": g.start_date,
        "end_date": g.end_date,
        "status": g.status,
        "curator_id": g.curator_id,
        "program_id": g.program_id,
    }


def enrollment_payload(e):
    return {
        "id": e.pk,
        "student": {"id": e.student_id, "full_name": str(e.student.person)},
        "group": {"id": e.group_id, "name": e.group.name},
        "status": e.status,
        "start_date": e.start_date,
        "end_date": e.end_date,
        "price": e.price,
        "note": e.note,
    }


def _students():
    return Student.objects.select_related("person", "branch").prefetch_related("person__contacts")


def _student_detail():
    return _students().prefetch_related("history", "enrollments__group", "enrollments__student__person")


def _groups():
    return Group.objects.select_related("course", "branch").annotate(
        taken=Count("enrollments", filter=ACTIVE)
    )


def _enrollments():
    return Enrollment.objects.select_related("student__person", "group")


# ------------------------------------------------------------------ студенты
class StudentsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.students.view", "education.students.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = access.students_for(request.user)
        qs = _students().filter(pk__in=qs.values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        qs = _uuid_filter(request, qs, "group", "enrollments__group_id")
        for word in (p.get("search") or "").split():
            q = (
                Q(person__last_name__icontains=word)
                | Q(person__first_name__icontains=word)
                | Q(person__middle_name__icontains=word)
            )
            digits = normalize("phone", word)
            if len(digits) >= 5 and len(digits) >= len(word) - 2:
                q |= Q(
                    person__contacts__value_normalized__contains=digits, person__contacts__is_deleted=False
                )
            qs = qs.filter(q)
        qs = apply_ordering(
            qs.distinct(),
            p.get("ordering"),
            {
                "name": (["person__last_name", "person__first_name", "id"], ["-person__last_name", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "-created_at",
        )
        return _paged(request, qs, student_payload)

    @extend_schema(request=StudentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = StudentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {k: (str(v) if k.endswith("_id") else v) for k, v in ser.validated_data.items()}
        student = services.create_student(request.user, data)
        return Response(student_payload(_student_detail().get(pk=student.pk), full=True), status=201)


def _student(request, pk):
    return access.get_or_404(
        _student_detail().filter(pk__in=access.students_for(request.user).values("pk")), pk
    )


class StudentDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.students.update", "DELETE": "education.students.archive"}
        return [HasScopedPerm(write.get(self.request.method, "education.students.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(student_payload(_student(request, pk), full=True))

    @extend_schema(request=StudentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        student = _student(request, pk)
        ser = StudentPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_student(request.user, student, ser.validated_data)
        return Response(student_payload(_student_detail().get(pk=pk), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_student(request.user, _student(request, pk))
        return Response(status=204)


class StudentTransitionView(APIView):
    permission_classes = [HasScopedPerm("education.students.update")]

    @extend_schema(request=StudentTransitionSerializer, responses={200: dict})
    def post(self, request, pk):
        student = _student(request, pk)
        ser = StudentTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.transition_student(
            request.user, student, ser.validated_data["status"], ser.validated_data["reason"]
        )
        return Response(student_payload(_student_detail().get(pk=pk), full=True))


# ------------------------------------------------------------------ курсы
class CoursesView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.courses.view", "education.courses.manage", plain_write=True)

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = Course.objects.all()
        if request.query_params.get("active") in ("1", "true"):
            qs = qs.filter(is_active=True)
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(name__icontains=search)
        return _paged(request, qs.order_by("name"), course_payload)

    @extend_schema(request=CourseSerializer, responses={201: dict})
    def post(self, request):
        ser = CourseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            course_payload(services.create_course(request.user, dict(ser.validated_data))), status=201
        )


class CourseDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [HasPerm("education.courses.manage")()]
        return [HasScopedPerm("education.courses.view")()]

    def _get(self, pk):
        return access.get_or_404(Course.objects.all(), pk)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(course_payload(self._get(pk)))

    @extend_schema(request=CourseSerializer, responses={200: dict})
    def patch(self, request, pk):
        ser = CourseSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(
            course_payload(services.update_course(request.user, self._get(pk), dict(ser.validated_data)))
        )

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_course(request.user, self._get(pk))
        return Response(status=204)


# ------------------------------------------------------------------ группы
def _group(request, pk):
    return access.get_or_404(_groups().filter(pk__in=access.groups_for(request.user).values("pk")), pk)


class GroupsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.groups.view", "education.groups.manage")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _groups().filter(pk__in=access.groups_for(request.user).values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        qs = _uuid_filter(request, qs, "course", "course_id")
        return _paged(request, qs.order_by("name", "id"), group_payload)

    @extend_schema(request=GroupCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = GroupCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {
            k: (str(v) if k.endswith("_id") and v is not None else v) for k, v in ser.validated_data.items()
        }
        group = services.create_group(request.user, data)
        return Response(group_payload(_groups().get(pk=group.pk)), status=201)


class GroupDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.groups.manage", "DELETE": "education.groups.manage"}
        return [HasScopedPerm(write.get(self.request.method, "education.groups.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(group_payload(_group(request, pk)))

    @extend_schema(request=GroupPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        group = _group(request, pk)
        ser = GroupPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_group(request.user, group, dict(ser.validated_data))
        return Response(group_payload(_groups().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_group(request.user, _group(request, pk))
        return Response(status=204)


class GroupTransitionView(APIView):
    permission_classes = [HasScopedPerm("education.groups.manage")]

    @extend_schema(request=GroupTransitionSerializer, responses={200: dict})
    def post(self, request, pk):
        group = _group(request, pk)
        ser = GroupTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.transition_group(request.user, group, ser.validated_data["status"])
        return Response(group_payload(_groups().get(pk=pk)))


class GroupStudentsView(APIView):
    permission_classes = [HasScopedPerm("education.enrollments.view")]

    @extend_schema(responses={200: list})
    def get(self, request, pk):
        group = _group(request, pk)
        qs = access.enrollments_for(request.user).filter(group=group)
        return Response([enrollment_payload(e) for e in _enrollments().filter(pk__in=qs.values("pk"))])


# ------------------------------------------------------------------ зачисления
class EnrollmentsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.enrollments.view", "education.enrollments.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _enrollments().filter(pk__in=access.enrollments_for(request.user).values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        qs = _uuid_filter(request, qs, "group", "group_id")
        qs = _uuid_filter(request, qs, "student", "student_id")
        return _paged(request, qs.order_by("-start_date", "id"), enrollment_payload)

    @extend_schema(request=EnrollmentCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = EnrollmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        student = access.get_or_404(access.students_for(request.user), d.pop("student_id"))
        group = access.get_or_404(access.groups_for(request.user), d.pop("group_id"))
        enrollment = services.enroll(request.user, student, group, d)
        return Response(enrollment_payload(_enrollments().get(pk=enrollment.pk)), status=201)


class EnrollmentCloseView(APIView):
    permission_classes = [HasScopedPerm("education.enrollments.manage")]

    @extend_schema(request=EnrollmentCloseSerializer, responses={200: dict})
    def post(self, request, pk):
        enrollment = access.get_or_404(access.enrollments_for(request.user), pk)
        ser = EnrollmentCloseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.close_enrollment(request.user, enrollment, ser.validated_data["status"])
        return Response(enrollment_payload(_enrollments().get(pk=pk)))
