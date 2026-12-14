"""Декларативные условия шагов. Исполняемых выражений нет: только сравнения полей контекста.

{"field": "amount", "gte": 1000}
{"field": "kind", "in": ["a", "b"]}
{"field": "amount", "gte": "LIMIT_DIRECTOR"}   # порог из settings.WORKFLOW_LIMITS
{"all": [..]} / {"any": [..]} / {"not": {..}}
"""

from decimal import Decimal, InvalidOperation

from django.conf import settings

OPS = ("eq", "ne", "gt", "gte", "lt", "lte", "in")
_NUMERIC = ("gt", "gte", "lt", "lte")


class ConditionError(ValueError):
    pass


def _limit(value):
    if isinstance(value, str) and value.startswith("LIMIT_"):
        limits = getattr(settings, "WORKFLOW_LIMITS", {})
        if value not in limits:
            raise ConditionError(f"Порог {value} не задан")
        return limits[value]
    return value


def _num(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ConditionError("Ожидалось число") from exc


def validate(cond):
    if not isinstance(cond, dict) or not cond:
        raise ConditionError("Условие должно быть непустым объектом")
    for key in ("all", "any"):
        if key in cond:
            if set(cond) != {key} or not isinstance(cond[key], list) or not cond[key]:
                raise ConditionError(f"{key}: ожидается непустой список")
            for c in cond[key]:
                validate(c)
            return
    if "not" in cond:
        if set(cond) != {"not"}:
            raise ConditionError("not: других ключей быть не должно")
        validate(cond["not"])
        return
    ops = [k for k in cond if k in OPS]
    if "field" not in cond or len(ops) != 1 or set(cond) - {"field", ops[0]}:
        raise ConditionError("Нужны ровно «field» и одна операция из " + ", ".join(OPS))
    if ops[0] == "in" and not isinstance(cond["in"], list):
        raise ConditionError("in: ожидается список")


def evaluate(cond, context):
    if "all" in cond:
        return all(evaluate(c, context) for c in cond["all"])
    if "any" in cond:
        return any(evaluate(c, context) for c in cond["any"])
    if "not" in cond:
        return not evaluate(cond["not"], context)
    op = next(k for k in cond if k in OPS)
    field = cond["field"]
    if field not in context or context[field] is None:
        return False  # неизвестное значение условие не выполняет
    actual, expected = context[field], _limit(cond[op])
    if op == "in":
        return actual in expected
    if op in _NUMERIC:
        a, e = _num(actual), _num(expected)
        return {"gt": a > e, "gte": a >= e, "lt": a < e, "lte": a <= e}[op]
    if op == "eq":
        return actual == expected
    return actual != expected
