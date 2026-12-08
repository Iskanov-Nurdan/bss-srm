import datetime as dt
import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="common.cleanup_idempotency_keys")
def cleanup_idempotency_keys():
    from .models import IdempotencyKey

    cutoff = timezone.now() - dt.timedelta(hours=24)
    deleted, _ = IdempotencyKey.objects.filter(created_at__lt=cutoff).delete()
    return deleted


@shared_task(name="common.cleanup_orphan_files")
def cleanup_orphan_files():
    """Удаляет объекты S3 без ссылок в БД старше 24 ч (последствия упавших загрузок)."""
    from django.core.files.storage import default_storage

    from apps.documents.models import DocumentVersion
    from apps.employees.models import EmployeeProfile
    from apps.tasks.models import TaskAttachment

    referenced = set(DocumentVersion.objects.values_list("storage_key", flat=True))
    referenced |= set(TaskAttachment.all_objects.values_list("storage_key", flat=True))
    referenced |= set(EmployeeProfile.objects.exclude(avatar_key=None).values_list("avatar_key", flat=True))
    cutoff = timezone.now() - dt.timedelta(hours=24)
    removed = 0

    def walk(path):
        dirs, files = default_storage.listdir(path)
        for d in dirs:
            yield from walk(f"{path}/{d}" if path else d)
        for f in files:
            yield f"{path}/{f}" if path else f

    for root in ("documents", "tasks", "avatars"):
        try:
            keys = list(walk(root))
        except (FileNotFoundError, OSError):
            continue
        for key in keys:
            if key in referenced:
                continue
            try:
                modified = default_storage.get_modified_time(key)
            except Exception:  # noqa: BLE001
                continue
            if timezone.is_naive(modified):
                modified = timezone.make_aware(modified, dt.UTC)
            if modified < cutoff:
                try:
                    default_storage.delete(key)
                    removed += 1
                except Exception:  # noqa: BLE001
                    logger.exception("orphan delete failed: %s", key)
    return removed
