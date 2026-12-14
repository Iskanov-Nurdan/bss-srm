"""Обработчики итога процесса: выполняются в той же транзакции, что и последнее решение.

    workflow.register_handler("requests.approve", fn)   # fn(instance)

Для слабосвязанной реакции используйте событие outbox `workflow.instance.<status>`.
"""

_handlers = {}


def register_handler(name, fn):
    existing = _handlers.get(name)
    if existing is not None and existing is not fn:
        raise RuntimeError(f"Обработчик {name!r} уже зарегистрирован")
    _handlers[name] = fn


def unregister_handler(name):
    """Для тестов."""
    _handlers.pop(name, None)


def get_handler(name):
    return _handlers.get(name)
