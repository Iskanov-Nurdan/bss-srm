import uuid

from django.conf import settings
from django.db import models
from django.db.models import Func, Q, Value

from apps.common.models import (
    ImmutableModel,
    SoftDeleteManager,
    SoftDeleteModel,
    SoftDeleteQuerySet,
    TimeStampedModel,
)


class TaskStatus(models.TextChoices):
    NEW = "new", "Новая"
    ASSIGNED = "assigned", "Назначена"
    IN_PROGRESS = "in_progress", "В работе"
    ON_REVIEW = "on_review", "На проверке"
    DONE = "done", "Завершена"
    PAUSED = "paused", "Приостановлена"
    REJECTED = "rejected", "Отклонена"
    CANCELLED = "cancelled", "Отменена"


class TaskPriority(models.TextChoices):
    LOW = "low", "Низкий"
    MEDIUM = "medium", "Средний"
    HIGH = "high", "Высокий"
    CRITICAL = "critical", "Критический"


OPEN_STATUSES = (
    TaskStatus.NEW,
    TaskStatus.ASSIGNED,
    TaskStatus.IN_PROGRESS,
    TaskStatus.ON_REVIEW,
)
ACTIVE_STATUSES = (
    TaskStatus.NEW,
    TaskStatus.ASSIGNED,
    TaskStatus.IN_PROGRESS,
    TaskStatus.ON_REVIEW,
    TaskStatus.PAUSED,
)


class TaskQuerySet(SoftDeleteQuerySet):
    def visible_to(self, user):
        from apps.accounts.scopes import get_access_context

        ctx = get_access_context(user)
        q = Q(creator=user) | Q(assignee=user) | Q(reviewer=user)
        q |= Q(pk__in=TaskMember.objects.filter(user=user).values("task_id"))
        if ctx.visible:
            q |= Q(department_id__in=list(ctx.visible))
        return self.filter(is_deleted=False).filter(q)


class TaskManager(SoftDeleteManager.from_queryset(TaskQuerySet)):
    pass


class Task(TimeStampedModel, SoftDeleteModel):
    number = models.BigIntegerField(
        unique=True,
        editable=False,
        db_default=Func(Value("task_number_seq"), function="nextval", output_field=models.BigIntegerField()),
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="", max_length=20000)
    department = models.ForeignKey("organizations.Department", on_delete=models.PROTECT, related_name="tasks")
    source_department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    is_request = models.BooleanField(default=False)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_tasks"
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_tasks",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="review_tasks"
    )
    requires_review = models.BooleanField(default=True)
    priority = models.CharField(max_length=10, choices=TaskPriority.choices, default=TaskPriority.MEDIUM)
    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.NEW)
    status_before_pause = models.CharField(max_length=20, choices=TaskStatus.choices, null=True, blank=True)
    deadline = models.DateTimeField(null=True, blank=True)
    remind_at = models.DateTimeField(null=True, blank=True)
    complexity = models.PositiveSmallIntegerField(null=True, blank=True)
    quality_score = models.PositiveSmallIntegerField(null=True, blank=True)
    first_assigned_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    first_overdue_at = models.DateTimeField(null=True, blank=True)

    objects = TaskManager()
    all_objects = models.Manager()

    class Meta:
        indexes = [
            models.Index(fields=["department"]),
            models.Index(fields=["assignee"]),
            models.Index(fields=["status"]),
            models.Index(fields=["deadline"]),
            models.Index(fields=["department", "status"], name="task_dept_status_idx"),
            models.Index(fields=["assignee", "status"], name="task_assignee_status_idx"),
            models.Index(
                fields=["remind_at"],
                name="task_remind_at_partial_idx",
                condition=Q(status__in=["assigned", "in_progress", "on_review"], is_deleted=False),
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(complexity__isnull=True) | Q(complexity__gte=1, complexity__lte=5),
                name="task_complexity_1_5",
            ),
            models.CheckConstraint(
                condition=Q(quality_score__isnull=True) | Q(quality_score__gte=1, quality_score__lte=5),
                name="task_quality_1_5",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["new", "rejected", "cancelled"])
                | (Q(assignee__isnull=False) & Q(deadline__isnull=False)),
                name="task_assignee_deadline_required",
            ),
        ]

    def __str__(self):
        return f"T-{self.number} {self.title}"


class MemberRole(models.TextChoices):
    CO_ASSIGNEE = "co_assignee", "Соисполнитель"
    WATCHER = "watcher", "Наблюдатель"


class TaskMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="task_memberships"
    )
    role = models.CharField(max_length=20, choices=MemberRole.choices)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["task", "user", "role"], name="uniq_task_member")]
        indexes = [models.Index(fields=["user", "role"])]


class TaskComment(TimeStampedModel, SoftDeleteModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField(max_length=10000)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["task", "created_at"])]


class HistoryEvent(models.TextChoices):
    CREATED = "created"
    UPDATED = "updated"
    ASSIGNED = "assigned"
    STATUS_CHANGED = "status_changed"
    DEADLINE_CHANGED = "deadline_changed"
    MEMBER_ADDED = "member_added"
    MEMBER_REMOVED = "member_removed"
    ATTACHMENT_ADDED = "attachment_added"
    ATTACHMENT_REMOVED = "attachment_removed"
    DOCUMENT_LINKED = "document_linked"
    DOCUMENT_UNLINKED = "document_unlinked"
    COMMENT_DELETED = "comment_deleted"
    OVERDUE = "overdue"


class TaskHistory(ImmutableModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    event = models.CharField(max_length=30, choices=HistoryEvent.choices)
    field = models.CharField(max_length=50, null=True, blank=True)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    reason = models.TextField(blank=True, default="")
    new_status = models.CharField(max_length=20, null=True, blank=True)
    context = models.JSONField(null=True, blank=True)
    occurred_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["task", "created_at"], name="th_task_created_idx"),
            models.Index(fields=["event", "occurred_at"], name="th_event_occurred_idx"),
            models.Index(fields=["actor", "created_at"], name="th_actor_created_idx"),
            models.Index(
                fields=["occurred_at"],
                name="th_done_partial_idx",
                condition=Q(event="status_changed", new_status="done"),
            ),
        ]


class TaskAttachment(TimeStampedModel, SoftDeleteModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    storage_key = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=127)
    size = models.BigIntegerField()
    sha256 = models.CharField(max_length=64)


class ReminderKind(models.TextChoices):
    DEADLINE_SOON = "deadline_soon"
    OVERDUE = "overdue"


class TaskReminder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="reminders")
    kind = models.CharField(max_length=20, choices=ReminderKind.choices)
    deadline_snapshot = models.DateTimeField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task", "kind", "deadline_snapshot"], name="uniq_task_reminder")
        ]
