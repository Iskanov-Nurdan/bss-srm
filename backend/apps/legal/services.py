"""Бизнес-логика контрагентов. Справочник единый для всей организации: область - право, не филиал."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.directory import services as directory
from apps.directory.models import Person

from .models import Counterparty, CounterpartyKind
from .references import counterparty_references

FIELDS = ("name", "legal_name", "inn", "address", "bank_details", "is_supplier", "is_customer", "is_active")


def _inn(value):
    return (value or "").strip() or None


def _inn_free(inn, exclude_pk=None):
    if not inn:
        return
    qs = Counterparty.objects.filter(inn=inn)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    other = qs.first()
    if other is not None:
        raise conflict(
            "Контрагент с таким ИНН уже есть.",
            code="inn_exists",
            details={"counterparty_id": str(other.pk)},
        )


def _person_for(actor, data):
    if data.get("person_id"):
        person = Person.objects.filter(pk=data["person_id"], merged_into__isnull=True).first()
        if person is None:
            raise validation_error({"person_id": ["Человек не найден."]})
        return person
    if not data.get("person"):
        raise validation_error({"person": ["Укажите person_id или данные человека."]})
    if not get_access_context(actor).has_perm("platform.identity.create"):
        raise permission_denied()
    return directory.create_person(actor, data["person"], force=bool(data.get("force")))


@transaction.atomic
def create_counterparty(actor, data):
    kind = data["kind"]
    inn = _inn(data.get("inn"))
    _inn_free(inn)
    person = None
    if kind == CounterpartyKind.PERSON:
        person = _person_for(actor, data)
        if Counterparty.objects.filter(person=person).exists():
            raise conflict(
                "Этот человек уже есть среди контрагентов.",
                code="counterparty_exists",
                details={"person_id": str(person.pk)},
            )
    elif data.get("person_id") or data.get("person"):
        raise validation_error({"person_id": ["Лицо указывается только для физического лица."]})
    name = (data.get("name") or "").strip() or (str(person) if person else "")
    if not name:
        raise validation_error({"name": ["Укажите название."]})
    try:
        with transaction.atomic():
            cp = Counterparty.objects.create(
                kind=kind,
                person=person,
                name=name,
                legal_name=data.get("legal_name") or "",
                inn=inn,
                address=data.get("address") or "",
                bank_details=data.get("bank_details") or {},
                is_supplier=bool(data.get("is_supplier")),
                is_customer=bool(data.get("is_customer")),
                is_active=data.get("is_active", True),
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Контрагент с таким ИНН уже есть.", code="inn_exists")
    audit.log("counterparty.created", cp, actor, {"name": cp.name, "inn": cp.inn})
    return cp


@transaction.atomic
def update_counterparty(actor, counterparty, data):
    cp = Counterparty.objects.select_for_update().get(pk=counterparty.pk)
    changes = {}
    if "inn" in data:
        data = {**data, "inn": _inn(data["inn"])}
        if data["inn"] != cp.inn:
            _inn_free(data["inn"], cp.pk)
    for f in FIELDS:
        if f not in data:
            continue
        new = data[f]
        if f == "name" and not (new or "").strip():
            raise validation_error({"name": ["Название не может быть пустым."]})
        if f in ("legal_name", "address"):
            new = new or ""
        if f == "bank_details":
            new = new or {}
        if new != getattr(cp, f):
            changes[f] = [getattr(cp, f), new]
            setattr(cp, f, new)
    if changes:
        try:
            with transaction.atomic():
                cp.save()
        except IntegrityError:
            raise conflict("Контрагент с таким ИНН уже есть.", code="inn_exists")
        audit.log("counterparty.updated", cp, actor, changes)
    return cp


def _soft_delete(cp, actor):
    cp.is_deleted, cp.deleted_at, cp.deleted_by = True, timezone.now(), actor


@transaction.atomic
def archive_counterparty(actor, counterparty):
    cp = Counterparty.objects.select_for_update().get(pk=counterparty.pk)
    for model, field in counterparty_references():
        if model.objects.filter(**{field: cp}).exists():
            raise conflict("Контрагент связан с другими записями (клиент, договор и т.п.).")
    _soft_delete(cp, actor)
    cp.inn = None  # ИНН освобождается: архивная запись не мешает завести контрагента заново
    cp.save()
    audit.log("counterparty.archived", cp, actor, {"name": cp.name})
    return cp


@transaction.atomic
def merge_counterparties(actor, source, target):
    """Переносит ссылки с `source` на `target`; `source` архивируется и помечается объединённым."""
    if source.pk == target.pk:
        raise validation_error({"target_id": ["Нельзя объединить контрагента с самим собой."]})
    pair = {
        c.pk: c for c in Counterparty.all_objects.select_for_update().filter(pk__in=[source.pk, target.pk])
    }
    source, target = pair[source.pk], pair[target.pk]
    if source.merged_into_id or target.merged_into_id or source.is_deleted or target.is_deleted:
        raise conflict("Одна из записей уже объединена или в архиве.")
    if source.kind != target.kind:
        raise conflict("Нельзя объединить организацию с физическим лицом.", code="kind_mismatch")
    moved = {}
    try:
        with transaction.atomic():
            for model, field in counterparty_references():
                n = model.all_objects.filter(**{field: source}).update(**{field: target})
                if n:
                    moved[model._meta.label] = n
            changes = {}
            for f in ("legal_name", "address", "inn"):
                if not getattr(target, f) and getattr(source, f):
                    changes[f] = getattr(source, f)
            source_inn = source.inn
            source.inn = None  # освобождаем ИНН до переноса, иначе уникальность
            _soft_delete(source, actor)
            source.merged_into = target
            source.save()
            for f, v in changes.items():
                setattr(target, f, v)
            if not target.bank_details and source.bank_details:
                target.bank_details = source.bank_details
            target.is_supplier = target.is_supplier or source.is_supplier
            target.is_customer = target.is_customer or source.is_customer
            target.save()
    except IntegrityError:
        raise conflict("Нельзя объединить: у обоих контрагентов есть запись одного типа (например, клиент).")
    audit.log(
        "counterparty.merged",
        target,
        actor,
        {"source": str(source.pk), "target": str(target.pk), "moved": moved, "source_inn": source_inn},
    )
    return target
