"""Реестр ссылок на Person: модули регистрируют свои FK, чтобы слияние дублей переносило их все."""

_REFERENCES = []


def register_person_reference(model, field="person"):
    """Вызывать в `AppConfig.ready()` модуля, который хранит ссылку на Person."""
    entry = (model, field)
    if entry not in _REFERENCES:
        _REFERENCES.append(entry)


def person_references():
    return tuple(_REFERENCES)
