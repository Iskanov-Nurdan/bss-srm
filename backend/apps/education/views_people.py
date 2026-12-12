from django.db.models import DurationField, ExpressionWrapper, F, Q, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm as HasPerm
from apps.common.filters import apply_ordering
from apps.directory.normalize import normalize
from apps.directory.views import person_payload

from . import access, services_people
from .models import Guardian, GuardianLink, Lesson, LessonStatus, Room, Teacher
from .serializers import (
    GuardianCreateSerializer,
    GuardianLinkCreateSerializer,
    GuardianLinkPatchSerializer,
    RoomCreateSerializer,
    RoomPatchSerializer,
    TeacherCreateSerializer,
    TeacherPatchSerializer,
)
from .views import _paged, _perm, _uuid_filter


def _search_person(qs, request, prefix="person"):
    for word in (request.query_params.get("search") or "").split():
        q = (
            Q(**{f"{prefix}__last_name__icontains": word})
            | Q(**{f"{prefix}__first_name__icontains": word})
            | Q(**{f"{prefix}__middle_name__icontains": word})
        )
        digits = normalize("phone", word)
        if len(digits) >= 5 and len(digits) >= len(word) - 2:
            q |= Q(
                **{
                    f"{prefix}__contacts__value_normalized__contains": digits,
                    f"{prefix}__contacts__is_deleted": False,
                }
            )
        qs = qs.filter(q)
    return qs


def _phones(person):
    return [c.value for c in person.contacts.all() if c.kind == "phone" and not c.is_deleted]


