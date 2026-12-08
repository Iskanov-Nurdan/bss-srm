"""Выборки задач. overdue_q и deadline_bucket - единые функции для списка, фильтра, dashboard, календаря и отчётов."""

import datetime as dt
import re

from django.db.models import (
    BooleanField,
    Case,
    CharField,
    Count,
    ExpressionWrapper,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.common.exceptions import validation_error
from apps.common.filters import parse_bool, parse_dt_param
from apps.common.utils import parse_csv, parse_uuid_list

from .models import OPEN_STATUSES, Task, TaskComment, TaskMember, TaskStatus

CLOSED_STATUSES = (TaskStatus.DONE, TaskStatus.REJECTED, TaskStatus.CANCELLED)


def overdue_q(now=None):
    """is_overdue = deadline < now AND status IN (new, assigned, in_progress, on_review)."""
    now = now or timezone.now()
    return Q(deadline__lt=now, status__in=[s.value for s in OPEN_STATUSES])


def is_overdue_expr(now):
    return Case(When(overdue_q(now), then=Value(True)), default=Value(False), output_field=BooleanField())


def deadline_bucket_expr(now, tz):
    local = now.astimezone(tz)
    today_start = dt.datetime.combine(local.date(), dt.time.min, tzinfo=tz)
    tomorrow = today_start + dt.timedelta(days=1)
    week_end = today_start + dt.timedelta(days=8 - local.isoweekday())  # следующий понедельник 00:00
    return Case(
        When(Q(status__in=[s.value for s in CLOSED_STATUSES]) | Q(deadline__isnull=True), then=Value("none")),
        When(overdue_q(now), then=Value("overdue")),
        When(deadline__lt=tomorrow, then=Value("today")),
        When(deadline__lt=week_end, then=Value("week")),
        default=Value("later"),
        output_field=CharField(),
    )


def _count(model_qs, field="task"):
    return Coalesce(
        Subquery(
            model_qs.filter(**{field: OuterRef("pk")})
            .order_by()
            .values(field)
            .annotate(c=Count("pk"))
            .values("c"),
            output_field=IntegerField(),
        ),
        0,
    )


PRIORITY_RANK = Case(
    When(priority="critical", then=4),
    When(priority="high", then=3),
    When(priority="medium", then=2),
    default=1,
    output_field=IntegerField(),
)


def annotate_list(qs, now=None, tz=None):
    from apps.organizations.models import Organization

    from .models import TaskAttachment

    now = now or timezone.now()
    tz = tz or Organization.objects.get_solo().tz
    return qs.select_related(
        "department", "assignee__profile__department", "creator__profile__department"
    ).annotate(
        is_overdue_flag=is_overdue_expr(now),
        bucket=deadline_bucket_expr(now, tz),
        comments_count=_count(TaskComment.objects.all()),
        attachments_count=_count(TaskAttachment.objects.all()),
        co_assignees_count=_count(TaskMember.objects.filter(role="co_assignee")),
    )


def me_or_uuids(value, user):
    out = []
    for part in parse_csv(value):
        if part == "me":
            out.append(user.pk)
        else:
            out.extend(parse_uuid_list(part))
    return out


def apply_filters(qs, params, user, now=None):
    now = now or timezone.now()
    p = params
    ids = parse_uuid_list(p.get("department"))
    if p.get("department"):
        qs = qs.filter(department_id__in=ids)
    st = parse_csv(p.get("status"))
    if st:
        qs = qs.filter(status__in=st)
    pr = parse_csv(p.get("priority"))
    if pr:
        qs = qs.filter(priority__in=pr)
    for name, field in (("assignee", "assignee_id"), ("creator", "creator_id"), ("reviewer", "reviewer_id")):
        if p.get(name):
            qs = qs.filter(**{f"{field}__in": me_or_uuids(p.get(name), user)})
    if p.get("participant") == "me":
        qs = qs.filter(
            Q(creator=user)
            | Q(assignee=user)
            | Q(reviewer=user)
            | Q(pk__in=TaskMember.objects.filter(user=user).values("task_id"))
        )
    scope = p.get("scope")
    if scope == "my":
        qs = qs.filter(
            Q(assignee=user)
            | Q(pk__in=TaskMember.objects.filter(user=user, role="co_assignee").values("task_id"))
        )
    elif scope == "department":
        dept = getattr(getattr(user, "profile", None), "department_id", None)
        qs = qs.filter(department_id=dept) if dept else qs.none()
    elif scope:
        raise validation_error({"scope": ["Допустимые значения: my, department."]})
    od = parse_bool(p.get("overdue"))
    if od is True:
        qs = qs.filter(overdue_q(now))
    elif od is False:
        qs = qs.exclude(overdue_q(now))
    buckets = parse_csv(p.get("deadline_bucket"))
    if buckets:
        qs = qs.filter(bucket__in=buckets)
    ir = parse_bool(p.get("is_request"))
    if ir is not None:
        qs = qs.filter(is_request=ir)
    for name, lookup, end in (
        ("deadline_after", "deadline__gte", False),
        ("deadline_before", "deadline__lte", True),
        ("created_after", "created_at__gte", False),
        ("created_before", "created_at__lte", True),
        ("completed_after", "completed_at__gte", False),
    ):
        v = parse_dt_param(p.get(name), name, end=end)
        if v is not None:
            qs = qs.filter(**{lookup: v})
    search = (p.get("search") or "").strip()
    if search:
        q = Q(title__icontains=search) | Q(description__icontains=search)
        m = re.fullmatch(r"(?:[Tt]-?)?(\d+)", search)
        if m:
            q |= Q(number=int(m.group(1)))
        qs = qs.filter(q)
    return qs


def order_tasks(qs, param):
    from apps.common.filters import apply_ordering

    qs = qs.annotate(priority_rank=PRIORITY_RANK)
    dl_asc = F("deadline").asc(nulls_last=True)
    dl_desc = F("deadline").desc(nulls_last=True)
    mapping = {
        "created_at": (["created_at", "id"], ["-created_at", "id"]),
        "deadline": ([dl_asc, "number"], [dl_desc, "number"]),
        "priority": (["-priority_rank", "number"], ["priority_rank", "number"]),
        "status": (["status", "number"], ["-status", "number"]),
        "number": (["number"], ["-number"]),
        "updated_at": (["updated_at", "id"], ["-updated_at", "id"]),
        "board": (["-priority_rank", dl_asc, "number"], ["-priority_rank", dl_asc, "number"]),
    }
    return apply_ordering(qs, param, mapping, "-created_at")


def visible_tasks(user):
    return Task.objects.visible_to(user)


__all__ = ["ExpressionWrapper"]
