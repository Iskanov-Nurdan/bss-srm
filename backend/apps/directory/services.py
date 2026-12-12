"""Бизнес-логика справочника лиц. Видимость и права проверяют views; здесь - инварианты."""

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, validation_error

from .models import ContactPoint, Person
from .normalize import normalize
from .references import person_references


def _all(model):
    """Все записи модели, включая архивные: ссылка на лицо сохраняется и у них."""
    return getattr(model, "all_objects", model.objects)


def _clean_contacts(contacts):
    seen, out = set(), []
    for i, c in enumerate(contacts or []):
        norm = normalize(c["kind"], c["value"])
        if not norm:
            raise validation_error({f"contacts.{i}.value": ["Значение не может быть пустым."]})
        key = (c["kind"], norm)
        if key in seen:
            raise validation_error({f"contacts.{i}.value": ["Контакт повторяется."]})
        seen.add(key)
        out.append({**c, "norm": norm})
    primaries = {}
    for i, c in enumerate(out):
        if c.get("is_primary"):
            if c["kind"] in primaries:
                raise validation_error(
                    {f"contacts.{i}.is_primary": ["Основной контакт этого вида уже указан."]}
                )
            primaries[c["kind"]] = i
    return out


def find_duplicates(*, last_name="", first_name="", birth_date=None, contacts=(), exclude_id=None):
    """Возможные дубли: совпал контакт (телефон, email и т.д.) либо ФИО вместе с датой рождения."""
    q = Q()
    for c in contacts:
        norm = c.get("norm") or normalize(c["kind"], c["value"])
        if norm:
            q |= Q(contacts__kind=c["kind"], contacts__value_normalized=norm, contacts__is_deleted=False)
    if last_name and first_name and birth_date:
        q |= Q(
            last_name__iexact=last_name.strip(),
            first_name__iexact=first_name.strip(),
            birth_date=birth_date,
        )
    if not q:
        return Person.objects.none()
    qs = Person.objects.filter(q, merged_into__isnull=True)
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    return qs.distinct().prefetch_related("contacts")


def _add_contacts(person, contacts):
    for c in contacts:
        ContactPoint.objects.create(
            person=person,
            kind=c["kind"],
            value=c["value"].strip(),
            value_normalized=c["norm"],
            is_primary=bool(c.get("is_primary")),
        )


def create_person(actor, data, *, force=False):
    contacts = _clean_contacts(data.get("contacts"))
    if not force:
        duplicates = find_duplicates(
            last_name=data["last_name"],
            first_name=data["first_name"],
            birth_date=data.get("birth_date"),
            contacts=contacts,
        )[:5]
        if duplicates:
            raise conflict(
                "Возможно, такой человек уже есть в справочнике.",
                code="possible_duplicate",
                details={"person_ids": [str(p.pk) for p in duplicates]},
            )
    with transaction.atomic():
        person = Person.objects.create(
            last_name=data["last_name"].strip(),
            first_name=data["first_name"].strip(),
            middle_name=(data.get("middle_name") or "").strip(),
            birth_date=data.get("birth_date"),
        )
        _add_contacts(person, contacts)
        audit.log("person.created", person, actor, {"name": str(person)}, object_type="person")
    return person


def update_person(actor, person, data):
    with transaction.atomic():
        person = Person.all_objects.select_for_update().get(pk=person.pk)
        changes = {}
        for f in ("last_name", "first_name", "middle_name", "birth_date"):
            if f in data:
                new = data[f] if f == "birth_date" else (data[f] or "").strip()
                if new != getattr(person, f):
                    changes[f] = [str(getattr(person, f) or ""), str(new or "")]
                    setattr(person, f, new)
        if "contacts" in data:
            contacts = _clean_contacts(data["contacts"])
            current = {(c.kind, c.value_normalized): c for c in person.contacts.all()}
            wanted = {(c["kind"], c["norm"]): c for c in contacts}
            for key, contact in current.items():
                if key not in wanted:
                    contact.is_deleted, contact.deleted_at = True, timezone.now()
                    contact.save(update_fields=["is_deleted", "deleted_at", "updated_at"])
                    changes.setdefault("contacts_removed", []).append(f"{key[0]}:{contact.value}")
            for key, c in wanted.items():
                if key in current:
                    row = current[key]
                    if row.is_primary != bool(c.get("is_primary")) or row.value != c["value"].strip():
                        row.is_primary, row.value = bool(c.get("is_primary")), c["value"].strip()
                        row.save(update_fields=["is_primary", "value", "updated_at"])
                else:
                    _add_contacts(person, [c])
                    changes.setdefault("contacts_added", []).append(f"{key[0]}:{c['value'].strip()}")
        if changes:
            person.save()
            audit.log("person.updated", person, actor, changes, object_type="person")
    return person


def archive_person(actor, person):
    with transaction.atomic():
        person = Person.all_objects.select_for_update().get(pk=person.pk)
        if person.accounts.exists():
            raise conflict("У человека есть учётная запись: сначала её нужно деактивировать и отвязать.")
        for model, field in person_references():
            if _all(model).filter(**{field: person}).exists():
                raise conflict("Человек связан с другими записями (студент, сотрудник и т.п.).")
        person.is_deleted, person.deleted_at, person.deleted_by = True, timezone.now(), actor
        person.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        audit.log("person.archived", person, actor, {"name": str(person)}, object_type="person")
    return person


def merge_persons(actor, source, target):
    """Переносит все ссылки с `source` на `target`; `source` помечается объединённым и архивируется."""
    if source.pk == target.pk:
        raise validation_error({"target_id": ["Нельзя объединить человека с самим собой."]})
    with transaction.atomic():
        pair = {p.pk: p for p in Person.all_objects.select_for_update().filter(pk__in=[source.pk, target.pk])}
        source, target = pair[source.pk], pair[target.pk]
        if source.merged_into_id or target.merged_into_id or source.is_deleted or target.is_deleted:
            raise conflict("Одна из записей уже объединена или в архиве.")
        moved = {}
        try:
            with transaction.atomic():
                for model, field in person_references():
                    n = _all(model).filter(**{field: source}).update(**{field: target})
                    if n:
                        moved[model._meta.label] = n
                known = {(c.kind, c.value_normalized) for c in target.contacts.all()}
                for contact in source.contacts.all():
                    if (contact.kind, contact.value_normalized) in known:
                        contact.is_deleted, contact.deleted_at = True, timezone.now()
                        contact.is_primary = False
                        contact.save(update_fields=["is_deleted", "deleted_at", "is_primary", "updated_at"])
                    else:
                        contact.person, contact.is_primary = target, False
                        contact.save(update_fields=["person", "is_primary", "updated_at"])
        except IntegrityError:
            raise conflict(
                "Нельзя объединить: у обоих лиц есть запись одного типа (учётная запись, студент)."
            )
        source.merged_into = target
        source.is_deleted, source.deleted_at, source.deleted_by = True, timezone.now(), actor
        source.save(update_fields=["merged_into", "is_deleted", "deleted_at", "deleted_by", "updated_at"])
        audit.log(
            "person.merged",
            target,
            actor,
            {"source": str(source.pk), "target": str(target.pk), "moved": moved},
            object_type="person",
        )
    return target
