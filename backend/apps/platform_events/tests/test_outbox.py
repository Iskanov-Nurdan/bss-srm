import datetime as dt

import pytest
from django.db import transaction
from django.utils import timezone

from apps.platform_events import registry, services
from apps.platform_events.models import OutboxDelivery, OutboxEvent, OutboxStatus
from apps.platform_events.tasks import dispatch

ET = "test.thing_happened"


@pytest.fixture
def handlers():
    calls = {"a": [], "b": []}
    state = {"fail_a": False}

    @registry.subscribe(ET, name="test.a")
    def a(event):
        if state["fail_a"]:
            raise ValueError("secret-pii@example.com")
        calls["a"].append(event.pk)

    @registry.subscribe(ET, name="test.b")
    def b(event):
        calls["b"].append(event.pk)

    yield calls, state
    registry.unsubscribe(ET, "test.a")
    registry.unsubscribe(ET, "test.b")


def _publish(**kw):
    with transaction.atomic():
        return services.publish(ET, {"x": 1}, **kw)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_publish_requires_transaction():
    with pytest.raises(RuntimeError):
        services.publish(ET, {})


@pytest.mark.django_db
def test_delivery_to_all_subscribers(handlers):
    calls, _ = handlers
    ev = _publish()
    assert services.dispatch_pending() == 1
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DELIVERED and ev.delivered_at
    assert calls["a"] == [ev.pk] and calls["b"] == [ev.pk]
    assert OutboxDelivery.objects.filter(event=ev).count() == 2


@pytest.mark.django_db
def test_no_subscribers_marks_delivered():
    ev = _publish()
    services.dispatch_pending()
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DELIVERED


@pytest.mark.django_db
def test_idempotent_consumer_not_called_twice(handlers):
    calls, _ = handlers
    ev = _publish()
    services.dispatch_pending()
    # повторная обработка того же события (например, гонка/ручной возврат) не вызывает обработчиков
    OutboxEvent.objects.filter(pk=ev.pk).update(status=OutboxStatus.PENDING)
    services.dispatch_pending()
    assert calls["a"] == [ev.pk] and calls["b"] == [ev.pk]
    assert OutboxDelivery.objects.filter(event=ev).count() == 2


@pytest.mark.django_db
def test_retry_with_backoff_only_failed_subscriber(handlers):
    calls, state = handlers
    state["fail_a"] = True
    ev = _publish()
    services.dispatch_pending()
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.PENDING and ev.attempts == 1
    assert ev.next_attempt_at > timezone.now()
    assert (
        "ValueError" in ev.last_error and "secret" not in ev.last_error
    )  # текст исключения (ПДн) не сохраняется
    assert calls["b"] == [ev.pk] and calls["a"] == []
    # пока не наступило время повтора, событие не берётся
    assert services.dispatch_pending() == 0
    # сбой устранён, время подошло
    state["fail_a"] = False
    OutboxEvent.objects.filter(pk=ev.pk).update(next_attempt_at=timezone.now() - dt.timedelta(seconds=1))
    assert services.dispatch_pending() == 1
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DELIVERED
    assert calls["a"] == [ev.pk]
    assert calls["b"] == [ev.pk]  # успешный подписчик повторно не вызывался


@pytest.mark.django_db
def test_dead_after_max_attempts_and_retry_dead(handlers, settings):
    _, state = handlers
    settings.OUTBOX_MAX_ATTEMPTS = 2
    state["fail_a"] = True
    ev = _publish()
    for _ in range(2):
        OutboxEvent.objects.filter(pk=ev.pk).update(next_attempt_at=timezone.now())
        services.dispatch_pending()
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DEAD and ev.attempts == 2
    assert services.stuck_count() == 1
    state["fail_a"] = False
    assert services.retry_dead() == 1
    services.dispatch_pending()
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DELIVERED
    assert services.stuck_count() == 0


@pytest.mark.django_db
def test_stuck_count_old_pending(settings):
    settings.OUTBOX_STUCK_AFTER_SECONDS = 60
    fresh = _publish()
    old = _publish()
    OutboxEvent.objects.filter(pk=old.pk).update(created_at=timezone.now() - dt.timedelta(seconds=120))
    assert services.stuck_count() == 1
    assert OutboxEvent.objects.filter(pk=fresh.pk).exists()


@pytest.mark.django_db
def test_rollback_discards_event(handlers):
    class Boom(Exception):
        pass

    with pytest.raises(Boom):
        with transaction.atomic():
            services.publish(ET, {})
            raise Boom
    assert OutboxEvent.objects.count() == 0


@pytest.mark.django_db
def test_failing_handler_side_effects_rolled_back(handlers):
    """Частичная запись упавшего обработчика не остаётся (savepoint), отметка доставки не создаётся."""
    registry.unsubscribe(ET, "test.a")
    registry.unsubscribe(ET, "test.b")

    @registry.subscribe(ET, name="test.partial")
    def partial(event):
        OutboxEvent.objects.create(event_type="side.effect")
        raise RuntimeError

    try:
        ev = _publish()
        services.dispatch_pending()
    finally:
        registry.unsubscribe(ET, "test.partial")
    assert not OutboxEvent.objects.filter(event_type="side.effect").exists()
    assert OutboxDelivery.objects.filter(event=ev).count() == 0


@pytest.mark.django_db
def test_duplicate_subscriber_name_rejected():
    @registry.subscribe(ET, name="test.dup")
    def one(event):
        pass

    try:
        with pytest.raises(RuntimeError):

            @registry.subscribe(ET, name="test.dup")
            def two(event):
                pass
    finally:
        registry.unsubscribe(ET, "test.dup")


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_commit_triggers_dispatch_task(handlers):
    calls, _ = handlers
    ev = _publish()  # CELERY_TASK_ALWAYS_EAGER: on_commit -> dispatch выполняется сразу
    ev.refresh_from_db()
    assert ev.status == OutboxStatus.DELIVERED and calls["a"] == [ev.pk]


@pytest.mark.django_db
def test_dispatch_task_drains_batches(handlers):
    for _ in range(services.BATCH_SIZE + 3):
        _publish()
    assert dispatch() == services.BATCH_SIZE + 3
    assert not OutboxEvent.objects.filter(status=OutboxStatus.PENDING).exists()


@pytest.mark.django_db
def test_cleanup_removes_old_delivered():
    ev = _publish()
    services.dispatch_pending()
    OutboxEvent.objects.filter(pk=ev.pk).update(delivered_at=timezone.now() - dt.timedelta(days=40))
    keep = _publish()
    assert services.cleanup() == 1
    assert OutboxEvent.objects.filter(pk=keep.pk).exists()


@pytest.mark.django_db
def test_broker_down_does_not_break_commit(monkeypatch):
    from apps.platform_events import tasks

    def boom(*a, **k):
        raise ConnectionError

    monkeypatch.setattr(tasks.dispatch, "delay", boom)
    services._kick()  # не бросает
