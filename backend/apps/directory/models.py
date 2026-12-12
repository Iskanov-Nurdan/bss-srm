"""Единый справочник физических лиц (ADR-003): один человек - одна запись Person."""

from django.db import models

from apps.common.models import SoftDeleteManager, SoftDeleteModel, TimeStampedModel


class Person(TimeStampedModel, SoftDeleteModel):
    last_name = models.CharField(max_length=100)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, default="")
    birth_date = models.DateField(null=True, blank=True)
    merged_into = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="merged_from"
    )

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["last_name", "first_name"]
        base_manager_name = "all_objects"
        indexes = [
            models.Index(fields=["last_name", "first_name"], name="person_name_idx"),
            models.Index(fields=["birth_date"], name="person_birth_idx"),
        ]

    def __str__(self):
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)


class ContactKind(models.TextChoices):
    PHONE = "phone", "Телефон"
    EMAIL = "email", "Email"
    TELEGRAM = "telegram", "Telegram"
    WHATSAPP = "whatsapp", "WhatsApp"
    ADDRESS = "address", "Адрес"


class ContactPoint(TimeStampedModel, SoftDeleteModel):
    """Телефон, email, мессенджер или адрес лица. `value_normalized` служит для поиска дублей."""

    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="contacts")
    kind = models.CharField(max_length=20, choices=ContactKind.choices)
    value = models.CharField(max_length=254)
    value_normalized = models.CharField(max_length=254)
    is_primary = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-is_primary", "created_at"]
        base_manager_name = "all_objects"
        constraints = [
            models.UniqueConstraint(
                fields=["person", "kind", "value_normalized"],
                condition=models.Q(is_deleted=False),
                name="uniq_person_contact",
            )
        ]
        indexes = [models.Index(fields=["kind", "value_normalized"], name="contact_lookup_idx")]

    def __str__(self):
        return f"{self.kind}:{self.value}"
