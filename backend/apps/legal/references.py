"""Реестр ссылок на Counterparty: модули регистрируют свои FK, чтобы слияние контрагентов переносило их все."""

_REFERENCES = []


def register_counterparty_reference(model, field="counterparty"):
    """Вызывать в `AppConfig.ready()` модуля, который хранит ссылку на Counterparty."""
    entry = (model, field)
    if entry not in _REFERENCES:
        _REFERENCES.append(entry)


def counterparty_references():
    return tuple(_REFERENCES)
