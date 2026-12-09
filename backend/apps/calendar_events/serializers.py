import datetime as dt

from rest_framework import serializers

from apps.accounts.presenters import dept_short, user_short
from apps.organizations.models import Organization

from .models import EventType, EventVisibility
from .services import can_edit_event


class FlexDateTimeField(serializers.Field):
    """Принимает datetime (ISO) или дату YYYY-MM-DD (для all_day)."""

    def to_internal_value(self, value):
        from django.utils.dateparse import parse_date, parse_datetime

        if isinstance(value, str):
            d = parse_datetime(value)
            if d is not None:
                if d.tzinfo is None:
                    d = d.replace(tzinfo=dt.UTC)
                return d
            day = parse_date(value)
            if day is not None:
                return day
        raise serializers.ValidationError("Некорректная дата или время.")

    def to_representation(self, value):
        return value


class EventWriteSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    event_type = serializers.ChoiceField(choices=EventType.values, required=False)
    start_at = FlexDateTimeField()
    end_at = FlexDateTimeField()
    all_day = serializers.BooleanField(required=False)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    visibility = serializers.ChoiceField(choices=EventVisibility.values, required=False)
    participant_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    remind_minutes_before = serializers.IntegerField(
        min_value=0, max_value=10080, required=False, allow_null=True
    )


class EventPatchSerializer(EventWriteSerializer):
    title = serializers.CharField(min_length=1, max_length=255, required=False)
    start_at = FlexDateTimeField(required=False)
    end_at = FlexDateTimeField(required=False)


def _fmt(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def event_times(ev, org):
    if ev.all_day:
        return ev.start_at.astimezone(org.tz).date().isoformat(), ev.end_at.astimezone(
            org.tz
        ).date().isoformat()
    return _fmt(ev.start_at), _fmt(ev.end_at)


def event_detail(ev, user):
    org = Organization.objects.get_solo()
    start, end = event_times(ev, org)
    parts = [p.user for p in ev.participants.select_related("user__profile__department")]
    return {
        "id": ev.pk,
        "title": ev.title,
        "description": ev.description,
        "event_type": ev.event_type,
        "start_at": start,
        "end_at": end,
        "all_day": ev.all_day,
        "location": ev.location,
        "department": dept_short(ev.department) if ev.department_id else None,
        "visibility": ev.visibility,
        "organizer": user_short(ev.organizer),
        "participants": [user_short(u) for u in parts],
        "remind_minutes_before": ev.remind_minutes_before,
        "can_edit": can_edit_event(user, ev),
        "created_at": ev.created_at,
    }
