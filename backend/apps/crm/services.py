"""Бизнес-логика продаж. Права проверяются здесь по филиалу записи; видимость - в access.py."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models.functions import Length
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, permission_denied, validation_error
from apps.directory import services as directory
from apps.directory.models import Person
from apps.directory.normalize import normalize
from apps.education import services as education
from apps.education.models import Course, Group, Student
from apps.legal import services as legal
from apps.legal.models import Counterparty
from apps.organizations.models import Branch

from . import access
from .access import require_in_branch
from .models import (
    Customer,
    CustomerContact,
    CustomerStatus,
    Deal,
    Lead,
    LeadStatus,
    Pipeline,
    PipelineKind,
    PipelineStage,
)


def _branch(branch_id, field="branch_id"):
    branch = Branch.objects.filter(pk=branch_id).first() if branch_id else None
    if branch is None or not branch.is_active:
        raise validation_error({field: ["Филиал не найден или неактивен."]})
    return branch


def _staff(user_id, field="owner_id"):
    if not user_id:
        return None
    user = User.staff.filter(pk=user_id, is_active=True).first()
    if user is None:
        raise validation_error({field: ["Сотрудник не найден."]})
    return user


def _soft_delete(obj, actor):
    obj.is_deleted, obj.deleted_at, obj.deleted_by = True, timezone.now(), actor
    obj.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])


def _person(person_id, field="person_id"):
    person = Person.objects.filter(pk=person_id, merged_into__isnull=True).first() if person_id else None
    if person is None:
        raise validation_error({field: ["Человек не найден."]})
    return person


# ================================================================== воронки
S_OPEN, S_WON, S_LOST = "open", "won", "lost"


def _normalize_stages(stages):
    """Открытые этапы в заданном порядке, затем выигрыш и проигрыш; ровно по одному финальному."""
    if not stages:
        raise validation_error({"stages": ["Нужен хотя бы один этап."]})
    won = [s for s in stages if s.get("is_won")]
    lost = [s for s in stages if s.get("is_lost")]
    if len(won) != 1 or len(lost) != 1 or any(s.get("is_won") and s.get("is_lost") for s in stages):
        raise validation_error({"stages": ["Нужен ровно один этап выигрыша и один этап проигрыша."]})
    opened = [s for s in stages if not s.get("is_won") and not s.get("is_lost")]
    if not opened:
        raise validation_error({"stages": ["Нужен хотя бы один рабочий этап."]})
    return opened + won + lost


def _stage_fields(s):
    prob = 100 if s.get("is_won") else 0 if s.get("is_lost") else s.get("probability", 0)
    return {
        "title": s["title"],
        "probability": prob,
        "is_won": bool(s.get("is_won")),
        "is_lost": bool(s.get("is_lost")),
    }


def _pipeline_branch(actor, code, data):
    branch_id = data.get("branch_id")
    branch = _branch(branch_id) if branch_id else None
    require_in_branch(actor, code, branch.pk if branch else None)
    return branch


@transaction.atomic
def create_pipeline(actor, data):
    branch = _pipeline_branch(actor, "crm.sales_pipeline.create", data)
    stages = _normalize_stages(data.get("stages"))
    pipeline = Pipeline.objects.create(
        title=data["title"].strip(),
        kind=data.get("kind") or PipelineKind.EDUCATION,
        branch=branch,
        is_active=data.get("is_active", True),
        created_by=actor,
    )
    for i, s in enumerate(stages, start=1):
        PipelineStage.objects.create(pipeline=pipeline, order=i, created_by=actor, **_stage_fields(s))
    audit.log("pipeline.created", pipeline, actor, {"title": pipeline.title, "stages": len(stages)})
    return pipeline


def _apply_stages(actor, pipeline, stages):
    current = {s.pk: s for s in pipeline.stages.select_for_update(of=("self",))}
    seen = set()
    for s in stages:
        sid = s.get("id")
        if sid:
            stage = current.get(sid)
            if stage is None:
                raise validation_error({"stages": ["Этап не принадлежит воронке."]})
            if stage.is_won != bool(s.get("is_won", stage.is_won)) or stage.is_lost != bool(
                s.get("is_lost", stage.is_lost)
            ):
                raise validation_error({"stages": ["Тип этапа менять нельзя."]})
            s["is_won"], s["is_lost"] = stage.is_won, stage.is_lost
            seen.add(sid)
    _normalize_stages(stages)
    for sid, stage in current.items():
        if sid not in seen:
            if stage.is_won or stage.is_lost:
                raise validation_error({"stages": ["Финальные этапы удалять нельзя."]})
            if stage.deals.exists():
                raise conflict(
                    f"На этапе «{stage.title}» есть сделки.",
                    code="stage_in_use",
                    details={"stage_id": str(stage.pk)},
                )
            _soft_delete(stage, actor)
            stage.order = 0  # освобождает место в уникальном (воронка, порядок)
            stage.save(update_fields=["order"])
    ordered = _normalize_stages(stages)
    for stage in current.values():
        if stage.pk in seen:
            stage.order += 10_000
            stage.save(update_fields=["order"])
    changes = []
    for i, s in enumerate(ordered, start=1):
        fields = _stage_fields(s)
        if s.get("id"):
            stage = current[s["id"]]
            for k, v in fields.items():
                setattr(stage, k, v)
            stage.order = i
            stage.save()
        else:
            PipelineStage.objects.create(pipeline=pipeline, order=i, created_by=actor, **fields)
            changes.append(fields["title"])
    return changes


@transaction.atomic
def update_pipeline(actor, pipeline, data):
    pipeline = Pipeline.objects.select_for_update(of=("self",)).get(pk=pipeline.pk)
    require_in_branch(actor, "crm.sales_pipeline.update", pipeline.branch_id)
    changes = {}
    for f in ("title", "is_active"):
        if f in data and data[f] != getattr(pipeline, f):
            changes[f] = [getattr(pipeline, f), data[f]]
            setattr(pipeline, f, data[f])
    if "stages" in data:
        _apply_stages(actor, pipeline, [dict(s) for s in data["stages"]])
        changes["stages"] = True
    if changes:
        pipeline.save()
        audit.log("pipeline.updated", pipeline, actor, changes)
    return pipeline


@transaction.atomic
def archive_pipeline(actor, pipeline):
    pipeline = Pipeline.objects.select_for_update(of=("self",)).get(pk=pipeline.pk)
    require_in_branch(actor, "crm.sales_pipeline.archive", pipeline.branch_id)
    if pipeline.deals.exists():
        raise conflict("В воронке есть сделки.", code="pipeline_in_use")
    for stage in pipeline.stages.all():
        _soft_delete(stage, actor)
    _soft_delete(pipeline, actor)
    audit.log("pipeline.archived", pipeline, actor, {"title": pipeline.title})
    return pipeline


def first_open_stage(pipeline):
    return pipeline.stages.filter(is_won=False, is_lost=False).order_by("order").first()


# ================================================================== лиды
L = LeadStatus
LEAD_TRANSITIONS = {
    L.NEW: {L.CONTACTED, L.QUALIFIED, L.DISQUALIFIED},
    L.CONTACTED: {L.QUALIFIED, L.DISQUALIFIED},
    L.QUALIFIED: {L.DISQUALIFIED},
    L.CONVERTED: set(),
    L.DISQUALIFIED: set(),
}


def lead_duplicates(user, phone, exclude_id=None):
    """Открытые лиды с тем же телефоном среди видимых пользователю и лица справочника с этим контактом."""
    norm = normalize("phone", phone)
    if not norm:
        return [], []
    leads = access.leads_for(user).filter(phone_normalized=norm).exclude(status=LeadStatus.DISQUALIFIED)
    if exclude_id:
        leads = leads.exclude(pk=exclude_id)
    persons = directory.find_duplicates(contacts=[{"kind": "phone", "value": phone}])[:5]
    return list(leads[:5]), list(persons)


def _check_lead_duplicates(actor, phone, force, exclude_id=None):
    if force or not phone:
        return
    leads, persons = lead_duplicates(actor, phone, exclude_id)
    if leads:
        raise conflict(
            "Лид с таким телефоном уже есть.",
            code="possible_duplicate",
            details={"lead_ids": [str(x.pk) for x in leads], "person_ids": [str(p.pk) for p in persons]},
        )


@transaction.atomic
def create_lead(actor, data):
    branch = _branch(data.get("branch_id"))
    require_in_branch(actor, "crm.leads.create", branch.pk)
    person = _person(data["person_id"]) if data.get("person_id") else None
    name = (data.get("raw_name") or "").strip() or (str(person) if person else "")
    phone = (data.get("raw_phone") or "").strip()
    if not (name or phone or data.get("raw_email")):
        raise validation_error({"raw_name": ["Укажите имя, телефон или email."]})
    _check_lead_duplicates(actor, phone, data.get("force"))
    owner = _staff(data.get("owner_id")) or actor
    lead = Lead.objects.create(
        person=person,
        raw_name=name,
        raw_phone=phone,
        phone_normalized=normalize("phone", phone) if phone else "",
        raw_email=(data.get("raw_email") or "").strip(),
        source=data["source"].strip(),
        interest=data.get("interest") or "",
        owner=owner,
        branch=branch,
        created_by=actor,
    )
    audit.log("lead.created", lead, actor, {"branch": str(branch.pk), "source": lead.source})
    return lead


@transaction.atomic
def update_lead(actor, lead, data):
    lead = Lead.objects.select_for_update(of=("self",)).get(pk=lead.pk)
    require_in_branch(actor, "crm.leads.update", lead.branch_id)
    if lead.status in (L.CONVERTED, L.DISQUALIFIED):
        raise conflict("Лид закрыт, изменить его нельзя.", code="lead_closed")
    changes = {}
    if "raw_phone" in data and (data["raw_phone"] or "") != lead.raw_phone:
        phone = (data["raw_phone"] or "").strip()
        _check_lead_duplicates(actor, phone, data.get("force"), exclude_id=lead.pk)
        changes["raw_phone"] = [lead.raw_phone, phone]
        lead.raw_phone, lead.phone_normalized = phone, normalize("phone", phone) if phone else ""
    for f in ("raw_name", "raw_email", "source", "interest"):
        if f in data and (data[f] or "") != getattr(lead, f):
            changes[f] = [getattr(lead, f), data[f] or ""]
            setattr(lead, f, (data[f] or "").strip())
    if "owner_id" in data and data["owner_id"] != lead.owner_id:
        owner = _staff(data["owner_id"])
        if owner is None:
            raise validation_error({"owner_id": ["Укажите ответственного."]})
        changes["owner_id"] = [str(lead.owner_id), str(owner.pk)]
        lead.owner = owner
    if "status" in data and data["status"] != lead.status:
        to = data["status"]
        if to not in LEAD_TRANSITIONS[lead.status]:
            raise conflict(
                f"Переход «{lead.status}» → «{to}» невозможен.",
                code="invalid_transition",
                details={"allowed": sorted(LEAD_TRANSITIONS[lead.status])},
            )
        if to == L.DISQUALIFIED:
            reason = (data.get("disqualify_reason") or "").strip()
            if not reason:
                raise validation_error({"disqualify_reason": ["Укажите причину отказа."]})
            lead.disqualify_reason = reason
        changes["status"] = [lead.status, to]
        lead.status = to
    if changes:
        lead.save()
        status_change = changes.pop("status", None)
        if changes:
            audit.log("lead.updated", lead, actor, changes)
        if status_change:
            audit.log("lead.status_changed", lead, actor, {"status": status_change})
    return lead


@transaction.atomic
def archive_lead(actor, lead):
    lead = Lead.objects.select_for_update(of=("self",)).get(pk=lead.pk)
    require_in_branch(actor, "crm.leads.archive", lead.branch_id)
    if lead.status == L.CONVERTED:
        raise conflict("Лид уже превращён в сделку.", code="lead_closed")
    _soft_delete(lead, actor)
    audit.log("lead.archived", lead, actor, {})
    return lead


def _split_name(raw):
    parts = (raw or "").split()
    if len(parts) < 2:
        raise validation_error({"raw_name": ["Для конверсии нужны фамилия и имя (или укажите person_id)."]})
    return {"last_name": parts[0], "first_name": parts[1], "middle_name": " ".join(parts[2:])}


def _pick_pipeline(user, branch_id, pipeline_id):
    qs = access.pipelines_for(user).filter(is_active=True)
    if pipeline_id:
        pipeline = qs.filter(pk=pipeline_id).first()
        if pipeline is None:
            raise validation_error({"pipeline_id": ["Воронка не найдена или неактивна."]})
    else:
        pipeline = (
            qs.filter(branch_id=branch_id).order_by("created_at").first()
            or qs.filter(branch__isnull=True).order_by("created_at").first()
        )
        if pipeline is None:
            raise conflict("Нет активной воронки для филиала.", code="no_pipeline")
    if pipeline.branch_id not in (None, branch_id):
        raise validation_error({"pipeline_id": ["Воронка относится к другому филиалу."]})
    if first_open_stage(pipeline) is None:
        raise conflict("В воронке нет рабочих этапов.", code="no_pipeline")
    return pipeline


@transaction.atomic
def convert_lead(actor, lead, data):
    """Person, Counterparty, Customer и Deal создаются одной транзакцией; повтор - 409 already_converted."""
    lead = Lead.objects.select_for_update(of=("self",)).get(pk=lead.pk)
    if lead.status == L.CONVERTED:
        raise conflict(
            "Лид уже конвертирован.",
            code="already_converted",
            details={"deal_id": str(lead.converted_deal_id)},
        )
    if lead.status == L.DISQUALIFIED:
        raise conflict("Отклонённый лид конвертировать нельзя.", code="lead_closed")
    for code in ("crm.leads.update", "crm.customers.create", "crm.deals.create"):
        require_in_branch(actor, code, lead.branch_id)
    # лицо
    if data.get("person_id") or lead.person_id:
        person = _person(data.get("person_id") or lead.person_id)
    else:
        if not get_access_context(actor).has_perm_anywhere("platform.identity.create"):
            raise permission_denied()
        contacts = []
        if lead.raw_phone:
            contacts.append({"kind": "phone", "value": lead.raw_phone, "is_primary": True})
        if lead.raw_email:
            contacts.append({"kind": "email", "value": lead.raw_email})
        person = directory.create_person(
            actor, {**_split_name(lead.raw_name), "contacts": contacts}, force=bool(data.get("force"))
        )
    # контрагент и клиент
    if data.get("counterparty_id"):
        counterparty = Counterparty.objects.filter(pk=data["counterparty_id"]).first()
        if counterparty is None:
            raise validation_error({"counterparty_id": ["Контрагент не найден."]})
    else:
        counterparty = legal.counterparty_for_person(person)
        if counterparty is None:
            if not get_access_context(actor).has_perm_anywhere("legal.counterparties.create"):
                raise permission_denied()
            try:
                counterparty = legal.create_counterparty(
                    actor, {"kind": "person", "person_id": str(person.pk), "is_customer": True}
                )
            except ApiError as exc:
                if exc.code != "counterparty_exists":
                    raise
                # параллельная конверсия успела создать контрагента этого человека - используем его
                counterparty = Counterparty.objects.get(person=person)
    customer = Customer.all_objects.filter(counterparty=counterparty).first()
    if customer is not None and customer.is_deleted:
        raise conflict("Клиент этого контрагента в архиве.", code="customer_archived")
    if customer is None:
        customer = create_customer(
            actor,
            {"counterparty_id": counterparty.pk, "branch_id": lead.branch_id, "owner_id": lead.owner_id},
        )
    elif customer.branch_id != lead.branch_id:
        raise conflict("Клиент относится к другому филиалу.", code="customer_other_branch")
    deal = create_deal(
        actor,
        {
            "pipeline_id": data.get("pipeline_id"),
            "customer_id": customer.pk,
            "title": data.get("title") or f"{lead.interest or 'Сделка'}: {counterparty.name}",
            "amount": data.get("amount") or 0,
            "course_id": data.get("course_id"),
            "student_person_id": person.pk,
            "owner_id": lead.owner_id,
        },
    )
    lead.person, lead.status, lead.converted_deal = person, L.CONVERTED, deal
    lead.save()
    audit.log("lead.converted", lead, actor, {"deal": str(deal.pk), "customer": str(customer.pk)})
    return lead, deal


# ================================================================== клиенты
CURRENCY = "KGS"
C = CustomerStatus
CUSTOMER_TRANSITIONS = {C.PROSPECT: {C.ACTIVE}, C.ACTIVE: {C.INACTIVE}, C.INACTIVE: {C.ACTIVE}}


@transaction.atomic
def create_customer(actor, data):
    branch = _branch(data.get("branch_id"))
    require_in_branch(actor, "crm.customers.create", branch.pk)
    counterparty = Counterparty.objects.filter(pk=data.get("counterparty_id")).first()
    if counterparty is None:
        raise validation_error({"counterparty_id": ["Контрагент не найден."]})
    existing = Customer.all_objects.filter(counterparty=counterparty).first()
    if existing is not None:
        raise conflict(
            "Этот контрагент уже заведён как клиент.",
            code="customer_exists",
            details={
                "customer_id": str(existing.pk)
                if access.customers_for(actor).filter(pk=existing.pk).exists()
                else None
            },
        )
    customer = Customer.objects.create(
        counterparty=counterparty,
        branch=branch,
        owner=_staff(data.get("owner_id")) or actor,
        segment=data.get("segment") or "",
        since=data.get("since"),
        status=data.get("status") or C.PROSPECT,
        created_by=actor,
    )
    if not counterparty.is_customer:
        counterparty.is_customer = True
        counterparty.save(update_fields=["is_customer", "updated_at"])
    audit.log("customer.created", customer, actor, {"counterparty": str(counterparty.pk)})
    return customer


@transaction.atomic
def update_customer(actor, customer, data):
    customer = Customer.objects.select_for_update(of=("self",)).get(pk=customer.pk)
    require_in_branch(actor, "crm.customers.update", customer.branch_id)
    changes = {}
    if "owner_id" in data and data["owner_id"] != customer.owner_id:
        owner = _staff(data["owner_id"])
        changes["owner_id"] = [str(customer.owner_id), str(owner.pk) if owner else None]
        customer.owner = owner
    for f in ("segment", "since"):
        if (
            f in data
            and data[f] != getattr(customer, f)
            and not (f == "segment" and not data[f] and not customer.segment)
        ):
            changes[f] = [str(getattr(customer, f) or ""), str(data[f] or "")]
            setattr(customer, f, data[f] if f == "since" else (data[f] or ""))
    status_change = None
    if "status" in data and data["status"] != customer.status:
        to = data["status"]
        if to not in CUSTOMER_TRANSITIONS[customer.status]:
            raise conflict(
                f"Переход «{customer.status}» → «{to}» невозможен.",
                code="invalid_transition",
                details={"allowed": sorted(CUSTOMER_TRANSITIONS[customer.status])},
            )
        status_change = [customer.status, to]
        customer.status = to
        if to == C.ACTIVE and not customer.since:
            customer.since = timezone.localdate()
    if changes or status_change:
        customer.save()
        if changes:
            audit.log("customer.updated", customer, actor, changes)
        if status_change:
            audit.log("customer.status_changed", customer, actor, {"status": status_change})
    return customer


@transaction.atomic
def archive_customer(actor, customer):
    customer = Customer.objects.select_for_update(of=("self",)).get(pk=customer.pk)
    require_in_branch(actor, "crm.customers.archive", customer.branch_id)
    if customer.deals.filter(stage__is_won=False, stage__is_lost=False).exists():
        raise conflict("У клиента есть открытые сделки.", code="customer_in_use")
    for c in customer.contacts.all():
        _soft_delete(c, actor)
    _soft_delete(customer, actor)
    audit.log("customer.archived", customer, actor, {})
    return customer


# ================================================================== контакты клиентов
def _clear_primary(customer, except_pk=None):
    qs = customer.contacts.filter(is_primary=True)
    if except_pk:
        qs = qs.exclude(pk=except_pk)
    qs.update(is_primary=False)


@transaction.atomic
def create_contact(actor, data):
    customer = (
        access.customers_for_contacts(actor, "crm.contacts.create")
        .select_for_update(of=("self",))
        .filter(pk=data.get("customer_id"))
        .first()
    )
    if customer is None:
        raise validation_error({"customer_id": ["Клиент не найден."]})
    require_in_branch(actor, "crm.contacts.create", customer.branch_id)
    if data.get("person_id"):
        person = _person(data["person_id"])
    else:
        person_data = data.get("person")
        if not person_data:
            raise validation_error({"person": ["Укажите person_id или данные человека."]})
        if not get_access_context(actor).has_perm_anywhere("platform.identity.create"):
            raise permission_denied()
        person = directory.create_person(actor, person_data, force=bool(data.get("force")))
    if customer.contacts.filter(person=person).exists():
        raise conflict("Этот человек уже контакт клиента.", code="contact_exists")
    if data.get("is_primary"):
        _clear_primary(customer)
    contact = CustomerContact.objects.create(
        customer=customer,
        person=person,
        role=data.get("role") or "",
        is_primary=bool(data.get("is_primary")) or not customer.contacts.exists(),
        created_by=actor,
    )
    audit.log(
        "customer_contact.created", contact, actor, {"customer": str(customer.pk), "person": str(person.pk)}
    )
    return contact


@transaction.atomic
def update_contact(actor, contact, data):
    contact = (
        CustomerContact.objects.select_for_update(of=("self",)).select_related("customer").get(pk=contact.pk)
    )
    require_in_branch(actor, "crm.contacts.update", contact.customer.branch_id)
    changes = {}
    if "role" in data and (data["role"] or "") != contact.role:
        changes["role"] = [contact.role, data["role"] or ""]
        contact.role = data["role"] or ""
    if "is_primary" in data and bool(data["is_primary"]) != contact.is_primary:
        if data["is_primary"]:
            _clear_primary(contact.customer, contact.pk)
        changes["is_primary"] = [contact.is_primary, bool(data["is_primary"])]
        contact.is_primary = bool(data["is_primary"])
    if changes:
        contact.save()
        audit.log("customer_contact.updated", contact, actor, changes)
    return contact


@transaction.atomic
def archive_contact(actor, contact):
    contact = (
        CustomerContact.objects.select_for_update(of=("self",)).select_related("customer").get(pk=contact.pk)
    )
    require_in_branch(actor, "crm.contacts.archive", contact.customer.branch_id)
    _soft_delete(contact, actor)
    audit.log("customer_contact.archived", contact, actor, {"customer": str(contact.customer_id)})
    return contact


# ================================================================== сделки
def _next_number():
    last = (
        Deal.all_objects.annotate(size=Length("number"))
        .order_by("-size", "-number")
        .values_list("number", flat=True)
        .first()
    )
    n = int(last.split("-")[1]) + 1 if last else 1
    return f"D-{n:06d}"


def _course(course_id):
    if not course_id:
        return None
    course = Course.objects.filter(pk=course_id, is_active=True).first()
    if course is None:
        raise validation_error({"course_id": ["Курс не найден или неактивен."]})
    return course


def _currency(value):
    value = (value or CURRENCY).upper()
    if value != CURRENCY:
        raise validation_error({"currency": ["Сейчас поддерживается только KGS."]})
    return value


def _amount(value):
    value = Decimal(str(value if value is not None else 0))
    if value < 0:
        raise validation_error({"amount": ["Сумма не может быть отрицательной."]})
    return value


def _version(deal, data, required=True):
    version = data.get("version")
    if version is None:
        if required:
            raise validation_error({"version": ["Укажите версию сделки."]})
        return
    if version != deal.lock_version:
        raise conflict(
            "Сделку уже изменили. Обновите данные.",
            code="version_conflict",
            details={"version": deal.lock_version},
        )


def _open_deal(deal):
    if deal.stage.is_won or deal.stage.is_lost:
        raise conflict("Сделка закрыта.", code="deal_closed")


@transaction.atomic
def create_deal(actor, data):
    customer = access.customers_for(actor).filter(pk=data.get("customer_id")).first()
    if customer is None:
        raise validation_error({"customer_id": ["Клиент не найден."]})
    branch_id = data.get("branch_id") or customer.branch_id
    if branch_id != customer.branch_id:
        raise validation_error({"branch_id": ["Филиал сделки должен совпадать с филиалом клиента."]})
    require_in_branch(actor, "crm.deals.create", branch_id)
    pipeline = _pick_pipeline(actor, branch_id, data.get("pipeline_id"))
    person = (
        _person(data["student_person_id"], "student_person_id") if data.get("student_person_id") else None
    )
    course = _course(data.get("course_id"))
    owner = _staff(data.get("owner_id")) or actor
    amount = data.get("amount")
    if amount in (None, 0, "0") and course is not None:
        amount = course.base_price
    for _ in range(5):
        try:
            with transaction.atomic():
                deal = Deal.objects.create(
                    number=_next_number(),
                    pipeline=pipeline,
                    stage=first_open_stage(pipeline),
                    customer=customer,
                    title=data["title"].strip(),
                    amount=_amount(amount),
                    currency=_currency(data.get("currency")),
                    owner=owner,
                    expected_close=data.get("expected_close"),
                    course=course,
                    student_person=person,
                    branch_id=branch_id,
                    created_by=actor,
                )
            break
        except IntegrityError:
            continue
    else:
        raise conflict("Не удалось присвоить номер сделки, повторите запрос.", code="number_conflict")
    audit.log("deal.created", deal, actor, {"customer": str(customer.pk), "pipeline": str(pipeline.pk)})
    return deal


def _lock_deal(deal):
    return Deal.objects.select_for_update(of=("self",)).select_related("stage", "pipeline").get(pk=deal.pk)


@transaction.atomic
def update_deal(actor, deal, data):
    deal = _lock_deal(deal)
    require_in_branch(actor, "crm.deals.update", deal.branch_id)
    _version(deal, data)
    _open_deal(deal)
    changes = {}
    if "owner_id" in data and data["owner_id"] != deal.owner_id:
        owner = _staff(data["owner_id"])
        if owner is None:
            raise validation_error({"owner_id": ["Укажите ответственного."]})
        changes["owner_id"] = [str(deal.owner_id), str(owner.pk)]
        deal.owner = owner
    if "course_id" in data and data["course_id"] != deal.course_id:
        course = _course(data["course_id"])
        changes["course_id"] = [str(deal.course_id or ""), str(course.pk) if course else ""]
        deal.course = course
    if "student_person_id" in data and data["student_person_id"] != deal.student_person_id:
        person = (
            _person(data["student_person_id"], "student_person_id") if data["student_person_id"] else None
        )
        changes["student_person_id"] = [str(deal.student_person_id or ""), str(person.pk) if person else ""]
        deal.student_person = person
    if "amount" in data:
        amount = _amount(data["amount"])
        if amount != deal.amount:
            changes["amount"] = [str(deal.amount), str(amount)]
            deal.amount = amount
    if "currency" in data:
        data = {**data, "currency": _currency(data["currency"])}
    for f in ("title", "currency", "expected_close"):
        if f in data and data[f] != getattr(deal, f):
            changes[f] = [str(getattr(deal, f) or ""), str(data[f] or "")]
            setattr(deal, f, data[f])
    if changes:
        deal.lock_version += 1
        deal.save()
        audit.log("deal.updated", deal, actor, changes)
    return deal


@transaction.atomic
def move_deal(actor, deal, stage_id, data):
    deal = _lock_deal(deal)
    require_in_branch(actor, "crm.deals.update", deal.branch_id)
    _version(deal, data)
    _open_deal(deal)
    stage = deal.pipeline.stages.filter(pk=stage_id).first()
    if stage is None:
        raise validation_error({"stage_id": ["Этап не принадлежит воронке сделки."]})
    if stage.is_won or stage.is_lost:
        raise conflict("Закрыть сделку можно только через win или lose.", code="final_stage")
    if stage.pk != deal.stage_id:
        old = deal.stage
        deal.stage = stage
        deal.lock_version += 1
        deal.save()
        audit.log("deal.moved", deal, actor, {"stage": [str(old.pk), str(stage.pk)]})
    return deal


def _link_student(actor, deal):
    """Студент создаётся только через education.services.create_student; повтор не плодит дублей."""
    person = deal.student_person
    existing = Student.all_objects.filter(person=person).first()
    if existing is not None:
        if existing.is_deleted:
            raise conflict(
                "Студент этого человека в архиве: восстановите его в обучении.", code="student_archived"
            )
        if existing.branch_id != deal.branch_id:
            raise conflict("Нельзя связать сделку со студентом.", code="student_unavailable")
        return existing
    try:
        with transaction.atomic():
            return education.create_student(
                actor,
                {"branch_id": deal.branch_id, "person_id": str(person.pk), "source": f"crm:{deal.number}"},
            )
    except IntegrityError:
        raise conflict("Студент этого человека уже создан параллельным запросом.", code="student_exists")


def _group_for_win(actor, deal, group_id):
    """Группу и права проверяем до любых операций: менеджер сразу получает понятный отказ."""
    if not (deal.course_id and deal.student_person_id):
        raise validation_error({"group_id": ["В сделке нужны курс и ученик."]})
    group = Group.objects.filter(pk=group_id).first()
    if group is None or group.course_id != deal.course_id:
        raise validation_error({"group_id": ["Группа не найдена или относится к другому курсу."]})
    require_in_branch(actor, "education.enrollments.manage", group.branch_id)
    return group


@transaction.atomic
def win_deal(actor, deal, data):
    deal = _lock_deal(deal)
    require_in_branch(actor, "crm.deals.update", deal.branch_id)
    if deal.stage.is_won:
        return deal  # идемпотентно: повтор ничего не создаёт
    _version(deal, data, required=False)
    _open_deal(deal)
    group = _group_for_win(actor, deal, data["group_id"]) if data.get("group_id") else None
    student = None
    if deal.course_id and deal.student_person_id:
        require_in_branch(actor, "education.students.create", deal.branch_id)
        student = _link_student(actor, deal)
        if group is not None:
            education.enroll(actor, student, group, {})  # цена - цена курса; скидки только через EDU-18
        deal.student = student
    deal.stage = deal.pipeline.stages.get(is_won=True)
    deal.closed_at = timezone.now()
    deal.lock_version += 1
    deal.save()
    customer = Customer.objects.select_for_update(of=("self",)).get(pk=deal.customer_id)
    if customer.status != C.ACTIVE:
        customer.status = C.ACTIVE
        customer.since = customer.since or timezone.localdate()
        customer.save()
    audit.log(
        "deal.won", deal, actor, {"student": str(student.pk) if student else None, "amount": str(deal.amount)}
    )
    return deal


@transaction.atomic
def lose_deal(actor, deal, data):
    deal = _lock_deal(deal)
    require_in_branch(actor, "crm.deals.update", deal.branch_id)
    if deal.stage.is_lost:
        return deal
    _version(deal, data, required=False)
    _open_deal(deal)
    reason = (data.get("reason") or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите причину проигрыша."]})
    deal.stage = deal.pipeline.stages.get(is_lost=True)
    deal.lost_reason, deal.closed_at = reason, timezone.now()
    deal.lock_version += 1
    deal.save()
    audit.log("deal.lost", deal, actor, {"reason": reason})
    return deal


@transaction.atomic
def archive_deal(actor, deal):
    deal = _lock_deal(deal)
    require_in_branch(actor, "crm.deals.archive", deal.branch_id)
    if deal.stage.is_won:
        raise conflict("Выигранную сделку архивировать нельзя.", code="deal_closed")
    _soft_delete(deal, actor)
    audit.log("deal.archived", deal, actor, {})
    return deal
