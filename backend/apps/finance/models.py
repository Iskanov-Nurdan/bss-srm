"""Финансовое ядро (FIN-04..07). Деньги: Decimal(14,2), валюта KGS. Проведённые операции и платежи
неизменяемы (триггер PostgreSQL допускает только переход posted -> reversed); исправление - сторно."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.common.models import SoftDeleteModel, TimeStampedModel, UUIDModel

CURRENCY = "KGS"
MONEY = {"max_digits": 14, "decimal_places": 2}


class _Base(TimeStampedModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        abstract = True


class AccountKind(models.TextChoices):
    BANK = "bank", "Расчётный счёт"
    CASH = "cash", "Касса"
    WALLET = "wallet", "Кошелёк"


class FinAccount(_Base, SoftDeleteModel):
    company = models.ForeignKey("organizations.Company", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    kind = models.CharField(max_length=10, choices=AccountKind.choices)
    name = models.CharField(max_length=150)
    currency = models.CharField(max_length=3, default=CURRENCY)
    number = models.CharField(max_length=64, blank=True, default="")
    opening_balance = models.DecimalField(default=0, **MONEY)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["company_id", "name"]
        constraints = [
            models.CheckConstraint(condition=Q(currency="KGS"), name="finaccount_currency_kgs"),
            models.UniqueConstraint(
                fields=["company", "name"], condition=Q(is_deleted=False), name="uniq_finaccount_name"
            ),
        ]


class Direction(models.TextChoices):
    IN = "in", "Приход"
    OUT = "out", "Расход"


class FinCategory(_Base, SoftDeleteModel):
    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=150)
    direction = models.CharField(max_length=10, choices=[("income", "Доход"), ("expense", "Расход")])
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Ожидает проведения"
    POSTED = "posted", "Проведён"
    CANCELLED = "cancelled", "Отменён"
    REVERSED = "reversed", "Сторнирован"


class PaymentMethod(models.TextChoices):
    CASH = "cash", "Наличные"
    CARD = "card", "Карта"
    BANK = "bank", "Банк"
    QR = "qr", "QR"
    OTHER = "other", "Другое"


class Payment(_Base):
    number = models.CharField(max_length=32, unique=True)
    company = models.ForeignKey("organizations.Company", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    account = models.ForeignKey(FinAccount, on_delete=models.PROTECT, related_name="payments")
    payer = models.ForeignKey(
        "directory.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    payer_name = models.CharField(max_length=255, blank=True, default="")
    direction = models.CharField(max_length=10, choices=[("incoming", "Входящий"), ("outgoing", "Исходящий")])
    method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    amount = models.DecimalField(**MONEY)
    paid_at = models.DateTimeField()
    external_ref = models.CharField(max_length=128, null=True, blank=True)
    status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    comment = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-paid_at", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive"),
            models.UniqueConstraint(
                fields=["account", "external_ref"],
                condition=Q(external_ref__isnull=False),
                name="uniq_payment_account_external_ref",
            ),
        ]
        indexes = [models.Index(fields=["paid_at"], name="payment_paid_at_idx")]


class TxStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    POSTED = "posted", "Проведена"
    REVERSED = "reversed", "Сторнирована"


class Transaction(_Base):
    """Проводка по счёту. После проведения неизменяема; сторно создаёт обратную проводку."""

    company = models.ForeignKey("organizations.Company", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    account = models.ForeignKey(FinAccount, on_delete=models.PROTECT, related_name="transactions")
    direction = models.CharField(max_length=10, choices=Direction.choices)
    amount = models.DecimalField(**MONEY)
    currency = models.CharField(max_length=3, default=CURRENCY)
    occurred_on = models.DateField()
    category = models.ForeignKey(
        FinCategory, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    payment = models.ForeignKey(
        Payment, null=True, blank=True, on_delete=models.PROTECT, related_name="transactions"
    )
    status = models.CharField(max_length=10, choices=TxStatus.choices, default=TxStatus.DRAFT)
    reversal_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversals"
    )
    transfer_group = models.UUIDField(null=True, blank=True)
    description = models.CharField(max_length=500, blank=True, default="")
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-occurred_on", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="transaction_amount_positive"),
            models.UniqueConstraint(
                fields=["reversal_of"],
                condition=Q(reversal_of__isnull=False),
                name="uniq_transaction_reversal",
            ),
            # платёж проводится один раз: вторая прямая проводка по нему невозможна на уровне БД
            models.UniqueConstraint(
                fields=["payment"],
                condition=Q(payment__isnull=False, reversal_of__isnull=True),
                name="uniq_transaction_per_payment",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "occurred_on"], name="tx_company_date_idx"),
            models.Index(fields=["account", "occurred_on"], name="tx_account_date_idx"),
        ]


class InvoiceStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    ISSUED = "issued", "Выставлен"
    PARTIALLY_PAID = "partially_paid", "Частично оплачен"
    PAID = "paid", "Оплачен"
    OVERDUE = "overdue", "Просрочен"
    VOID = "void", "Аннулирован"


class Invoice(_Base, SoftDeleteModel):
    number = models.CharField(max_length=32, blank=True, default="")  # присваивается при выставлении
    company = models.ForeignKey("organizations.Company", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey(
        "organizations.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    direction = models.CharField(
        max_length=10, choices=[("outgoing", "Нам платят"), ("incoming", "Мы платим")], default="outgoing"
    )
    person = models.ForeignKey(
        "directory.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    party_name = models.CharField(max_length=255, blank=True, default="")
    student = models.ForeignKey(
        "education.Student", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices"
    )
    issued_on = models.DateField(null=True, blank=True)
    due_on = models.DateField()
    total = models.DecimalField(default=0, **MONEY)
    paid_total = models.DecimalField(default=0, **MONEY)
    status = models.CharField(max_length=15, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    void_reason = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(paid_total__gte=0) & Q(paid_total__lte=F("total")),
                name="invoice_paid_within_total",
            ),
            models.UniqueConstraint(
                fields=["company", "number"], condition=~Q(number=""), name="uniq_invoice_company_number"
            ),
        ]
        indexes = [
            models.Index(fields=["status", "due_on"], name="invoice_status_due_idx"),
            models.Index(fields=["student"], name="invoice_student_idx"),
        ]


class InvoiceLine(UUIDModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    title = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    unit_price = models.DecimalField(**MONEY)
    discount = models.DecimalField(default=0, **MONEY)
    amount = models.DecimalField(**MONEY)
    category = models.ForeignKey(
        FinCategory, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    enrollment = models.ForeignKey(
        "education.Enrollment", null=True, blank=True, on_delete=models.PROTECT, related_name="invoice_lines"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]


class PaymentAllocation(UUIDModel):
    """Часть платежа, зачтённая в счёт. Строки только добавляются; при сторно проставляется reversed_at (один раз)."""

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="allocations")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(**MONEY)
    reversed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="allocation_amount_positive"),
        ]


class NumberCounter(models.Model):
    """Последовательности номеров: счета - по компании и году, платежи - по году (company = NULL)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10)
    company = models.ForeignKey(
        "organizations.Company", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    year = models.PositiveSmallIntegerField()
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "company", "year"], nulls_distinct=False, name="uniq_number_counter"
            )
        ]


