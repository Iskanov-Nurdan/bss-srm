"""Продажи: воронки, лиды, клиенты, контакты, сделки (docs/modules/crm)."""

from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteManager, SoftDeleteModel, TimeStampedModel


class _Base(TimeStampedModel, SoftDeleteModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "all_objects"


class PipelineKind(models.TextChoices):
    EDUCATION = "education", "Обучение"
    B2B = "b2b", "B2B"


class Pipeline(_Base):
    """Воронка. `branch` пуст - воронка общая для всей организации."""

    title = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=PipelineKind.choices, default=PipelineKind.EDUCATION)
    is_active = models.BooleanField(default=True)
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["title", "id"]

    def __str__(self):
        return self.title


class PipelineStage(_Base):
    pipeline = models.ForeignKey(Pipeline, on_delete=models.PROTECT, related_name="stages")
    title = models.CharField(max_length=100)
    order = models.PositiveIntegerField()
    probability = models.PositiveSmallIntegerField(default=0)
    is_won = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)

    class Meta(_Base.Meta):
        ordering = ["pipeline", "order"]
        constraints = [
            models.UniqueConstraint(
                fields=["pipeline", "order"],
                condition=models.Q(is_deleted=False),
                name="uniq_stage_order",
            ),
            models.CheckConstraint(
                condition=~(models.Q(is_won=True) & models.Q(is_lost=True)), name="stage_not_both"
            ),
            models.CheckConstraint(
                condition=models.Q(probability__gte=0, probability__lte=100), name="stage_probability_range"
            ),
        ]

    def __str__(self):
        return self.title


class LeadStatus(models.TextChoices):
    NEW = "new", "Новый"
    CONTACTED = "contacted", "В работе"
    QUALIFIED = "qualified", "Квалифицирован"
    CONVERTED = "converted", "Конвертирован"
    DISQUALIFIED = "disqualified", "Отклонён"


class Lead(_Base):
    person = models.ForeignKey(
        "directory.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    raw_name = models.CharField(max_length=255, blank=True, default="")
    raw_phone = models.CharField(max_length=32, blank=True, default="")
    phone_normalized = models.CharField(max_length=32, blank=True, default="")
    raw_email = models.CharField(max_length=254, blank=True, default="")
    source = models.CharField(max_length=100)
    interest = models.CharField(max_length=255, blank=True, default="")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(max_length=20, choices=LeadStatus.choices, default=LeadStatus.NEW)
    disqualify_reason = models.CharField(max_length=255, blank=True, default="")
    converted_deal = models.ForeignKey(
        "crm.Deal", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="+")

    class Meta(_Base.Meta):
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["status", "owner"], name="lead_status_owner_idx"),
            models.Index(fields=["phone_normalized"], name="lead_phone_idx"),
        ]

    def __str__(self):
        return self.raw_name or self.raw_phone or str(self.pk)


class CustomerStatus(models.TextChoices):
    PROSPECT = "prospect", "Потенциальный"
    ACTIVE = "active", "Действующий"
    INACTIVE = "inactive", "Неактивный"


class Customer(_Base):
    """Клиент: коммерческая сторона контрагента. Реквизиты берутся из Counterparty."""

    counterparty = models.OneToOneField(
        "legal.Counterparty", on_delete=models.PROTECT, related_name="customer"
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    segment = models.CharField(max_length=64, blank=True, default="")
    since = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=CustomerStatus.choices, default=CustomerStatus.PROSPECT)
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="+")

    class Meta(_Base.Meta):
        ordering = ["-created_at", "id"]

    def __str__(self):
        return self.counterparty.name


class CustomerContact(_Base):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="contacts")
    person = models.ForeignKey("directory.Person", on_delete=models.PROTECT, related_name="+")
    role = models.CharField(max_length=100, blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta(_Base.Meta):
        ordering = ["-is_primary", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "person"],
                condition=models.Q(is_deleted=False),
                name="uniq_customer_contact",
            )
        ]

    def __str__(self):
        return f"{self.customer_id}:{self.person_id}"


class Deal(_Base):
    number = models.CharField(max_length=32, unique=True)
    pipeline = models.ForeignKey(Pipeline, on_delete=models.PROTECT, related_name="deals")
    stage = models.ForeignKey(PipelineStage, on_delete=models.PROTECT, related_name="deals")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="deals")
    title = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="KGS")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    expected_close = models.DateField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    lost_reason = models.CharField(max_length=255, blank=True, default="")
    course = models.ForeignKey(
        "education.Course", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Кто будет учиться (может отличаться от клиента-плательщика) и созданный по итогам студент.
    student_person = models.ForeignKey(
        "directory.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    student = models.ForeignKey(
        "education.Student", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="+")
    lock_version = models.PositiveIntegerField(default=1)

    class Meta(_Base.Meta):
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["pipeline", "stage"], name="deal_pipeline_stage_idx")]

    def __str__(self):
        return self.number
