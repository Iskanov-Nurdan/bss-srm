import datetime as dt
import uuid
import zoneinfo

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.common.models import TimeStampedModel


class OrganizationManager(models.Manager):
    def get_solo(self):
        obj = self.order_by("created_at").first()
        if obj is None:
            obj, _ = self.get_or_create(singleton=True, defaults={"name": "Организация"})
        return obj


def default_working_days():
    return [1, 2, 3, 4, 5]


class Organization(TimeStampedModel):
    # singleton: уникальная константа + CHECK
    singleton = models.BooleanField(default=True, unique=True, editable=False)
    name = models.CharField(max_length=255)
    timezone = models.CharField(max_length=64, default="Asia/Bishkek")
    working_days = ArrayField(models.PositiveSmallIntegerField(), default=default_working_days)
    workday_start = models.TimeField(default=dt.time(9, 0))
    workday_end = models.TimeField(default=dt.time(18, 0))

    objects = OrganizationManager()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(singleton=True), name="organization_singleton")
        ]

    @property
    def tz(self):
        return zoneinfo.ZoneInfo(self.timezone)

    def __str__(self):
        return self.name


class Holiday(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="holidays")
    date = models.DateField()
    name = models.CharField(max_length=150)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "date"], name="uniq_holiday_org_date")]
        ordering = ["date"]


class Department(TimeStampedModel):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="departments")
    name = models.CharField(max_length=150)
    code = models.SlugField(max_length=50, unique=True)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Company(TimeStampedModel):
    """Юрлицо внутри организации (WORKFORCE §2)."""

    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="companies")
    name = models.CharField(max_length=255)
    legal_name = models.CharField(max_length=255, blank=True, default="")
    inn = models.CharField(max_length=14, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["inn"], condition=~models.Q(inn=""), name="uniq_company_inn_not_blank"
            )
        ]

    def __str__(self):
        return self.name


class Branch(TimeStampedModel):
    """Филиал - место работы и отметок. Не источник прав (WORKFORCE §2)."""

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="branches")
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255, blank=True, default="")
    timezone = models.CharField(max_length=64, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def tz(self):
        if self.timezone:
            return zoneinfo.ZoneInfo(self.timezone)
        return Organization.objects.get_solo().tz