# ============================================================ возвраты и скидки (EDU-19, EDU-18)
class RefundStatus(models.TextChoices):
    REQUESTED = "requested", "Заявление"
    APPROVAL = "approval", "На согласовании"
    APPROVED = "approved", "Согласован"
    PAID = "paid", "Выплачен"
    REJECTED = "rejected", "Отклонён"


class Refund(_Base):
    """Возврат оплаты по зачислению. Сумма не больше фактически оплаченного по платежу; выплата - исходящий платёж."""

    enrollment = models.ForeignKey("education.Enrollment", on_delete=models.PROTECT, related_name="+")
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    company = models.ForeignKey("organizations.Company", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="+")
    reason = models.CharField(max_length=500)
    calculated_amount = models.DecimalField(**MONEY)
    amount = models.DecimalField(**MONEY)
    status = models.CharField(max_length=10, choices=RefundStatus.choices, default=RefundStatus.REQUESTED)
    workflow_instance_id = models.UUIDField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    payout_payment = models.ForeignKey(
        Payment, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="refund_amount_positive"),
            models.CheckConstraint(condition=Q(calculated_amount__gte=0), name="refund_calc_not_negative"),
        ]
        indexes = [models.Index(fields=["status", "branch"], name="refund_status_branch_idx")]


class DiscountKind(models.TextChoices):
    PERCENT = "percent", "Процент"
    AMOUNT = "amount", "Сумма"


class DiscountStatus(models.TextChoices):
    REQUESTED = "requested", "Запрошена"
    APPROVED = "approved", "Утверждена"
    REJECTED = "rejected", "Отклонена"
    CANCELLED = "cancelled", "Отменена"


class Discount(_Base):
    """Скидка зачисления. Действует только утверждённая; уменьшает неоплаченную часть графика, оплаченные счета не трогает."""

    enrollment = models.ForeignKey("education.Enrollment", on_delete=models.PROTECT, related_name="+")
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=8, choices=DiscountKind.choices)
    value = models.DecimalField(max_digits=14, decimal_places=2)  # процент или сумма
    amount = models.DecimalField(**MONEY)  # сумма скидки в сомах на момент заявки
    percent = models.DecimalField(max_digits=6, decimal_places=2)  # эквивалент в процентах от цены
    reason = models.CharField(max_length=500)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=DiscountStatus.choices, default=DiscountStatus.REQUESTED)
    auto_approved = models.BooleanField(default=False)
    applied_amount = models.DecimalField(default=0, **MONEY)
    workflow_instance_id = models.UUIDField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="discount_amount_positive"),
            models.CheckConstraint(
                condition=Q(applied_amount__gte=0, applied_amount__lte=F("amount")),
                name="discount_applied_within_amount",
            ),
        ]
