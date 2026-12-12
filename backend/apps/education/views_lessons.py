from django.db.models import Count, Q
from django.utils.dateparse import parse_date
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm as HasPerm
from apps.common.exceptions import validation_error

from . import access, services_assess, services_lessons
from .models import AttendanceStatus, Lesson, LessonAttendance, LessonSchedule
from .serializers import (
    AttendanceBulkSerializer,
    AttendanceCreateSerializer,
    AttendancePatchSerializer,
    GenerateLessonsSerializer,
    LessonCancelSerializer,
    LessonCreateSerializer,
    LessonHoldSerializer,
    LessonPatchSerializer,
    LessonRescheduleSerializer,
    ScheduleCreateSerializer,
    SchedulePatchSerializer,
)
from .views import _group, _paged, _perm, _uuid_filter


def _ids(data):
    return {k: (str(v) if k.endswith("_id") and v is not None else v) for k, v in data.items()}


def _date_param(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    value = parse_date(raw)
    if value is None:
        raise validation_error({name: ["Формат: ГГГГ-ММ-ДД."]})
    return value


# ------------------------------------------------------------------ расписание
def schedule_payload(s):
    return {
        "id": s.pk,
        "group": {"id": s.group_id, "name": s.group.name},
        "weekday": s.weekday,
        "start_time": s.start_time,
        "end_time": s.end_time,
        "room": {"id": s.room_id, "name": s.room.name} if s.room_id else None,
        "teacher": {"id": s.teacher_id, "full_name": str(s.teacher.person)} if s.teacher_id else None,
        "valid_from": s.valid_from,
        "valid_to": s.valid_to,
    }


def _schedules():
    return LessonSchedule.objects.select_related("group", "room", "teacher__person")


def _schedule(request, pk):
    return access.get_or_404(_schedules().filter(pk__in=access.schedules_for(request.user).values("pk")), pk)


class SchedulesView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.schedules.view", "education.schedules.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _schedules().filter(pk__in=access.schedules_for(request.user).values("pk"))
        qs = _uuid_filter(request, qs, "group", "group_id")
        qs = _uuid_filter(request, qs, "teacher", "teacher_id")
        qs = _uuid_filter(request, qs, "room", "room_id")
        return _paged(request, qs.order_by("group__name", "weekday", "start_time", "id"), schedule_payload)

    @extend_schema(request=ScheduleCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = ScheduleCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        access.get_or_404(access.groups_for(request.user), data["group_id"])
        schedule = services_lessons.create_schedule(request.user, _ids(data))
        return Response(schedule_payload(_schedules().get(pk=schedule.pk)), status=201)


class ScheduleDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.schedules.update", "DELETE": "education.schedules.archive"}
        return [HasPerm(write.get(self.request.method, "education.schedules.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(schedule_payload(_schedule(request, pk)))

    @extend_schema(request=SchedulePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        schedule = _schedule(request, pk)
        ser = SchedulePatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_lessons.update_schedule(request.user, schedule, _ids(ser.validated_data))
        return Response(schedule_payload(_schedules().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_lessons.archive_schedule(request.user, _schedule(request, pk))
        return Response(status=204)


class GroupGenerateLessonsView(APIView):
    permission_classes = [HasPerm("education.schedules.create")]

    @extend_schema(request=GenerateLessonsSerializer, responses={200: dict})
    def post(self, request, pk):
        group = _group(request, pk)
        ser = GenerateLessonsSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        result = services_lessons.generate_lessons(
            request.user, group, ser.validated_data.get("date_from"), ser.validated_data.get("date_to")
        )
        result["conflicts"] = [{**c, "schedule_id": c["schedule_id"]} for c in result["conflicts"]]
        return Response(result)


# ------------------------------------------------------------------ занятия
def lesson_payload(lesson):
    return {
        "id": lesson.pk,
        "group": {"id": lesson.group_id, "name": lesson.group.name},
        "schedule_id": lesson.schedule_id,
        "starts_at": lesson.starts_at,
        "ends_at": lesson.ends_at,
        "room": {"id": lesson.room_id, "name": lesson.room.name} if lesson.room_id else None,
        "teacher": {"id": lesson.teacher_id, "full_name": str(lesson.teacher.person)},
        "substitute_for": (
            {"id": lesson.substitute_for_id, "full_name": str(lesson.substitute_for.person)}
            if lesson.substitute_for_id
            else None
        ),
        "topic": lesson.topic,
        "status": lesson.status,
        "cancel_reason": lesson.cancel_reason or None,
        "rescheduled_from_id": lesson.rescheduled_from_id,
        "held_at": lesson.held_at,
    }


def _lessons():
    return Lesson.objects.select_related("group", "room", "teacher__person", "substitute_for__person")


def _lesson(request, pk):
    return access.get_or_404(_lessons().filter(pk__in=access.lessons_for(request.user).values("pk")), pk)


def _lesson_detail(lesson):
    return lesson_payload(_lessons().get(pk=lesson.pk))


class LessonsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.lessons.view", "education.lessons.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _lessons().filter(pk__in=access.lessons_for(request.user).values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        for param, field in (
            ("group", "group_id"),
            ("teacher", "teacher_id"),
            ("room", "room_id"),
            ("branch", "group__branch_id"),
        ):
            qs = _uuid_filter(request, qs, param, field)
        if p.get("date_from") or p.get("date_to"):
            from apps.timekeeping.services import day_bounds

            start, end = _date_param(request, "date_from"), _date_param(request, "date_to")
            if start:
                qs = qs.filter(starts_at__gte=day_bounds(start)[0])
            if end:
                qs = qs.filter(starts_at__lt=day_bounds(end)[1])
        return _paged(request, qs.order_by("starts_at", "id"), lesson_payload)

    @extend_schema(request=LessonCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = LessonCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        access.get_or_404(access.groups_for(request.user), ser.validated_data["group_id"])
        lesson = services_lessons.create_lesson(request.user, _ids(ser.validated_data))
        return Response(_lesson_detail(lesson), status=201)


class LessonDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "education.lessons.update", "DELETE": "education.lessons.archive"}
        return [HasPerm(write.get(self.request.method, "education.lessons.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(lesson_payload(_lesson(request, pk)))

    @extend_schema(request=LessonPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        lesson = _lesson(request, pk)
        ser = LessonPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services_lessons.update_lesson(request.user, lesson, _ids(ser.validated_data))
        return Response(lesson_payload(_lessons().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services_lessons.archive_lesson(request.user, _lesson(request, pk))
        return Response(status=204)


class LessonHoldView(APIView):
    permission_classes = [HasPerm("education.lessons.update")]

    @extend_schema(request=LessonHoldSerializer, responses={200: dict})
    def post(self, request, pk):
        lesson = _lesson(request, pk)
        ser = LessonHoldSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services_lessons.hold_lesson(request.user, lesson, ser.validated_data.get("topic"))
        return Response(lesson_payload(_lessons().get(pk=pk)))


class LessonCancelView(APIView):
    permission_classes = [HasPerm("education.lessons.update")]

    @extend_schema(request=LessonCancelSerializer, responses={200: dict})
    def post(self, request, pk):
        lesson = _lesson(request, pk)
        ser = LessonCancelSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services_lessons.cancel_lesson(request.user, lesson, ser.validated_data["reason"].strip())
        return Response(lesson_payload(_lessons().get(pk=pk)))


class LessonRescheduleView(APIView):
    permission_classes = [HasPerm("education.lessons.update")]

    @extend_schema(request=LessonRescheduleSerializer, responses={200: dict})
    def post(self, request, pk):
        lesson = _lesson(request, pk)
        ser = LessonRescheduleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        new = services_lessons.reschedule_lesson(request.user, lesson, _ids(ser.validated_data))
        return Response(_lesson_detail(new))


# ------------------------------------------------------------------ посещаемость
def attendance_payload(a):
    return {
        "id": a.pk,
        "lesson_id": a.lesson_id,
        "enrollment_id": a.enrollment_id,
        "student": {"id": a.enrollment.student_id, "full_name": str(a.enrollment.student.person)},
        "status": a.status,
        "note": a.note,
        "marked_at": a.marked_at,
    }


def _attendance():
    return LessonAttendance.objects.select_related("enrollment__student__person")


def _attendance_one(request, pk):
    return access.get_or_404(
        _attendance().filter(pk__in=access.attendance_for(request.user).values("pk")), pk
    )


class LessonAttendanceListView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.attendance.view", "education.attendance.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _attendance().filter(pk__in=access.attendance_for(request.user).values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        qs = _uuid_filter(request, qs, "lesson", "lesson_id")
        qs = _uuid_filter(request, qs, "group", "lesson__group_id")
        qs = _uuid_filter(request, qs, "student", "enrollment__student_id")
        return _paged(request, qs.order_by("-lesson__starts_at", "id"), attendance_payload)

    @extend_schema(request=AttendanceCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = AttendanceCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        lesson = access.get_or_404(access.lessons_for(request.user), d.pop("lesson_id"))
        services_assess.mark_attendance(request.user, lesson, [d])
        row = _attendance().get(lesson=lesson, enrollment_id=d["enrollment_id"])
        return Response(attendance_payload(row), status=201)


class LessonAttendanceDetailView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.attendance.view", "education.attendance.update", ("GET",))

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(attendance_payload(_attendance_one(request, pk)))

    @extend_schema(request=AttendancePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        row = _attendance_one(request, pk)
        ser = AttendancePatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        record = {
            "enrollment_id": row.enrollment_id,
            "status": ser.validated_data.get("status", row.status),
            "note": ser.validated_data.get("note", row.note),
        }
        services_assess.mark_attendance(request.user, row.lesson, [record])
        return Response(attendance_payload(_attendance().get(pk=pk)))


class LessonAttendanceBulkView(APIView):
    """PUT: отметить всю группу одним запросом; GET: ведомость занятия (все зачисленные, в т.ч. без отметки)."""

    def get_permissions(self):
        return _perm(self.request, "education.attendance.view", "education.attendance.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        lesson = _lesson(request, pk)
        marks = {a.enrollment_id: a for a in _attendance().filter(lesson=lesson)}
        rows = []
        for e in (
            services_assess._enrollments_on(lesson)
            .select_related("student__person")
            .order_by("student__person__last_name", "student__person__first_name", "id")
        ):
            a = marks.get(e.pk)
            rows.append(
                {
                    "enrollment_id": e.pk,
                    "student": {"id": e.student_id, "full_name": str(e.student.person)},
                    "status": a.status if a else None,
                    "note": a.note if a else "",
                }
            )
        return Response({"lesson": lesson_payload(lesson), "records": rows})

    @extend_schema(request=AttendanceBulkSerializer, responses={200: dict})
    def put(self, request, pk):
        lesson = _lesson(request, pk)
        ser = AttendanceBulkSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services_assess.mark_attendance(
            request.user, lesson, [dict(r) for r in ser.validated_data["records"]]
        )
        return self.get(request, pk)


class AttendanceSummaryView(APIView):
    """Процент посещаемости по студентам группы: (present+late) / (отмеченные без excused)."""

    permission_classes = [HasPerm("education.attendance.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        group = _group(request, pk)
        qs = access.attendance_for(request.user).filter(lesson__group=group)
        rows = (
            qs.values(
                "enrollment_id",
                "enrollment__student_id",
                "enrollment__student__person__last_name",
                "enrollment__student__person__first_name",
            )
            .annotate(
                present=Count("id", filter=Q(status=AttendanceStatus.PRESENT)),
                late=Count("id", filter=Q(status=AttendanceStatus.LATE)),
                absent=Count("id", filter=Q(status=AttendanceStatus.ABSENT)),
                excused=Count("id", filter=Q(status=AttendanceStatus.EXCUSED)),
            )
            .order_by("enrollment__student__person__last_name", "enrollment__student__person__first_name")
        )
        out = []
        for r in rows:
            base = r["present"] + r["late"] + r["absent"]
            out.append(
                {
                    "enrollment_id": r["enrollment_id"],
                    "student": {
                        "id": r["enrollment__student_id"],
                        "full_name": f"{r['enrollment__student__person__last_name']} "
                        f"{r['enrollment__student__person__first_name']}",
                    },
                    "present": r["present"],
                    "late": r["late"],
                    "absent": r["absent"],
                    "excused": r["excused"],
                    "percent": round((r["present"] + r["late"]) * 100 / base, 1) if base else None,
                }
            )
        return Response({"group_id": group.pk, "students": out})
