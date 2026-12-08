import datetime as dt

from celery import shared_task
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import DateTimeField, DurationField, ExpressionWrapper, F, Value
from django.utils import timezone

from apps.notifications.services import notify

from .models import CalendarEvent, EventReminder


@shared_task(name="calendar_events.send_event_reminders")
def send_event_reminders():
    if not cache.add("lock:send_event_reminders", 1, 240):
        return 0
    sent = 0
    try:
        now = timezone.now()
        candidates = (
            CalendarEvent.objects.filter(remind_minutes_before__isnull=False, start_at__gt=now)
            .annotate(
                remind_time=ExpressionWrapper(
                    F("start_at")
                    - ExpressionWrapper(
                        F("remind_minutes_before") * Value(dt.timedelta(minutes=1)),
                        output_field=DurationField(),
                    ),
                    output_field=DateTimeField(),
                )
            )
            .filter(remind_time__lte=now)
            .values_list("pk", flat=True)
        )
        for pk in list(candidates):
            with transaction.atomic():
                ev = (
                    CalendarEvent.objects.select_for_update(of=("self",), skip_locked=True)
                    .filter(pk=pk)
                    .first()
                )
                if ev is None or ev.start_at <= now:
                    continue
                user_ids = set(ev.participants.values_list("user_id", flat=True)) | {ev.organizer_id}
                created = []
                for uid in user_ids:
                    try:
                        with transaction.atomic():
                            EventReminder.objects.create(event=ev, user_id=uid, start_at_snapshot=ev.start_at)
                        created.append(uid)
                    except IntegrityError:
                        continue
                if created:
                    snap = ev.start_at.strftime("%Y-%m-%dT%H:%M:%SZ")
                    notify(
                        created,
                        "event_reminder",
                        f"Скоро событие: {ev.title}",
                        ev.location,
                        {"event_id": str(ev.pk), "start_at": snap},
                        dedup_key=f"event_reminder:{ev.pk}:{snap}",
                    )
                    sent += len(created)
    finally:
        cache.delete("lock:send_event_reminders")
    return sent
