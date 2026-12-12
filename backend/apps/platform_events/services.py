import datetime as dt
import logging

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from . import registry
from .models import OutboxDelivery, OutboxEvent, OutboxStatus

logger = logging.getLogger(__name__)

BATCH_SIZE = 50
BACKOFF_BASE_SECONDS = 10
BACKOFF_MAX_SECONDS = 3600


def max_attempts() -> int:
    return getattr(settings, "OUTBOX_MAX_ATTEMPTS", 8)


def stuck_after() -> dt.timedelta:
    return dt.timedelta(seconds=getattr(settings, "OUTBOX_STUCK_AFTER_SECONDS", 300))


def publish(event_type, payload=None, *, aggregate_type="", aggregate_id=None) -> OutboxEvent:
    """Записать событие. Вызывать ВНУТРИ бизнес-транзакции: откат уберёт и событие."""
    if not connection.in_atomic_block:
        raise RuntimeError("publish() вызывается только внутри transaction.atomic()")
    event = OutboxEvent.objects.create(
        event_type=event_type,
        payload=payload or {},
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
    )
    transaction.on_commit(_kick)
    return event


def _kick():
    # Если брокер недоступен, запрос не должен падать: событие подберёт периодическая задача.
    try:
        from .tasks import dispatch

        dispatch.delay()
    except Exception:  # noqa: BLE001
        logger.warning("outbox: не удалось поставить dispatch в очередь", exc_info=True)


def _backoff(attempts: int) -> dt.timedelta:
    return dt.timedelta(seconds=min(BACKOFF_BASE_SECONDS * 2 ** (attempts - 1), BACKOFF_MAX_SECONDS))


def _deliver(event: OutboxEvent, now) -> None:
    handlers = registry.subscribers(event.event_type)
    done = set(event.deliveries.values_list("subscriber", flat=True))
    failed = []
    for name, handler in handlers.items():
        if name in done:
            continue
        try:
            # Побочные эффекты обработчика в БД и отметка доставки фиксируются вместе.
            with transaction.atomic():
                handler(event)
                OutboxDelivery.objects.create(event=event, subscriber=name)
        except Exception as exc:  # noqa: BLE001
            logger.exception("outbox: подписчик %s упал на событии %s", name, event.pk)
            failed.append(f"{name}: {type(exc).__name__}")
    if not failed:
        event.status = OutboxStatus.DELIVERED
        event.delivered_at = now
        event.last_error = ""
    else:
        event.attempts += 1
        event.last_error = "; ".join(failed)[:200]
        if event.attempts >= max_attempts():
            event.status = OutboxStatus.DEAD
        else:
            event.next_attempt_at = now + _backoff(event.attempts)
    event.save(update_fields=["status", "attempts", "last_error", "next_attempt_at", "delivered_at"])


def dispatch_pending(batch_size=BATCH_SIZE) -> int:
    """Обработать готовые события. SKIP LOCKED: параллельные воркеры не берут одно событие."""
    now = timezone.now()
    with transaction.atomic():
        events = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(status=OutboxStatus.PENDING, next_attempt_at__lte=now)
            .order_by("created_at")[:batch_size]
        )
        for event in events:
            _deliver(event, now)
    return len(events)


def retry_dead(event_ids=None) -> int:
    """Вернуть «мёртвые» события в очередь (после исправления причины)."""
    qs = OutboxEvent.objects.filter(status=OutboxStatus.DEAD)
    if event_ids is not None:
        qs = qs.filter(pk__in=event_ids)
    return qs.update(status=OutboxStatus.PENDING, attempts=0, next_attempt_at=timezone.now())


def stuck_count() -> int:
    """Застрявшие: DEAD или PENDING старше порога (воркер не успевает/не работает)."""
    threshold = timezone.now() - stuck_after()
    return (
        OutboxEvent.objects.filter(status=OutboxStatus.DEAD).count()
        + OutboxEvent.objects.filter(status=OutboxStatus.PENDING, created_at__lt=threshold).count()
    )


def cleanup(days=30) -> int:
    cutoff = timezone.now() - dt.timedelta(days=days)
    deleted, _ = OutboxEvent.objects.filter(status=OutboxStatus.DELIVERED, delivered_at__lt=cutoff).delete()
    return deleted
