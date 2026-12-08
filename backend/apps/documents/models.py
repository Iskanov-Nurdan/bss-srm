import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import Q

from apps.common.models import SoftDeleteModel, TimeStampedModel

from .managers import DocumentManager


class Confidentiality(models.TextChoices):
    INTERNAL = "internal", "Внутренний"
    DEPARTMENT = "department", "Отдел"
    CONFIDENTIAL = "confidential", "Конфиденциальный"


class AccessLevel(models.TextChoices):
    VIEW = "view"
    DOWNLOAD = "download"
    EDIT = "edit"
    MANAGE = "manage"


LEVEL_RANK = {"view": 1, "download": 2, "edit": 3, "manage": 4}
RANK_LEVEL = {v: k for k, v in LEVEL_RANK.items()}
CONF_RANK = {"internal": 0, "department": 1, "confidential": 2}


class DocumentCategory(TimeStampedModel):
    department = models.ForeignKey(
        "organizations.Department",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="doc_categories",
    )
    name = models.CharField(max_length=150)
    code = models.SlugField(max_length=64, unique=True)
    default_confidentiality = models.CharField(
        max_length=20, choices=Confidentiality.choices, default=Confidentiality.INTERNAL
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "document categories"


class CategoryAccess(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(DocumentCategory, on_delete=models.CASCADE, related_name="grants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="category_grants",
    )
    department = models.ForeignKey(
        "organizations.Department",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="category_grants",
    )
    level = models.CharField(max_length=10, choices=AccessLevel.choices)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(user__isnull=False) & Q(department__isnull=True))
                | (Q(user__isnull=True) & Q(department__isnull=False)),
                name="category_access_user_xor_department",
            ),
            models.UniqueConstraint(
                fields=["category", "user"], condition=Q(user__isnull=False), name="uniq_category_access_user"
            ),
            models.UniqueConstraint(
                fields=["category", "department"],
                condition=Q(department__isnull=False),
                name="uniq_category_access_department",
            ),
        ]


class Document(TimeStampedModel, SoftDeleteModel):
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True, default="")
    department = models.ForeignKey(
        "organizations.Department", on_delete=models.PROTECT, related_name="documents"
    )
    category = models.ForeignKey(DocumentCategory, on_delete=models.PROTECT, related_name="documents")
    tags = ArrayField(models.CharField(max_length=50), default=list, blank=True)
    confidentiality = models.CharField(max_length=20, choices=Confidentiality.choices)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_documents"
    )
    current_version = models.ForeignKey(
        "documents.DocumentVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    linked_tasks = models.ManyToManyField(
        "tasks.Task", through="documents.DocumentTaskLink", related_name="linked_documents", blank=True
    )

    objects = DocumentManager()
    all_objects = models.Manager()

    def __str__(self):
        return self.title

    class Meta:
        indexes = [
            GinIndex(fields=["tags"], name="document_tags_gin"),
            models.Index(fields=["is_deleted", "is_archived"], name="document_deleted_archived_idx"),
            models.Index(fields=["department"]),
            models.Index(fields=["category"]),
        ]


class DocumentVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="versions")
    version = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=127)
    size = models.BigIntegerField()
    sha256 = models.CharField(max_length=64)
    comment = models.CharField(max_length=500, blank=True, default="")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "version"], name="uniq_document_version")]
        ordering = ["-version"]


class DocumentAccess(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="grants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="document_grants"
    )
    level = models.CharField(max_length=10, choices=AccessLevel.choices)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "user"], name="uniq_document_access")]


class DocumentTaskLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="task_links")
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="document_links")
    linked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "task"], name="uniq_document_task_link")]
