"""Вспомогательные функции фильтров/сортировки."""

import datetime as dt

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from .exceptions import ApiError, validation_error


def parse_bool(value):
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in ("true", "1"):
        return True
    if v in ("false", "0"):
        return False
    raise validation_error({"detail": ["Ожидалось true или false."]})


def parse_dt_param(value, name, end=False):
    """Принимает дату или datetime; дата трактуется в UTC (для end - конец дня)."""
    if value in (None, ""):
        return None
    d = parse_datetime(value)
    if d is None:
        day = parse_date(value)
        if day is None:
            raise ApiError(
                400, "validation_error", "Проверьте введённые данные", {name: ["Некорректная дата."]}
            )
        d = dt.datetime.combine(day, dt.time.max if end else dt.time.min)
    if timezone.is_naive(d):
        d = timezone.make_aware(d, dt.UTC)
    return d


def apply_ordering(qs, param, mapping, default):
    """mapping: имя -> (выражения для asc, выражения для desc). Неизвестные поля игнорируются."""
    order = []
    for raw in (param or default).split(","):
        raw = raw.strip()
        if not raw:
            continue
        desc = raw.startswith("-")
        name = raw.lstrip("-")
        if name not in mapping:
            continue
        asc_exprs, desc_exprs = mapping[name]
        order.extend(desc_exprs if desc else asc_exprs)
    if not order:
        asc_exprs, desc_exprs = mapping[default.lstrip("-")]
        order = desc_exprs if default.startswith("-") else asc_exprs
    return qs.order_by(*order)


def simple_ordering(field):
    return ([field], [f"-{field}"])
