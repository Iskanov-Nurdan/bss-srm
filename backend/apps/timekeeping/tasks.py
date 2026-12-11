import datetime as dt

from celery import shared_task
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.services import notify

from . import services
from .models import AttendanceMark, Shift, ShiftStatus


@shared_task(name="timekeeping.recompute_recent")
def recompute_recent():
    """Пересчёт вчера и сегодня: проставляет прогулы без отметок (WORKFORCE §3.2)."""
    if not cache.add("lock:timekeeping_recompute", 1, 1800):
        return 0
    try:
        tz = services.org_tz()
        today = services.local_date(timezone.now(), tz)
        done = 0
        for day in (today - dt.timedelta(days=1), today):
            if services.is_period_closed(day):
                continue
            lo, hi = services.day_bounds(day, tz)
            ids = set(Shift.objects.filter(date=day).values_list("user_id", flat=True))
            ids |= set(AttendanceMark.objects.filter(at__gte=lo, at__lt=hi).values_list("user_id", flat=True))
            for user in User.objects.filter(pk__in=ids):
                with transaction.atomic():
                    services.recompute_day(user, day)
                done += 1
        return done
    finally:
        cache.delete("lock:timekeeping_recompute")


@shared_task(name="timekeeping.notify_missing_marks")
def notify_missing_marks():
    """Смена началась 15–60 минут назад, а отметки прихода нет - одно напоминание за смену."""
    now = timezone.now()
    shifts = Shift.objects.filter(
        status=ShiftStatus.PLANNED,
        start_at__lte=now - dt.timedelta(minutes=15),
        start_at__gt=now - dt.timedelta(minutes=60),
        user__is_active=True,
    ).select_related("user")
    from .absences import absent_user_ids

    absent = absent_user_ids(services.local_date(now))
    sent = 0
    for s in shifts:
        if s.user_id in absent:
            continue  # в отпуске, на больничном и т.п. - не напоминаем
        has_in = AttendanceMark.objects.filter(
            user=s.user, kind="in", at__gte=s.start_at - services.MARK_WINDOW_BEFORE, at__lte=now
        ).exists()
        if has_in:
            continue
        with transaction.atomic():
            sent += len(
                notify(
                    [s.user],
                    "attendance_missing",
                    "Нет отметки о приходе",
                    body=f"Смена началась в {s.start_at.astimezone(services.org_tz()):%H:%M}. Отсканируйте QR у входа.",
                    payload={"shift_id": str(s.pk)},
                    dedup_key=f"attendance_missing:{s.pk}",
                )
            )
    return sent
