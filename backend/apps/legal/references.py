"""Реестр ссылок на Counterparty: модули регистрируют свои FK, чтобы слияние контрагентов переносило их все."""

_REFERENCES = []


def register_counterparty_reference(model, field="counterparty", visible_for=None):
    """Вызывать в `AppConfig.ready()` модуля, который хранит ссылку на Counterparty.

    `visible_for(user)` - необязательный queryset записей, видимых пользователю: слияние не переносит
    записи, которых пользователь не видит."""
    entry = (model, field, visible_for)
    if entry not in _REFERENCES:
        _REFERENCES.append(entry)


def counterparty_references():
    return tuple((model, field) for model, field, _ in _REFERENCES)


def counterparty_visibility():
    return tuple((model, field, visible_for) for model, field, visible_for in _REFERENCES if visible_for)