def _parse_dt(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    from django.utils.dateparse import parse_datetime

    from apps.common.exceptions import validation_error

    value = parse_datetime(raw)
    if value is None or value.tzinfo is None:
        raise validation_error({name: ["Формат: ISO 8601 с часовым поясом."]})
    return value


# ------------------------------------------------------------------ преподаватели
def teacher_payload(t, full=False):
    data = {
        "id": t.pk,
        "person_id": t.person_id,
        "full_name": str(t.person),
        "phones": _phones(t.person),
        "employee_id": t.employee_id,
        "kind": t.kind,
        "qualification": t.qualification,
        "is_active": t.is_active,
        "held_lessons": getattr(t, "held_lessons", None),
        "held_hours": round(t.held_seconds.total_seconds() / 3600, 2)
        if getattr(t, "held_seconds", None)
        else (0 if getattr(t, "held_lessons", None) is not None else None),
    }
    if full:
        data["person"] = person_payload(t.person)
    return data


def _teachers(request):
    """Нагрузка - из проведённых занятий (за период `period_from`/`period_to`, если задан)."""
    period = Q(lessons__status=LessonStatus.HELD, lessons__is_deleted=False)
    start, end = _parse_dt(request, "period_from"), _parse_dt(request, "period_to")
    if start:
        period &= Q(lessons__starts_at__gte=start)
    if end:
        period &= Q(lessons__starts_at__lt=end)
    from django.db.models import Count

    return (
        Teacher.objects.select_related("person")
        .prefetch_related("person__contacts")
        .annotate(
            held_lessons=Count("lessons", filter=period),
            held_seconds=Sum(
                ExpressionWrapper(
                    F("lessons__ends_at") - F("lessons__starts_at"), output_field=DurationField()
                ),
                filter=period,
            ),
        )
    )


def _free_teachers(request, qs):
    """`free_from`/`free_to`: преподаватели без занятий в этот промежуток (подбор замены)."""
    start, end = _parse_dt(request, "free_from"), _parse_dt(request, "free_to")
    if start and end:
        busy = Lesson.objects.filter(
            status__in=["planned", "held"], starts_at__lt=end, ends_at__gt=start
        ).values("teacher_id")
        qs = qs.filter(is_active=True).exclude(pk__in=busy)
    return qs


class TeachersView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.teachers.view", "education.teachers.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _teachers(request).filter(pk__in=access.teachers_for(request.user).values("pk"))
        p = request.query_params
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("is_active") in ("1", "true", "0", "false"):
            qs = qs.filter(is_active=p["is_active"] in ("1", "true"))
        qs = qs.filter(
            pk__in=_search_person(Teacher.objects.all(), request).values("pk")
        )  # поиск до агрегатов
        qs = _free_teachers(request, qs)
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "name": (["person__last_name", "person__first_name", "id"], ["-person__last_name", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "name",
        )
        return _paged(request, qs, teacher_payload)

    @extend_schema(request=TeacherCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = TeacherCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {
            k: (str(v) if k.endswith("_id") and v is not None else v) for k, v in ser.validated_data.items()
        }
        teacher = services_people.create_teacher(request.user, data)
        return Response(teacher_payload(_teachers(request).get(pk=teacher.pk), full=True), status=201)


def _teacher(request, pk):
    return access.get_or_404(
        _teachers(request).filter(pk__in=access.teachers_for(request.user).values("pk")), pk
    )


class TeacherDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.teachers.update", "DELETE": "education.teachers.archive"}
        return [HasPerm(write.get(self.request.method, "education.teachers.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(teacher_payload(_teacher(request, pk), full=True))

    @extend_schema(request=TeacherPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        teacher = _teacher(request, pk)
        ser = TeacherPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_people.update_teacher(request.user, teacher, dict(ser.validated_data))
        return Response(teacher_payload(_teachers(request).get(pk=pk), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_people.archive_teacher(request.user, _teacher(request, pk))
        return Response(status=204)


# ------------------------------------------------------------------ представители
def link_payload(link):
    return {
        "id": link.pk,
        "guardian": {"id": link.guardian_id, "full_name": str(link.guardian.person)},
        "student": {"id": link.student_id, "full_name": str(link.student.person)},
        "relation": link.relation,
        "is_primary": link.is_primary,
        "can_pay": link.can_pay,
        "can_view_grades": link.can_view_grades,
        "consent_document_id": link.consent_document_id,
        "revoked_at": link.revoked_at,
        "created_at": link.created_at,
    }


def guardian_payload(g, full=False):
    data = {
        "id": g.pk,
        "person_id": g.person_id,
        "full_name": str(g.person),
        "phones": _phones(g.person),
        "has_portal_account": g.user_id is not None,
        "students": [
            {"id": link.student_id, "full_name": str(link.student.person), "link_id": link.pk}
            for link in g.links.all()
            if not link.is_deleted
        ],
    }
    if full:
        data["person"] = person_payload(g.person)
        data["links"] = [link_payload(link) for link in g.links.all() if not link.is_deleted]
    return data


def _guardians():
    return Guardian.objects.select_related("person").prefetch_related(
        "person__contacts", "links__student__person", "links__guardian__person"
    )


def _guardian(request, pk):
    return access.get_or_404(_guardians().filter(pk__in=access.guardians_for(request.user).values("pk")), pk)


class GuardiansView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.guardians.view", "education.guardians.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _guardians().filter(pk__in=access.guardians_for(request.user).values("pk"))
        qs = _uuid_filter(request, qs, "student", "links__student_id")
        qs = _search_person(qs, request).distinct().order_by("person__last_name", "person__first_name", "id")
        return _paged(request, qs, guardian_payload)

    @extend_schema(request=GuardianCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = GuardianCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {k: (str(v) if k.endswith("_id") else v) for k, v in ser.validated_data.items()}
        guardian = services_people.create_guardian(request.user, data)
        return Response(guardian_payload(_guardians().get(pk=guardian.pk), full=True), status=201)


class GuardianDetailView(APIView):
    def get_permissions(self):
        write = {"DELETE": "education.guardians.archive"}
        return [HasPerm(write.get(self.request.method, "education.guardians.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(guardian_payload(_guardian(request, pk), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_people.archive_guardian(request.user, _guardian(request, pk))
        return Response(status=204)


def _links():
    return GuardianLink.objects.select_related("guardian__person", "student__person")


def _links_for(user):
    visible_guardians = access.guardians_for(user).values("pk")
    visible_students = access.students_for(user).values("pk")
    return _links().filter(guardian_id__in=visible_guardians, student_id__in=visible_students)


class GuardianLinksView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.guardians.view", "education.guardians.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _links_for(request.user)
        qs = _uuid_filter(request, qs, "student", "student_id")
        qs = _uuid_filter(request, qs, "guardian", "guardian_id")
        return _paged(request, qs.order_by("-is_primary", "created_at", "id"), link_payload)

    @extend_schema(request=GuardianLinkCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = GuardianLinkCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        guardian = access.get_or_404(access.guardians_for(request.user), d.pop("guardian_id"))
        student = access.get_or_404(access.students_for(request.user), d.pop("student_id"))
        if d.get("consent_document_id") is not None:
            d["consent_document_id"] = str(d["consent_document_id"])
        link = services_people.create_link(request.user, guardian, student, d)
        return Response(link_payload(_links().get(pk=link.pk)), status=201)


class GuardianLinkDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.guardians.update", "DELETE": "education.guardians.archive"}
        return [HasPerm(write.get(self.request.method, "education.guardians.view"))()]

    def _get(self, request, pk):
        return access.get_or_404(_links_for(request.user), pk)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(link_payload(self._get(request, pk)))

    @extend_schema(request=GuardianLinkPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        link = self._get(request, pk)
        ser = GuardianLinkPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        if d.get("consent_document_id") is not None:
            d["consent_document_id"] = str(d["consent_document_id"])
        services_people.update_link(request.user, link, d)
        return Response(link_payload(_links().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_people.revoke_link(request.user, self._get(request, pk))
        return Response(status=204)


# ------------------------------------------------------------------ аудитории
def room_payload(r):
    return {
        "id": r.pk,
        "branch": {"id": r.branch_id, "name": r.branch.name},
        "name": r.name,
        "kind": r.kind,
        "capacity": r.capacity,
        "equipment": r.equipment,
        "is_active": r.is_active,
    }


def _rooms():
    return Room.objects.select_related("branch")


def _room(request, pk):
    return access.get_or_404(_rooms().filter(pk__in=access.rooms_for(request.user).values("pk")), pk)


class RoomsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.classrooms.view", "education.classrooms.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _rooms().filter(pk__in=access.rooms_for(request.user).values("pk"))
        p = request.query_params
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("is_active") in ("1", "true", "0", "false"):
            qs = qs.filter(is_active=p["is_active"] in ("1", "true"))
        if (p.get("capacity_min") or "").isdigit():
            qs = qs.filter(capacity__gte=int(p["capacity_min"]))
        start, end = _parse_dt(request, "free_from"), _parse_dt(request, "free_to")
        if start and end:  # «свободна на промежуток»: нет живых занятий, пересекающих его
            busy = Lesson.objects.filter(
                status__in=["planned", "held"], starts_at__lt=end, ends_at__gt=start, room__isnull=False
            ).values("room_id")
            qs = qs.filter(is_active=True).exclude(pk__in=busy)
        if p.get("search"):
            qs = qs.filter(name__icontains=p["search"].strip())
        return _paged(request, qs.order_by("name", "id"), room_payload)

    @extend_schema(request=RoomCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = RoomCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {k: (str(v) if k.endswith("_id") else v) for k, v in ser.validated_data.items()}
        room = services_people.create_room(request.user, data)
        return Response(room_payload(_rooms().get(pk=room.pk)), status=201)


class RoomDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.classrooms.update", "DELETE": "education.classrooms.archive"}
        return [HasPerm(write.get(self.request.method, "education.classrooms.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(room_payload(_room(request, pk)))

    @extend_schema(request=RoomPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        room = _room(request, pk)
        ser = RoomPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_people.update_room(request.user, room, dict(ser.validated_data))
        return Response(room_payload(_rooms().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_people.archive_room(request.user, _room(request, pk))
        return Response(status=204)
