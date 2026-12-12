"""Единый справочник контрагентов (docs/modules/legal/counterparties.md)."""

from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteManager, SoftDeleteModel, TimeStampedModel


class CounterpartyKind(models.TextChoices):
    COMPANY = "company", "Организация"
    PERSON = "person", "Физическое лицо"


class Counterparty(TimeStampedModel, SoftDeleteModel):
    kind = models.CharField(max_length=20, choices=CounterpartyKind.choices)
    person = models.ForeignKey(
        "directory.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="counterparties"
    )
    name = models.CharField(max_length=255)
    legal_name = models.CharField(max_length=255, blank=True, default="")
    inn = models.CharField(max_length=14, null=True, blank=True)
    address = models.CharField(max_length=255, blank=True, default="")
    bank_details = models.JSONField(default=dict, blank=True)
    is_supplier = models.BooleanField(default=False)
    is_customer = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    merged_into = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="merged_from"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "directory_counterparty"
        ordering = ["name", "id"]
        base_manager_name = "all_objects"
        constraints = [
            models.UniqueConstraint(
                fields=["inn"],
                condition=models.Q(inn__isnull=False, is_deleted=False),
                name="uniq_counterparty_inn",
            ),
            models.UniqueConstraint(
                fields=["person"],
                condition=models.Q(kind="person", person__isnull=False, is_deleted=False),
                name="uniq_counterparty_person",
            ),
            models.CheckConstraint(
                condition=models.Q(kind="person", person__isnull=False)
                | models.Q(kind="company", person__isnull=True),
                name="counterparty_kind_person_ck",
            ),
        ]
        indexes = [models.Index(fields=["name"], name="counterparty_name_idx")]

    def __str__(self):
        return self.name
