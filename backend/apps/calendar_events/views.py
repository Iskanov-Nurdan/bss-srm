import datetime as dt

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm
from apps.accounts.presenters import dept_short, user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, validation_error
from apps.common.filters import parse_bool, parse_dt_param
from apps.common.idempotency import run_idempotent
from apps.common.utils import parse_csv, parse_uuid_list
from apps.organizations.models import Organization

from . import services
from .models import CalendarEvent
from .serializers import EventPatchSerializer, EventWriteSerializer, event_detail, event_times

EVENT_QS = CalendarEvent.objects.select_related("department", "organizer__profile__department")


def _get_visible(user, pk):
    ev = EVENT_QS.filter(pk=pk).first()
    if ev is None or not CalendarEvent.objects.visible_to(user).filter(pk=pk).exists():
        raise not_found()
    return ev


class CalendarFeedView(APIView):
    @extend_schema(responses={200: list})
    def get(self, request):
        from apps.tasks.models import Task, TaskMember
        from apps.tasks.selectors import overdue_q

        user = request.user
        p = request.query_params
        if not p.get("start") or not p.get("end"):
            raise validation_error({"start": ["Обязательный параметр."], "end": ["Обязательный параметр."]})
        start = parse_dt_param(p["start"], "start")
        end = parse_dt_param(p["end"], "end")
        if end <= start:
            raise validation_error({"end": ["end должен быть позже start."]})
        if end - start > dt.timedelta(days=92):
            raise validation_error({"end": ["Интервал не больше 92 дней."]})
        org = Organization.objects.get_solo()
        kinds = parse_csv(p.get("kinds")) or ["event", "task_deadline"]
        depts = parse_uuid_list(p.get("department"))
        user_filter = [
            user.pk if x == "me" else x for x in parse_csv(p.get("user")) if x == "me" or parse_uuid_list(x)
        ]
        only_overdue = parse_bool(p.get("overdue")) is True
        now = timezone.now()
        items = []
        if "event" in kinds and not only_overdue:
            qs = (
                CalendarEvent.objects.visible_to(user)
                .select_related("department")
                .filter(start_at__lt=end, end_at__gte=start)
            )
            if depts:
                qs = qs.filter(department_id__in=depts)
            if p.get("event_type"):
                qs = qs.filter(event_type__in=parse_csv(p["event_type"]))
            if user_filter:
                from django.db.models import Q

                from .models import EventParticipant

                qs = qs.filter(
                    Q(organizer_id__in=user_filter)
                    | Q(pk__in=EventParticipant.objects.filter(user_id__in=user_filter).values("event_id"))
                )
            for ev in qs.order_by("start_at", "id"):
                s, e = event_times(ev, org)
                items.append(
                    {
                        "id": ev.pk,
                        "kind": "event",
                        "title": ev.title,
                        "start": s,
                        "end": e,
                        "all_day": ev.all_day,
                        "event_type": ev.event_type,
                        "department": dept_short(ev.department) if ev.department_id else None,
                        "is_overdue": False,
                        "task": None,
                        "color_key": ev.event_type,
                        "can_edit": services.can_edit_event(user, ev),
                    }
                )
        if "task_deadline" in kinds and p.get("event_type") is None:
            from django.db.models import Q

            tq = (
                Task.objects.visible_to(user)
                .filter(
                    status__in=["new", "assigned", "in_progress", "on_review", "paused"],
                    deadline__gte=start,
                    deadline__lt=end,
                )
                .select_related("assignee__profile__department", "department")
            )
            if depts:
                tq = tq.filter(department_id__in=depts)
            if user_filter:
                tq = tq.filter(
                    Q(assignee_id__in=user_filter)
                    | Q(
                        pk__in=TaskMember.objects.filter(user_id__in=user_filter, role="co_assignee").values(
                            "task_id"
                        )
                    )
                )
            if only_overdue:
                tq = tq.filter(overdue_q(now))
            for t in tq.order_by("deadline", "number"):
                items.append(
                    {
                        "id": t.pk,
                        "kind": "task_deadline",
                        "title": f"T-{t.number} {t.title}",
                        "start": t.deadline.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "end": t.deadline.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "all_day": False,
                        "event_type": None,
                        "department": dept_short(t.department),
                        "is_overdue": bool(
                            t.deadline < now and t.status in ("new", "assigned", "in_progress", "on_review")
                        ),
                        "task": {
                            "id": t.pk,
                            "number": t.number,
                            "status": t.status,
                            "priority": t.priority,
                            "assignee": user_short(t.assignee) if t.assignee_id else None,
                        },
                        "color_key": t.priority,
                        "can_edit": False,
                    }
                )
        return Response(items)


class CalendarEventsView(CalendarFeedView):
    def get_permissions(self):
        return (
            [HasPerm("calendar.create_events")()]
            if self.request.method == "POST"
            else super().get_permissions()
        )

    @extend_schema(request=EventWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = EventWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        def handler():
            ev = services.create_event(request.user, ser.validated_data)
            return Response(event_detail(EVENT_QS.get(pk=ev.pk), request.user), status=201)

        return run_idempotent(request, "calendar-events", handler)


class CalendarEventDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(event_detail(_get_visible(request.user, pk), request.user))

    @extend_schema(request=EventPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        _get_visible(request.user, pk)
        ser = EventPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_event(request.user, pk, ser.validated_data)
        return Response(event_detail(EVENT_QS.get(pk=pk), request.user))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        _get_visible(request.user, pk)
        services.delete_event(request.user, pk)
        return Response(status=204)


__all__ = ["get_access_context"]
