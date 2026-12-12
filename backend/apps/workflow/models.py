from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.common.models import ImmutableModel, TimeStampedModel, UUIDModel


class WorkflowDefinition(UUIDModel):
    """Версия описания процесса (ADR-007). Опубликованная версия не меняется: правка = новая версия."""

    code = models.CharField(max_length=60)
    version = models.PositiveSmallIntegerField()
    object_type = models.CharField(max_length=50)
    trigger = models.CharField(max_length=60, blank=True, default="")
    spec = models.JSONField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["code", "version"], name="wf_definition_code_version")]

    def __str__(self):
        return f"{self.code} v{self.version}"


class InstanceStatus(models.TextChoices):
    RUNNING = "running", "На согласовании"
    APPROVED = "approved", "Согласовано"
    REJECTED = "rejected", "Отклонено"
    RETURNED = "returned", "Возвращено на доработку"
    CANCELLED = "cancelled", "Отозвано"
    FAILED = "failed", "Не удалось запустить"


class WorkflowInstance(TimeStampedModel):
    """Запущенный процесс по объекту домена. Идёт по версии определения, с которой начался."""

    definition = models.ForeignKey(WorkflowDefinition, on_delete=models.PROTECT, related_name="instances")
    code = models.CharField(max_length=60)
    object_type = models.CharField(max_length=50)
    object_id = models.UUIDField()
    title = models.CharField(max_length=255, blank=True, default="")
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    initiator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    context = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=InstanceStatus.choices, default=InstanceStatus.RUNNING)
    current_step = models.SmallIntegerField(default=0)
    finished_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["object_type", "object_id", "code"],
                condition=Q(status="running"),
                name="wf_one_running_per_object",
            )
        ]
        indexes = [models.Index(fields=["object_type", "object_id"], name="wf_instance_object_idx")]


class StepStatus(models.TextChoices):
    WAITING = "waiting", "Ожидает очереди"
    PENDING = "pending", "На решении"
    APPROVED = "approved", "Согласован"
    REJECTED = "rejected", "Отклонён"
    RETURNED = "returned", "Возвращён"
    SKIPPED = "skipped", "Пропущен"


class WorkflowStep(UUIDModel):
    instance = models.ForeignKey(WorkflowInstance, on_delete=models.CASCADE, related_name="steps")
    index = models.PositiveSmallIntegerField()
    key = models.CharField(max_length=60)
    mode = models.CharField(max_length=3, default="any")  # any | all
    spec = models.JSONField(default=dict)  # снимок описания шага
    status = models.CharField(max_length=10, choices=StepStatus.choices, default=StepStatus.WAITING)
    due_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    remind_sent_at = models.DateTimeField(null=True, blank=True)
    overdue_notified_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["index"]
        constraints = [models.UniqueConstraint(fields=["instance", "index"], name="wf_step_instance_index")]
        indexes = [models.Index(fields=["status", "due_at"], name="wf_step_status_due_idx")]


class WorkflowAssignee(UUIDModel):
    step = models.ForeignKey(WorkflowStep, on_delete=models.CASCADE, related_name="assignees")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    decision = models.CharField(max_length=10, null=True, blank=True)  # approved | rejected | returned
    comment = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    is_escalation = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["step", "user"], name="wf_assignee_step_user")]
        indexes = [models.Index(fields=["user", "decision"], name="wf_assignee_user_decision_idx")]


class WorkflowEvent(ImmutableModel):
    """Неизменяемая история экземпляра (триггер PostgreSQL + QuerySet + модель)."""

    id = models.UUIDField(primary_key=True, editable=False)
    instance = models.ForeignKey(WorkflowInstance, on_delete=models.CASCADE, related_name="events")
    step = models.ForeignKey(WorkflowStep, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    event = models.CharField(max_length=30)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["instance", "created_at"], name="wf_event_instance_idx")]
