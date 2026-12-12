import uuid

from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteManager, SoftDeleteModel, TimeStampedModel


class EmployeeProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, primary_key=True, on_delete=models.CASCADE, related_name="profile"
    )
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    company = models.ForeignKey(
        "organizations.Company", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    position = models.CharField(max_length=150, blank=True, default="")
    position_ref = models.ForeignKey(
        "employees.Position", null=True, blank=True, on_delete=models.PROTECT, related_name="profiles"
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subordinate_profiles",
    )
    phone = models.CharField(max_length=32, blank=True, default="")
    hire_date = models.DateField(null=True, blank=True)
    avatar_key = models.CharField(max_length=255, null=True, blank=True)
    avatar_updated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"profile:{self.user_id}"


class _Base(TimeStampedModel, SoftDeleteModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "all_objects"


class Position(_Base):
    """Должность и штатные единицы. `company` пуст - должность общая для организации."""

    company = models.ForeignKey(
        "organizations.Company", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    title = models.CharField(max_length=150)
    headcount = models.PositiveSmallIntegerField(default=1)
    note = models.CharField(max_length=500, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta(_Base.Meta):
        ordering = ["title", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "department", "title"],
                condition=models.Q(is_deleted=False),
                nulls_distinct=False,
                name="uniq_position_title",
            ),
            models.CheckConstraint(condition=models.Q(headcount__gte=1), name="position_headcount_positive"),
        ]

    def __str__(self):
        return self.title


class ChecklistKind(models.TextChoices):
    ONBOARDING = "onboarding", "Приём"
    OFFBOARDING = "offboarding", "Увольнение"


class AssigneeKind(models.TextChoices):
    HR = "hr", "HR"
    MANAGER = "manager", "Руководитель"
    IT = "it", "IT"
    EMPLOYEE = "employee", "Сотрудник"


class ItemAction(models.TextChoices):
    NONE = "", "Вручную"
    REVOKE_ACCESS = "revoke_access", "Отзыв доступа (деактивация учётной записи)"
    HANDOVER_TASKS = "handover_tasks", "Передача открытых задач"
    ASSETS = "assets", "Возврат имущества"


class ChecklistTemplate(_Base):
    kind = models.CharField(max_length=12, choices=ChecklistKind.choices)
    title = models.CharField(max_length=150)
    department = models.ForeignKey(
        "organizations.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    is_active = models.BooleanField(default=True)

    class Meta(_Base.Meta):
        ordering = ["kind", "title", "id"]

    def __str__(self):
        return self.title


class ChecklistTemplateItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(ChecklistTemplate, on_delete=models.CASCADE, related_name="items")
    order = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=255)
    assignee_kind = models.CharField(max_length=10, choices=AssigneeKind.choices, default=AssigneeKind.HR)
    is_blocking = models.BooleanField(default=False)
    action = models.CharField(max_length=20, choices=ItemAction.choices, blank=True, default="")
    due_offset_days = models.SmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["template", "order"], name="uniq_template_item_order")]


class RunStatus(models.TextChoices):
    ACTIVE = "active", "Выполняется"
    DONE = "done", "Завершён"
    CANCELLED = "cancelled", "Отменён"


class ApprovalStatus(models.TextChoices):
    NONE = "", "Не требуется"
    PENDING = "pending", "На согласовании"
    APPROVED = "approved", "Согласовано"


class ChecklistRun(_Base):
    template = models.ForeignKey(
        ChecklistTemplate, null=True, blank=True, on_delete=models.PROTECT, related_name="runs"
    )
    kind = models.CharField(max_length=12, choices=ChecklistKind.choices)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="checklist_runs"
    )
    status = models.CharField(max_length=10, choices=RunStatus.choices, default=RunStatus.ACTIVE)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)  # последний рабочий день (увольнение)
    handover_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    note = models.CharField(max_length=500, blank=True, default="")
    # увольнение: решение того, кто вправе действовать над учётной записью (ранги, can_act_on_user)
    approval_status = models.CharField(
        max_length=10, choices=ApprovalStatus.choices, blank=True, default=ApprovalStatus.NONE
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    workflow_instance_id = models.UUIDField(null=True, blank=True)
    access_revoked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta(_Base.Meta):
        ordering = ["-created_at", "id"]
        constraints = [
            # один активный чек-лист каждого вида на сотрудника: повторный запуск не создаёт второй
            models.UniqueConstraint(
                fields=["user", "kind"],
                condition=models.Q(status="active", is_deleted=False),
                name="uniq_active_checklist_run",
            )
        ]


class ChecklistRunItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(ChecklistRun, on_delete=models.CASCADE, related_name="items")
    order = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=255)
    assignee_kind = models.CharField(max_length=10, choices=AssigneeKind.choices, default=AssigneeKind.HR)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    is_blocking = models.BooleanField(default=False)
    action = models.CharField(max_length=20, choices=ItemAction.choices, blank=True, default="")
    due_on = models.DateField(null=True, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)
    done_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    note = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["run", "order"], name="uniq_run_item_order")]
