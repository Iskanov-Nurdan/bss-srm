"""Метрики отчётов (ARCHITECTURE §10). Считаются по событиям TaskHistory, а не только по текущему статусу.

created, completed (без переоткрытых), completed_weighted, on_time_rate, avg_quality, avg_completion_hours,
became_overdue (по occurred_at), active_now/overdue_now/on_review_now, workload.
"""

import datetime as dt

from django.db.models import (
    Avg,
    Count,
    DurationField,
    Exists,
    ExpressionWrapper,
    F,
    FloatField,
    IntegerField,
    Min,
    OuterRef,
    Q,
    Sum,
)
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Coalesce, TruncDay, TruncWeek
from django.utils import timezone

from apps.accounts.models import User
from apps.common.exceptions import ApiError, validation_error
from apps.tasks.models import ACTIVE_STATUSES, Task, TaskHistory
from apps.tasks.selectors import overdue_q

ACTIVE = [s.value for s in ACTIVE_STATUSES]


# ------------------------------------------------------------------ период
def current_month(org, now=None):
    local = (now or timezone.now()).astimezone(org.tz)
    first = local.date().replace(day=1)
    nxt = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return first, nxt - dt.timedelta(days=1)


def parse_period(params, org):
    def d(name):
        v = params.get(name)
        if not v:
            return None
        try:
            return dt.date.fromisoformat(v[:10])
        except ValueError:
            raise validation_error({name: ["Ожидается дата YYYY-MM-DD."]})

    first, last = current_month(org)
    date_from = d("date_from") or first
    date_to = d("date_to") or last
    if date_to < date_from:
        raise validation_error({"date_to": ["date_to не может быть раньше date_from."]})
    if (date_to - date_from).days > 366:
        raise validation_error({"date_to": ["Период не больше 366 дней."]})
    return Period(date_from, date_to, org)


class Period:
    def __init__(self, date_from, date_to, org):
        self.date_from, self.date_to, self.org = date_from, date_to, org
        self.start = dt.datetime.combine(date_from, dt.time.min, tzinfo=org.tz).astimezone(dt.UTC)
        self.end = dt.datetime.combine(date_to + dt.timedelta(days=1), dt.time.min, tzinfo=org.tz).astimezone(
            dt.UTC
        )

    @property
    def days(self):
        return (self.date_to - self.date_from).days + 1

    def payload(self):
        return {"date_from": self.date_from.isoformat(), "date_to": self.date_to.isoformat()}

    @property
    def weekly(self):
        return self.days > 92


def resolve_departments(user, raw, *, dashboard=False):
    """Область отчёта: dashboard - visible, отчёты - managed. Чужой отдел в фильтре -> 403."""
    from apps.accounts.models import User as _U  # noqa: F401
    from apps.accounts.scopes import get_access_context
    from apps.common.utils import parse_uuid_list

    ctx = get_access_context(user)
    allowed = set(ctx.visible if dashboard else ctx.managed)
    if raw:
        wanted = set(parse_uuid_list(raw))
        if not wanted <= allowed:
            raise ApiError(403, "permission_denied", "Отдел вне вашей области видимости.")
        return sorted(wanted, key=str)
    return sorted(allowed, key=str)


# ------------------------------------------------------------------ события
def _assignee_key():
    return KeyTextTransform("assignee_id", "context")


def done_events(dept_ids, period, *, assignee_id=None):
    """Завершения в периоде без переоткрытых (после последнего done нет reopen до конца периода)."""
    reopened = TaskHistory.objects.filter(
        task_id=OuterRef("task_id"),
        event="status_changed",
        old_value="done",
        occurred_at__gt=OuterRef("occurred_at"),
        occurred_at__lt=period.end,
    )
    qs = TaskHistory.objects.filter(
        event="status_changed",
        new_status="done",
        occurred_at__gte=period.start,
        occurred_at__lt=period.end,
        task__is_deleted=False,
        task__department_id__in=dept_ids,
    ).exclude(Exists(reopened))
    qs = qs.annotate(assignee=_assignee_key())
    if assignee_id is not None:
        qs = qs.filter(assignee=str(assignee_id))
    return qs


