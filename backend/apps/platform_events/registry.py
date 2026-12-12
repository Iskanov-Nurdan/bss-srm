"""Реестр подписчиков: модули подписываются, не импортируя друг друга.

    # apps/<module>/event_handlers.py
    @subscribe("task.created", name="reports.invalidate_dashboard")
    def on_task_created(event): ...

Обработчик получает OutboxEvent и обязан быть идемпотентным (ключ — event.id). Доставка
at-least-once; повторный вызов для того же (event, name) после успеха исключён уникальным
ограничением OutboxDelivery, но после сбоя обработчик может быть вызван снова.
"""

from collections import defaultdict
from collections.abc import Callable

_handlers: dict[str, dict[str, Callable]] = defaultdict(dict)


def subscribe(event_type: str, *, name: str):
    def deco(fn):
        existing = _handlers[event_type].get(name)
        if existing is not None and existing is not fn:
            raise RuntimeError(f"Подписчик {name!r} на {event_type!r} уже зарегистрирован")
        _handlers[event_type][name] = fn
        return fn

    return deco


def subscribers(event_type: str) -> dict[str, Callable]:
    return dict(_handlers.get(event_type, {}))


def unsubscribe(event_type: str, name: str) -> None:
    """Для тестов."""
    _handlers.get(event_type, {}).pop(name, None)
