"""Приведение контактов к виду для сравнения. Телефоны - в формате Кыргызстана (+996)."""

import re

from .models import ContactKind

COUNTRY = "996"


def normalize(kind, value):
    value = (value or "").strip()
    if kind in (ContactKind.PHONE, ContactKind.WHATSAPP):
        digits = re.sub(r"\D", "", value)
        if len(digits) == 9:
            digits = COUNTRY + digits
        elif len(digits) == 10 and digits.startswith("0"):
            digits = COUNTRY + digits[1:]
        return digits
    if kind == ContactKind.EMAIL:
        return value.lower()
    if kind == ContactKind.TELEGRAM:
        return value.lstrip("@").lower()
    return " ".join(value.casefold().split())
