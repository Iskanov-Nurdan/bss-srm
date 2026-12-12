from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from apps.common.exceptions import validation_error

CENT = Decimal("0.01")
MAX = Decimal("999999999999.99")


def money(value, field="amount", *, allow_zero=False):
    """Строка/число -> Decimal с двумя знаками. Лишние знаки не округляются молча, а отклоняются."""
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise validation_error({field: ["Некорректная сумма."]})
    if not d.is_finite():
        raise validation_error({field: ["Некорректная сумма."]})
    if d.adjusted() > 12:
        raise validation_error({field: ["Слишком большая сумма."]})
    if d != d.quantize(CENT):
        raise validation_error({field: ["Не более двух знаков после запятой."]})
    if d < 0 or (d == 0 and not allow_zero) or d > MAX:
        raise validation_error({field: ["Сумма должна быть больше нуля."]})
    return d.quantize(CENT)


def q2(d):
    return Decimal(d).quantize(CENT, rounding=ROUND_HALF_UP)


def s(d):
    return f"{Decimal(d):.2f}"
