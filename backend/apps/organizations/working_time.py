"""Расчёт remind_at с учётом рабочего времени (ARCHITECTURE §8.2)."""

import datetime as dt

from django.utils import timezone

from .models import Holiday


def _holiday_dates(org, around):
    return set(
        Holiday.objects.filter(
            organization=org,
            date__gte=around - dt.timedelta(days=30),
            date__lte=around + dt.timedelta(days=1),
        ).values_list("date", flat=True)
    )


def compute_remind_at(deadline, org, now=None, holidays=None):
    """Возвращает datetime (UTC) или None: напоминание не нужно, если оно уже в прошлом."""
    if deadline is None:
        return None
    now = now or timezone.now()
    tz = org.tz
    candidate = (deadline - dt.timedelta(hours=24)).astimezone(tz)
    days = set(org.working_days)
    hol = holidays if holidays is not None else _holiday_dates(org, candidate.date())

    def is_workday(d):
        return d.isoweekday() in days and d not in hol

    def prev_workday(d):
        d = d - dt.timedelta(days=1)
        for _ in range(60):
            if is_workday(d):
                return d
            d -= dt.timedelta(days=1)
        return d

    def at(d, t):
        return dt.datetime.combine(d, t, tzinfo=tz)

    day = candidate.date()
    if not is_workday(day):
        result = at(prev_workday(day), org.workday_start)
    elif candidate.time() > org.workday_end:
        result = at(day, org.workday_end)
    elif candidate.time() < org.workday_start:
        result = at(prev_workday(day), org.workday_end)
    else:
        result = candidate
    result = result.astimezone(dt.UTC)
    if result <= now:
        return None
    return result