def _done_aggs():
    return {
        "completed": Count("id"),
        "weighted": Sum(Coalesce(Cast(KeyTextTransform("complexity", "context"), IntegerField()), 1)),
        "on_time": Count("id", filter=Q(context__on_time=True)),
        "quality": Avg(Cast(KeyTextTransform("quality_score", "context"), FloatField())),
        "hours": Avg(
            ExpressionWrapper(F("occurred_at") - F("task__first_assigned_at"), output_field=DurationField()),
            filter=Q(task__first_assigned_at__isnull=False),
        ),
    }


def _finish(agg):
    completed = agg.get("completed") or 0
    hours = agg.get("hours")
    return {
        "completed_count": completed,
        "completed_weighted": int(agg.get("weighted") or 0),
        "on_time_rate": round(agg["on_time"] / completed, 4) if completed else None,
        "avg_quality": round(agg["quality"], 2) if agg.get("quality") is not None else None,
        "avg_completion_hours": round(hours.total_seconds() / 3600, 2) if hours is not None else None,
    }


def created_events(dept_ids, period):
    return TaskHistory.objects.filter(
        event="created",
        occurred_at__gte=period.start,
        occurred_at__lt=period.end,
        task__is_deleted=False,
        task__department_id__in=dept_ids,
    )


def overdue_events(dept_ids, period, *, assignee_id=None):
    qs = TaskHistory.objects.filter(
        event="overdue",
        occurred_at__gte=period.start,
        occurred_at__lt=period.end,
        task__is_deleted=False,
        task__department_id__in=dept_ids,
    ).annotate(assignee=_assignee_key())
    if assignee_id is not None:
        qs = qs.filter(assignee=str(assignee_id))
    return qs


# ------------------------------------------------------------------ сотрудники
def employees_metrics(dept_ids, period, *, user_ids=None, now=None, include_all_active=True):
    """Возвращает список (User, metrics) - только активные сотрудники отделов и те, у кого есть события."""
    now = now or timezone.now()
    done = {
        r["assignee"]: r
        for r in done_events(dept_ids, period).values("assignee").annotate(**_done_aggs())
        if r["assignee"]
    }
    overdue = {
        r["assignee"]: r["c"]
        for r in overdue_events(dept_ids, period).values("assignee").annotate(c=Count("id"))
        if r["assignee"]
    }
    task_qs = Task.objects.filter(department_id__in=dept_ids, status__in=ACTIVE, assignee__isnull=False)
    now_rows = {
        str(r["assignee_id"]): r
        for r in task_qs.values("assignee_id").annotate(
            active=Count("id"),
            on_review=Count("id", filter=Q(status="on_review")),
            overdue=Count("id", filter=overdue_q(now)),
        )
    }
    event_ids = set(done) | set(overdue)
    uq = User.objects.select_related("profile__department", "role")
    cond = Q(pk__in=list(event_ids))
    if include_all_active:
        cond |= Q(is_active=True, profile__department_id__in=dept_ids)
    users = uq.filter(cond)
    if user_ids:
        users = users.filter(pk__in=user_ids)
    out = []
    for u in users:
        key = str(u.pk)
        agg = done.get(key, {})
        nr = now_rows.get(key, {})
        m = _finish(agg)
        m.update(
            on_review_now=nr.get("on_review", 0),
            active_now=nr.get("active", 0),
            overdue_now=nr.get("overdue", 0),
            became_overdue=overdue.get(key, 0),
        )
        out.append((u, m))
    return out


