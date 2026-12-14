from django.db import models
from django.utils import timezone

from apps.common.models import UUIDModel


class OutboxStatus(models.TextChoices):
    PENDING = "pending", "Ожидает доставки"
    DELIVERED = "delivered", "Доставлено"
    DEAD = "dead", "Исчерпаны попытки"


class OutboxEvent(UUIDModel):
    """Доменное событие, записанное в той же транзакции, что и бизнес-изменение (ADR-006).

    В payload только идентификаторы и технические поля, без ПДн.
    """

    event_type = models.CharField(max_length=100, db_index=True)
    payload = models.JSONField(default=dict)
    aggregate_type = models.CharField(max_length=50, blank=True, default="")
    aggregate_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=OutboxStatus.choices, default=OutboxStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    last_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "next_attempt_at"], name="outbox_status_next_idx"),
            models.Index(fields=["status", "created_at"], name="outbox_status_created_idx"),
        ]

    def __str__(self):
        return f"{self.event_type} {self.pk} [{self.status}]"


class OutboxDelivery(UUIDModel):
    """Факт успешной обработки события подписчиком. unique(event, subscriber) — идемпотентность."""

    event = models.ForeignKey(OutboxEvent, on_delete=models.CASCADE, related_name="deliveries")
    subscriber = models.CharField(max_length=100)
    delivered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "subscriber"], name="outbox_delivery_unique"),
        ]
