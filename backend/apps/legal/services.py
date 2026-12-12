"""Бизнес-логика контрагентов. Справочник единый для всей организации: область - право, не филиал."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.directory import services as directory
from apps.directory.models import Person

from .models import Counterparty, CounterpartyKind
from .references import counterparty_references, counterparty_visibility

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


def counterparty_for_person(person):
    return Counterparty.objects.filter(person=person).first()


def _person_taken(person):
    return Counterparty.objects.filter(person=person).exists()


def _person_for(actor, data):
    if data.get("person_id"):
        person = Person.objects.filter(pk=data["person_id"], merged_into__isnull=True).first()
        if person is None:
            raise validation_error({"person_id": ["Человек не найден."]})
        return person
    if not data.get("person"):
        raise validation_error({"person": ["Укажите person_id или данные человека."]})
    if not get_access_context(actor).has_perm_anywhere("platform.identity.create"):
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
        if _person_taken(person):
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
        if person is not None and Counterparty.objects.filter(person=person).exists():
            raise conflict(
                "Этот человек уже есть среди контрагентов.",
                code="counterparty_exists",
                details={"person_id": str(person.pk)},
            )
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
        if model.all_objects.filter(**{field: cp}).exists():
            raise conflict("Контрагент связан с другими записями (клиент, договор и т.п.).")
    _soft_delete(cp, actor)
    cp.inn = None  # ИНН освобождается: архивная запись не мешает завести контрагента заново
    cp.save()
    audit.log("counterparty.archived", cp, actor, {"name": cp.name})
    return cp


def _mask(value):
    text = str(value)
    return "***" + text[-4:] if len(text) > 4 else "***"


def _lost_values(source, target):
    """Значения источника, которые не переносятся в целевую запись (банковские реквизиты - маскированно)."""
    lost = {}
    for f in ("name", "legal_name", "address", "inn"):
        a, b = getattr(source, f), getattr(target, f)
        if a and a != b:
            lost[f] = a
    if source.bank_details and source.bank_details != target.bank_details:
        lost["bank_details"] = {k: _mask(v) for k, v in source.bank_details.items()}
    return lost


def _check_persons(source, target, force=False):
    """Физлица сливаются только после слияния самих лиц: иначе связь с исходным Person потерялась бы."""
    if source.kind != CounterpartyKind.PERSON:
        return
    sp, tp = source.person, target.person
    linked = sp.pk == tp.pk or sp.merged_into_id == tp.pk or tp.merged_into_id == sp.pk
    if not linked and not force:
        raise conflict(
            "У контрагентов разные физические лица: сначала объедините лица в справочнике.",
            code="persons_differ",
        )


def _check_visible(actor, source):
    """Слияние не переносит записи, которых пользователь не видит (без перечисления)."""
    for model, field, visible_for in counterparty_visibility():
        total = model.all_objects.filter(**{field: source}).count()
        if total and visible_for(actor).filter(**{field: source}).count() != total:
            raise permission_denied()


@transaction.atomic
def merge_counterparties(actor, source, target, force=False):
    """Переносит ссылки с `source` на `target`; `source` архивируется и помечается объединённым."""
    if source.pk == target.pk:
        raise validation_error({"target_id": ["Нельзя объединить контрагента с самим собой."]})
    pair = {
        c.pk: c
        for c in Counterparty.all_objects.select_for_update(of=("self",))
        .select_related("person")
        .filter(pk__in=[source.pk, target.pk])
    }
    source, target = pair[source.pk], pair[target.pk]
    if source.merged_into_id or target.merged_into_id or source.is_deleted or target.is_deleted:
        raise conflict("Одна из записей уже объединена или в архиве.")
    if source.kind != target.kind:
        raise conflict("Нельзя объединить организацию с физическим лицом.", code="kind_mismatch")
    _check_persons(source, target, force)
    _check_visible(actor, source)
    lost = _lost_values(source, target)
    moved = {}
    try:
        with transaction.atomic():
            for model, field in counterparty_references():
                n = model.all_objects.filter(**{field: source}).update(**{field: target})
                if n:
                    moved[model._meta.label] = n
            source_inn = source.inn
            source.inn = None  # освобождаем ИНН до переноса, иначе уникальность
            _soft_delete(source, actor)
            source.merged_into = target
            source.save()
            for f in ("legal_name", "address", "inn"):
                value = source_inn if f == "inn" else getattr(source, f)
                if value and not getattr(target, f):
                    setattr(target, f, value)
                    lost.pop(f, None)
            if not target.bank_details and source.bank_details:
                target.bank_details = source.bank_details
                lost.pop("bank_details", None)
            target.is_supplier = target.is_supplier or source.is_supplier
            target.is_customer = target.is_customer or source.is_customer
            target.save()
    except IntegrityError:
        raise conflict("Нельзя объединить: у обоих контрагентов есть запись одного типа (например, клиент).")
    audit.log(
        "counterparty.merged",
        target,
        actor,
        {
            "source": str(source.pk),
            "target": str(target.pk),
            "moved": moved,
            "lost": lost,
            "source_person_id": str(source.person_id) if source.person_id else None,
            "target_person_id": str(target.person_id) if target.person_id else None,
        },
    )
    return target