def user_stats(user, period, dept_scope=None, now=None):
    """Статистика одного сотрудника (5.10). dept_scope - None: все отделы."""
    now = now or timezone.now()
    from apps.organizations.models import Department

    depts = dept_scope or list(Department.objects.values_list("pk", flat=True))
    done_qs = done_events(depts, period, assignee_id=user.pk)
    agg = done_qs.aggregate(**_done_aggs())
    m = _finish(agg)
    by_priority = {p: 0 for p in ("low", "medium", "high", "critical")}
    for r in done_qs.values("task__priority").annotate(c=Count("id")):
        by_priority[r["task__priority"]] = r["c"]
    od_qs = overdue_events(depts, period, assignee_id=user.pk)
    tasks = Task.objects.filter(assignee=user, status__in=ACTIVE)
    now_counts = tasks.aggregate(
        active=Count("id"),
        on_review=Count("id", filter=Q(status="on_review")),
        overdue=Count("id", filter=overdue_q(now)),
    )
    tz = period.org.tz
    trunc = TruncWeek if period.weekly else TruncDay
    done_by_day = {
        _d(r["d"]): r["c"]
        for r in done_qs.annotate(d=trunc("occurred_at", tzinfo=tz)).values("d").annotate(c=Count("id"))
    }
    over_by_day = {
        _d(r["d"]): r["c"]
        for r in od_qs.annotate(d=trunc("occurred_at", tzinfo=tz)).values("d").annotate(c=Count("id"))
    }
    trend = [
        {"date": d.isoformat(), "completed": done_by_day.get(d, 0), "became_overdue": over_by_day.get(d, 0)}
        for d in trend_dates(period)
    ]
    return {
        "period": period.payload(),
        "active_now": now_counts["active"],
        "on_review_now": now_counts["on_review"],
        "overdue_now": now_counts["overdue"],
        "completed_count": m["completed_count"],
        "completed_weighted": m["completed_weighted"],
        "became_overdue": od_qs.count(),
        "on_time_rate": m["on_time_rate"],
        "avg_quality": m["avg_quality"],
        "avg_completion_hours": m["avg_completion_hours"],
        "by_priority_completed": by_priority,
        "trend": trend,
    }


def _d(value):
    return value.date() if isinstance(value, dt.datetime) else value


def trend_dates(period):
    if not period.weekly:
        return [period.date_from + dt.timedelta(days=i) for i in range(period.days)]
    d = period.date_from - dt.timedelta(days=period.date_from.weekday())
    out = []
    while d <= period.date_to:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


# ------------------------------------------------------------------ отделы / обзор
def departments_metrics(dept_ids, period, now=None):
    from apps.organizations.models import Department

    now = now or timezone.now()
    depts = list(Department.objects.filter(pk__in=dept_ids).order_by("name"))
    created = {
        r["task__department_id"]: r["c"]
        for r in created_events(dept_ids, period).values("task__department_id").annotate(c=Count("id"))
    }
    done = {
        r["task__department_id"]: r
        for r in done_events(dept_ids, period).values("task__department_id").annotate(**_done_aggs())
    }
    overdue = {
        r["task__department_id"]: r["c"]
        for r in overdue_events(dept_ids, period).values("task__department_id").annotate(c=Count("id"))
    }
    now_rows = {
        r["department_id"]: r
        for r in Task.objects.filter(department_id__in=dept_ids, status__in=ACTIVE)
        .values("department_id")
        .annotate(
            active=Count("id"),
            overdue=Count("id", filter=overdue_q(now)),
            on_review=Count("id", filter=Q(status="on_review")),
        )
    }
    emp = {
        r["profile__department_id"]: r["c"]
        for r in User.objects.filter(is_active=True, profile__department_id__in=dept_ids)
        .values("profile__department_id")
        .annotate(c=Count("id"))
    }
    out = []
    for d in depts:
        agg = done.get(d.pk, {})
        m = _finish(agg)
        c = created.get(d.pk, 0)
        e = emp.get(d.pk, 0)
        nr = now_rows.get(d.pk, {})
        out.append(
            {
                "department": d,
                "employees": e,
                "created": c,
                "completed": m["completed_count"],
                "completion_rate": round(m["completed_count"] / c, 4) if c else None,
                "became_overdue": overdue.get(d.pk, 0),
                "overdue_now": nr.get("overdue", 0),
                "active_now": nr.get("active", 0),
                "on_review_now": nr.get("on_review", 0),
                "load_per_employee": round(nr.get("active", 0) / e, 2) if e else None,
                "avg_completion_hours": m["avg_completion_hours"],
            }
        )
    return out


