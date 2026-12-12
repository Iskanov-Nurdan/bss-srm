"""Описания процессов: JSON в репозитории (`specs/*.json`), загрузка идемпотентна (post_migrate)."""

import json
from pathlib import Path

from . import conditions

DEFINITIONS_DIR = Path(__file__).parent / "specs"
RULES = ("department_manager", "role", "user_field", "explicit")
MODES = ("any", "all")
OUTCOME_HANDLERS = ("on_approved", "on_rejected", "on_returned", "on_cancelled")


class DefinitionError(ValueError):
    pass


def _validate_rule(rule, where):
    if not isinstance(rule, dict) or rule.get("rule") not in RULES:
        raise DefinitionError(f"{where}: rule должен быть одним из {RULES}")
    if rule["rule"] == "role" and not rule.get("role"):
        raise DefinitionError(f"{where}: для role нужен код роли")
    if rule["rule"] == "user_field" and not rule.get("field"):
        raise DefinitionError(f"{where}: для user_field нужен field")
    if rule["rule"] == "explicit" and not isinstance(rule.get("user_ids"), list):
        raise DefinitionError(f"{where}: для explicit нужен список user_ids")


def validate_spec(spec):
    for key in ("code", "version", "object_type", "steps"):
        if key not in spec:
            raise DefinitionError(f"Нет поля {key}")
    if not isinstance(spec["version"], int) or spec["version"] < 1:
        raise DefinitionError("version: положительное целое")
    if not spec["steps"]:
        raise DefinitionError("Нужен хотя бы один шаг")
    keys = set()
    for step in spec["steps"]:
        key = step.get("key")
        if not key or key in keys:
            raise DefinitionError("У каждого шага уникальный key")
        keys.add(key)
        if step.get("mode", "any") not in MODES:
            raise DefinitionError(f"{key}: mode any|all")
        _validate_rule(step.get("approvers"), f"{key}.approvers")
        if "escalate_to" in step:
            _validate_rule(step["escalate_to"], f"{key}.escalate_to")
            if not step.get("due_hours"):
                raise DefinitionError(f"{key}: escalate_to требует due_hours")
        if "due_hours" in step and (not isinstance(step["due_hours"], int) or step["due_hours"] < 1):
            raise DefinitionError(f"{key}: due_hours - положительное целое")
        if "when" in step:
            try:
                conditions.validate(step["when"])
            except conditions.ConditionError as exc:
                raise DefinitionError(f"{key}.when: {exc}") from exc
    for name in OUTCOME_HANDLERS:
        if name in spec and not isinstance(spec[name], str):
            raise DefinitionError(f"{name}: имя обработчика")


def load_files():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DEFINITIONS_DIR.glob("*.json"))]


def sync_definitions(specs=None, model=None):
    """Создаёт отсутствующие версии. Уже опубликованную версию с другим содержимым менять нельзя."""
    if model is None:
        from .models import WorkflowDefinition as model
    created = 0
    for spec in specs if specs is not None else load_files():
        validate_spec(spec)
        obj, was_created = model.objects.get_or_create(
            code=spec["code"],
            version=spec["version"],
            defaults={
                "object_type": spec["object_type"],
                "trigger": spec.get("trigger", ""),
                "spec": spec,
            },
        )
        if was_created:
            created += 1
        elif obj.spec != spec:
            raise DefinitionError(
                f"{spec['code']} v{spec['version']} уже опубликована и отличается от файла: поднимите version"
            )
    return created
