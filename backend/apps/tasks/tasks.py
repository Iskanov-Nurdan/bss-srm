"""Celery-задачи: напоминания о дедлайне, просрочка, пересчёт remind_at."""

import logging

from celery import shared_task
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.notifications.services import department_managers_for_notify, notify
from apps.organizations.models import Holiday, Organization
from apps.organizations.working_time import compute_remind_at

from .models import HistoryEvent, ReminderKind, Task, TaskHistory, TaskReminder
from .selectors import overdue_q

logger = logging.getLogger(__name__)


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _lock(name, ttl=240):
    return cache.add(f"lock:{name}", 1, ttl)


def _try_create_reminder(task, kind):
    """INSERT уникальной строки TaskReminder в savepoint; True, если строка вставлена."""
    try:
        with transaction.atomic():
            TaskReminder.objects.create(task=task, kind=kind, deadline_snapshot=task.deadline)
        return True
    except IntegrityError:
        return False


def _co_assignees(task):
    return [m.user for m in task.members.select_related("user").filter(role="co_assignee")]


@shared_task(name="tasks.send_deadline_reminders")
def send_deadline_reminders():
    if not _lock("send_deadline_reminders"):
        return 0
    sent = 0
    try:
        now = timezone.now()
        ids = list(
            Task.objects.filter(
                status__in=["assigned", "in_progress", "on_review"],
                remind_at__lte=now,
                deadline__gt=now,
                assignee__isnull=False,
            ).values_list("pk", flat=True)
        )
        for pk in ids:
            with transaction.atomic():
                t = (
                    Task.objects.select_for_update(of=("self",), skip_locked=True)
                    .select_related("assignee")
                    .filter(pk=pk)
                    .first()
                )
                if t is None or t.deadline is None or not (t.remind_at and t.remind_at <= now < t.deadline):
                    continue
                if t.status not in ("assigned", "in_progress", "on_review"):
                    continue
                if not _try_create_reminder(t, ReminderKind.DEADLINE_SOON):
                    continue
                recipients = [t.assignee] + _co_assignees(t)
                notify(
                    recipients,
                    "task_deadline_soon",
                    f"Скоро дедлайн задачи T-{t.number}",
                    f"{t.title}. Срок: {_iso(t.deadline)}",
                    {"task_id": str(t.pk), "task_number": t.number},
                    dedup_key=f"deadline_soon:{t.pk}:{_iso(t.deadline)}",
                )
                sent += 1
    finally:
        cache.delete("lock:send_deadline_reminders")
    return sent


@shared_task(name="tasks.mark_overdue")
def mark_overdue():
    if not _lock("mark_overdue"):
        return 0
    marked = 0
    try:
        now = timezone.now()
        already = TaskReminder.objects.filter(
            task=OuterRef("pk"), kind=ReminderKind.OVERDUE, deadline_snapshot=OuterRef("deadline")
        )
        ids = list(Task.objects.filter(overdue_q(now)).exclude(Exists(already)).values_list("pk", flat=True))
        for pk in ids:
            with transaction.atomic():
                t = (
                    Task.objects.select_for_update(of=("self",), skip_locked=True)
                    .select_related("assignee", "reviewer", "department")
                    .filter(pk=pk)
                    .first()
                )
                if t is None or not Task.objects.filter(pk=pk).filter(overdue_q(now)).exists():
                    continue
                if not _try_create_reminder(t, ReminderKind.OVERDUE):
                    continue
                TaskHistory.objects.create(
                    task=t,
                    actor=None,
                    event=HistoryEvent.OVERDUE,
                    field="deadline",
                    new_value=_iso(t.deadline),
                    context={
                        "assignee_id": str(t.assignee_id) if t.assignee_id else None,
                        "deadline": _iso(t.deadline),
                    },
                    occurred_at=t.deadline,
                )
                if t.first_overdue_at is None:
                    Task.objects.filter(pk=t.pk).update(first_overdue_at=t.deadline)
                recipients = {}
                for u in [t.assignee, t.reviewer, *department_managers_for_notify(t.department)]:
                    if u:
                        recipients[u.pk] = u
                notify(
                    list(recipients.values()),
                    "task_overdue",
                    f"Задача T-{t.number} просрочена",
                    t.title,
                    {"task_id": str(t.pk), "task_number": t.number},
                    dedup_key=f"overdue:{t.pk}:{_iso(t.deadline)}",
                )
                marked += 1
    finally:
        cache.delete("lock:mark_overdue")
    return marked


@shared_task(name="tasks.recalculate_remind_at")
def recalculate_remind_at():
    """Пересчёт remind_at открытых задач батчами по 500 (после смены праздников/настроек организации)."""
    org = Organization.objects.get_solo()
    holidays = set(Holiday.objects.filter(organization=org).values_list("date", flat=True))
    now = timezone.now()
    batch, total = [], 0
    qs = Task.objects.filter(
        status__in=["assigned", "in_progress", "on_review"], deadline__isnull=False
    ).only("id", "deadline", "remind_at")
    for t in qs.iterator(chunk_size=500):
        new = compute_remind_at(t.deadline, org, now=now, holidays=holidays)
        if new != t.remind_at:
            t.remind_at = new
            batch.append(t)
        if len(batch) >= 500:
            Task.objects.bulk_update(batch, ["remind_at"])
            total += len(batch)
            batch = []
    if batch:
        Task.objects.bulk_update(batch, ["remind_at"])
        total += len(batch)
    return total