def overview(dept_ids, period, now=None):
    from apps.organizations.models import Department

    now = now or timezone.now()
    tz = period.org.tz
    trunc = TruncWeek if period.weekly else TruncDay
    created_qs = created_events(dept_ids, period)
    done_qs = done_events(dept_ids, period)
    agg = done_qs.aggregate(**_done_aggs())
    m = _finish(agg)
    open_rows = Task.objects.filter(department_id__in=dept_ids, status__in=ACTIVE).aggregate(
        open=Count("id"), overdue=Count("id", filter=overdue_q(now))
    )
    created_tasks = Task.objects.filter(
        department_id__in=dept_ids, created_at__gte=period.start, created_at__lt=period.end
    )
    by_status = {
        s: 0
        for s in ("new", "assigned", "in_progress", "on_review", "paused", "done", "rejected", "cancelled")
    }
    for r in created_tasks.values("status").annotate(c=Count("id")):
        by_status[r["status"]] = r["c"]
    by_priority = {p: 0 for p in ("low", "medium", "high", "critical")}
    for r in created_tasks.values("priority").annotate(c=Count("id")):
        by_priority[r["priority"]] = r["c"]
    cdays = {
        _d(r["d"]): r["c"]
        for r in created_qs.annotate(d=trunc("occurred_at", tzinfo=tz)).values("d").annotate(c=Count("id"))
    }
    ddays = {
        _d(r["d"]): r["c"]
        for r in done_qs.annotate(d=trunc("occurred_at", tzinfo=tz)).values("d").annotate(c=Count("id"))
    }
    return {
        "period": period.payload(),
        "departments": list(Department.objects.filter(pk__in=dept_ids).order_by("name")),
        "totals": {
            "created": created_qs.count(),
            "completed": m["completed_count"],
            "open_now": open_rows["open"],
            "overdue_now": open_rows["overdue"],
            "became_overdue": overdue_events(dept_ids, period).count(),
            "avg_completion_hours": m["avg_completion_hours"],
            "on_time_rate": m["on_time_rate"],
        },
        "by_status": by_status,
        "by_priority": by_priority,
        "trend": [
            {"date": d.isoformat(), "created": cdays.get(d, 0), "completed": ddays.get(d, 0)}
            for d in trend_dates(period)
        ],
    }


# ------------------------------------------------------------------ загруженность
def workload(dept_ids, limit=20, now=None, user_id=None):
    """По каждому активному сотруднику: открытые задачи, critical/high, просроченные, ближайший дедлайн, load_points."""
    now = now or timezone.now()
    tq = Task.objects.filter(department_id__in=dept_ids, status__in=ACTIVE, assignee__isnull=False)
    if user_id is not None:
        tq = tq.filter(assignee_id=user_id)
    rows = {
        r["assignee_id"]: r
        for r in tq.values("assignee_id").annotate(
            active=Count("id"),
            overdue=Count("id", filter=overdue_q(now)),
            critical=Count("id", filter=Q(priority="critical")),
            high=Count("id", filter=Q(priority="high")),
            points=Sum(Coalesce("complexity", 1)),
            nearest=Min("deadline"),
        )
    }
    users = User.objects.filter(is_active=True, pk__in=list(rows)).select_related("profile__department")
    out = []
    for u in users:
        r = rows[u.pk]
        out.append(
            {
                "user": u,
                "active_tasks": r["active"],
                "overdue_tasks": r["overdue"],
                "critical_tasks": r["critical"],
                "high_tasks": r["high"],
                "load_points": r["points"] or 0,
                "nearest_deadline": r["nearest"],
            }
        )
    out.sort(key=lambda x: (-x["load_points"], x["user"].last_name))
    return out[:limit]
