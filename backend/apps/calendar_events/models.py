import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.common.models import SoftDeleteManager, SoftDeleteModel, SoftDeleteQuerySet, TimeStampedModel


class EventType(models.TextChoices):
    MEETING = "meeting"
    EVENT = "event"
    OTHER = "other"


class EventVisibility(models.TextChoices):
    PARTICIPANTS = "participants"
    DEPARTMENT = "department"
    ORGANIZATION = "organization"


class CalendarEventQuerySet(SoftDeleteQuerySet):
    def visible_to(self, user):
        from apps.accounts.scopes import get_access_context

        ctx = get_access_context(user)
        own_dept = getattr(getattr(user, "profile", None), "department_id", None)
        dept_ids = set(ctx.visible)
        if own_dept:
            dept_ids.add(own_dept)
        q = (
            Q(organizer=user)
            | Q(pk__in=EventParticipant.objects.filter(user=user).values("event_id"))
            | Q(visibility=EventVisibility.ORGANIZATION)
        )
        if dept_ids:
            q |= Q(visibility=EventVisibility.DEPARTMENT, department_id__in=list(dept_ids))
        return self.filter(is_deleted=False).filter(q)


class CalendarEventManager(SoftDeleteManager.from_queryset(CalendarEventQuerySet)):
    pass


class CalendarEvent(TimeStampedModel, SoftDeleteModel):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    event_type = models.CharField(max_length=10, choices=EventType.choices, default=EventType.MEETING)
    start_at = models.DateTimeField(db_index=True)
    end_at = models.DateTimeField(db_index=True)
    all_day = models.BooleanField(default=False)
    location = models.CharField(max_length=255, blank=True, default="")
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="organized_events"
    )
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="events"
    )
    visibility = models.CharField(
        max_length=15, choices=EventVisibility.choices, default=EventVisibility.PARTICIPANTS
    )
    remind_minutes_before = models.PositiveIntegerField(null=True, blank=True, default=30)

    objects = CalendarEventManager()
    all_objects = models.Manager()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(end_at__gte=F("start_at")), name="event_end_after_start")
        ]
        indexes = [models.Index(fields=["department"]), models.Index(fields=["organizer"])]


class EventParticipant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(CalendarEvent, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="event_participations"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="uniq_event_participant")]


class EventReminder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(CalendarEvent, on_delete=models.CASCADE, related_name="reminders")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    start_at_snapshot = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "user", "start_at_snapshot"], name="uniq_event_reminder")
        ]
