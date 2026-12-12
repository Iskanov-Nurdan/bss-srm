"""Кадры: штатное расписание, приём и увольнение. Деактивация - только `accounts.services.set_active`;
выплаты и расчёт при увольнении не автоматизированы (пункт остаётся ручным)."""

import datetime as dt
import logging

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts import services as accounts
from apps.accounts.catalog import DIRECTOR, ROLE_RANK
from apps.accounts.models import User
from apps.accounts.scopes import can_act_on_user
from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, permission_denied, validation_error
from apps.organizations.models import Company, Department, Organization
from apps.workflow import services as workflow
from apps.workflow.models import InstanceStatus, WorkflowAssignee

from . import access
from .access import require_org, require_run
from .models import (
    ApprovalStatus,
    AssigneeKind,
    ChecklistKind,
    ChecklistRun,
    ChecklistRunItem,
    ChecklistTemplate,
    ChecklistTemplateItem,
    EmployeeProfile,
    ItemAction,
    Position,
    RunStatus,
)

logger = logging.getLogger(__name__)


def _soft_delete(obj, actor):
    obj.is_deleted, obj.deleted_at, obj.deleted_by = True, timezone.now(), actor
    obj.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])


def _today():
    """Дата в поясе организации: TIME_ZONE проекта - UTC."""
    return timezone.localdate(timezone=Organization.objects.get_solo().tz)


# ================================================================== должности
def filled(position):
    return position.profiles.filter(user__is_active=True).count()


def _scope_refs(data):
    company = department = None
    if data.get("company_id"):
        company = Company.objects.filter(pk=data["company_id"], is_active=True).first()
        if company is None:
            raise validation_error({"company_id": ["Компания не найдена."]})
    if data.get("department_id"):
        department = Department.objects.filter(pk=data["department_id"], is_active=True).first()
        if department is None:
            raise validation_error({"department_id": ["Отдел не найден."]})
    return company, department


def _title(value):
    title = (value or "").strip()
    if not title:
        raise validation_error({"title": ["Укажите название должности."]})
    return title


def _taken(company, department, title, exclude=None):
    qs = Position.objects.filter(company=company, department=department, title__iexact=title)
    if exclude:
        qs = qs.exclude(pk=exclude)
    return qs.exists()


@transaction.atomic
def create_position(actor, data):
    require_org(actor, "hr.positions.create")
    company, department = _scope_refs(data)
    title = _title(data.get("title"))
    if _taken(company, department, title):
        raise conflict("Такая должность уже есть.", code="position_exists")
    try:
        with transaction.atomic():
            position = Position.objects.create(
                company=company,
                department=department,
                title=title,
                headcount=data.get("headcount", 1),
                note=data.get("note") or "",
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Такая должность уже есть.", code="position_exists")
    audit.log("position.created", position, actor, {"title": title, "headcount": position.headcount})
    return position


@transaction.atomic
def update_position(actor, position, data):
    require_org(actor, "hr.positions.update")
    position = Position.objects.select_for_update(of=("self",)).get(pk=position.pk)
    changes = {}
    if "title" in data:
        title = _title(data["title"])
        if title != position.title:
            if _taken(position.company, position.department, title, position.pk):
                raise conflict("Такая должность уже есть.", code="position_exists")
            changes["title"] = [position.title, title]
            position.title = title
    for f in ("headcount", "note"):
        if f in data and data[f] != getattr(position, f):
            changes[f] = [getattr(position, f), data[f]]
            setattr(position, f, data[f])
    if "is_active" in data and data["is_active"] != position.is_active:
        if not data["is_active"] and filled(position):
            raise conflict("На должности есть сотрудники.", code="position_in_use")
        changes["is_active"] = [position.is_active, data["is_active"]]
        position.is_active = data["is_active"]
    if changes:
        try:
            with transaction.atomic():
                position.save()
        except IntegrityError:
            raise conflict("Такая должность уже есть.", code="position_exists")
        if "title" in changes:  # строка в профиле остаётся согласованной с названием должности
            position.profiles.update(position=position.title)
        audit.log("position.updated", position, actor, changes)
    return position


@transaction.atomic
def archive_position(actor, position):
    require_org(actor, "hr.positions.archive")
    position = Position.objects.select_for_update(of=("self",)).get(pk=position.pk)
    if position.profiles.exists():
        raise conflict("На должности есть сотрудники.", code="position_in_use")
    _soft_delete(position, actor)
    audit.log("position.archived", position, actor, {"title": position.title})
    return position


def _staff(user_id, field="user_id"):
    user = (
        User.staff.filter(pk=user_id, is_active=True).select_related("profile").first() if user_id else None
    )
    if user is None:
        raise validation_error({field: ["Сотрудник не найден."]})
    return user


@transaction.atomic
def assign_position(actor, position, user_id):
    """Назначает сотрудника на должность. Превышение штатных единиц - предупреждение, не запрет."""
    require_org(actor, "hr.positions.update")
    position = Position.objects.select_for_update(of=("self",)).get(pk=position.pk)
    if not position.is_active:
        raise conflict("Должность неактивна.", code="position_inactive")
    user = _staff(user_id)
    profile = EmployeeProfile.objects.select_for_update(of=("self",)).get(pk=user.pk)
    if position.department_id and profile.department_id != position.department_id:
        raise validation_error({"user_id": ["Сотрудник состоит в другом отделе."]})
    if profile.position_ref_id != position.pk:
        profile.position_ref, profile.position = position, position.title
        profile.save(update_fields=["position_ref", "position"])
        audit.log("position.assigned", position, actor, {"user": str(user.pk)})
    warnings = ["over_headcount"] if filled(position) > position.headcount else []
    return position, warnings


@transaction.atomic
def unassign_position(actor, position, user_id):
    require_org(actor, "hr.positions.update")
    position = Position.objects.select_for_update(of=("self",)).get(pk=position.pk)
    profile = EmployeeProfile.objects.select_for_update(of=("self",)).filter(pk=user_id).first()
    if profile is None or profile.position_ref_id != position.pk:
        raise validation_error({"user_id": ["Сотрудник не занимает эту должность."]})
    profile.position_ref = None
    profile.save(update_fields=["position_ref"])
    audit.log("position.unassigned", position, actor, {"user": str(user_id)})
    return position


def position_queryset_with_counts(qs):
    return (
        qs.select_related("company", "department")
        .annotate(filled_count=Count("profiles", filter=Q(profiles__user__is_active=True)))
        .order_by("title", "id")
    )  # GROUP BY сбрасывает сортировку модели


# ============================================================ шаблоны чек-листов
DEFAULT_ITEMS = {
    ChecklistKind.ONBOARDING: [
        ("Создать учётную запись и доступы", AssigneeKind.IT, True, "", 0),
        ("Выдать технику и рабочее место", AssigneeKind.IT, False, "", 0),
        ("Ознакомить с документами и регламентами", AssigneeKind.HR, True, "", 3),
        ("Представить команде и назначить наставника", AssigneeKind.MANAGER, False, "", 3),
        ("Пройти вводное обучение", AssigneeKind.EMPLOYEE, False, "", 14),
    ],
    ChecklistKind.OFFBOARDING: [
        ("Вернуть имущество и оборудование", AssigneeKind.HR, True, ItemAction.ASSETS, 0),
        ("Передать открытые задачи", AssigneeKind.MANAGER, False, ItemAction.HANDOVER_TASKS, 0),
        ("Отозвать доступы (отключить учётную запись)", AssigneeKind.IT, False, ItemAction.REVOKE_ACCESS, 0),
        ("Расчёт с сотрудником (вне системы, не автоматизирован)", AssigneeKind.HR, False, "", 0),
    ],
}


def _template_items(raw):
    items = []
    for i, it in enumerate(raw or [], start=1):
        title = (it.get("title") or "").strip()
        if not title:
            raise validation_error({f"items.{i - 1}.title": ["Укажите название пункта."]})
        items.append(
            {
                "order": i,
                "title": title[:255],
                "assignee_kind": it.get("assignee_kind") or AssigneeKind.HR,
                "is_blocking": bool(it.get("is_blocking")),
                "action": it.get("action") or "",
                "due_offset_days": it.get("due_offset_days") or 0,
            }
        )
    if not items:
        raise validation_error({"items": ["Нужен хотя бы один пункт."]})
    return items


def _check_template_actions(kind, items):
    for i, it in enumerate(items):
        if it["action"] in (ItemAction.REVOKE_ACCESS, ItemAction.HANDOVER_TASKS, ItemAction.ASSETS) and (
            kind != ChecklistKind.OFFBOARDING
        ):
            raise validation_error({f"items.{i}.action": ["Действие доступно только для увольнения."]})


@transaction.atomic
def create_template(actor, data):
    kind = data["kind"]
    require_org(actor, f"hr.{kind}.create")
    _, department = _scope_refs(data)
    items = _template_items(data.get("items"))
    _check_template_actions(kind, items)
    template = ChecklistTemplate.objects.create(
        kind=kind, title=data["title"].strip(), department=department, created_by=actor
    )
    ChecklistTemplateItem.objects.bulk_create(ChecklistTemplateItem(template=template, **it) for it in items)
    audit.log("checklist_template.created", template, actor, {"kind": kind, "items": len(items)})
    return template


@transaction.atomic
def update_template(actor, template, data):
    template = ChecklistTemplate.objects.select_for_update(of=("self",)).get(pk=template.pk)
    require_org(actor, f"hr.{template.kind}.update")
    changes = {}
    if "title" in data and data["title"].strip() != template.title:
        changes["title"] = [template.title, data["title"].strip()]
        template.title = data["title"].strip()
    if "is_active" in data and data["is_active"] != template.is_active:
        changes["is_active"] = [template.is_active, data["is_active"]]
        template.is_active = data["is_active"]
    if "department_id" in data:
        _, department = _scope_refs(data)
        if department != template.department:
            changes["department_id"] = [str(template.department_id or ""), str(data["department_id"] or "")]
            template.department = department
    if "items" in data:
        items = _template_items(data["items"])
        _check_template_actions(template.kind, items)
        template.items.all().delete()  # запущенные чек-листы хранят копию пунктов
        ChecklistTemplateItem.objects.bulk_create(
            ChecklistTemplateItem(template=template, **it) for it in items
        )
        changes["items"] = len(items)
    if changes:
        template.save()
        audit.log("checklist_template.updated", template, actor, changes)
    return template


@transaction.atomic
def archive_template(actor, template):
    template = ChecklistTemplate.objects.select_for_update(of=("self",)).get(pk=template.pk)
    require_org(
        actor, f"hr.{template.kind}.archive" if template.kind == "onboarding" else "hr.offboarding.approve"
    )
    _soft_delete(template, actor)
    audit.log("checklist_template.archived", template, actor, {"title": template.title})
    return template


# ============================================================ чек-листы (запуски)
def _pick_template(kind, template_id, department_id):
    if template_id:
        t = ChecklistTemplate.objects.filter(pk=template_id, kind=kind, is_active=True).first()
        if t is None:
            raise validation_error({"template_id": ["Шаблон не найден или неактивен."]})
        return t
    base = ChecklistTemplate.objects.filter(kind=kind, is_active=True).order_by("created_at")
    return (department_id and base.filter(department_id=department_id).first()) or base.filter(
        department__isnull=True
    ).first()


def _resolve_assignee(kind, user, starter):
    if kind == AssigneeKind.EMPLOYEE:
        return user
    if kind == AssigneeKind.MANAGER:
        profile = getattr(user, "profile", None)
        return getattr(profile, "manager", None) or (
            profile.department.head if profile and profile.department_id else None
        )
    if kind == AssigneeKind.HR:
        return starter
    return None  # IT: роли it_admin в системе нет, исполнитель назначается вручную


@transaction.atomic
def start_run(actor, data):
    """Запускает чек-лист приёма или увольнения. Повторный запуск при активном чек-листе - 409 `checklist_exists`."""
    kind = data["kind"]
    require_org(actor, f"hr.{kind}.create")
    user = (
        User.staff.filter(pk=data.get("user_id"), is_active=True)
        .select_related("role", "profile__department")
        .first()
    )
    if user is None:
        raise validation_error({"user_id": ["Сотрудник не найден."]})
    starts_on = data.get("starts_on") or _today()
    ends_on, handover = data.get("ends_on"), None
    if kind == ChecklistKind.OFFBOARDING:
        if user.pk == actor.pk:
            raise conflict("Нельзя запустить увольнение самого себя.", code="self_offboarding")
        # HR не действует над учётками сам (ранги): увольнение согласует директор, поэтому цель - ниже директора
        if not can_act_on_user(actor, user) and user.role.rank >= ROLE_RANK[DIRECTOR]:
            raise permission_denied()
        if ends_on is None:
            raise validation_error({"ends_on": ["Укажите последний рабочий день."]})
        if ends_on < _today():
            raise validation_error({"ends_on": ["Дата не может быть в прошлом."]})
        if ends_on < starts_on:
            raise validation_error({"ends_on": ["Дата ухода раньше начала процедуры."]})
        handover = _handover_target(user, data.get("handover_to_id"))
    elif data.get("ends_on") or data.get("handover_to_id"):
        raise validation_error({"ends_on": ["Дата ухода и передача задач относятся к увольнению."]})
    existing = ChecklistRun.objects.filter(user=user, kind=kind, status=RunStatus.ACTIVE).first()
    if existing is not None:
        raise conflict("Чек-лист уже запущен.", code="checklist_exists", details={"run_id": str(existing.pk)})
    department_id = getattr(getattr(user, "profile", None), "department_id", None)
    template = _pick_template(kind, data.get("template_id"), department_id)
    items = (
        [(i.title, i.assignee_kind, i.is_blocking, i.action, i.due_offset_days) for i in template.items.all()]
        if template
        else DEFAULT_ITEMS[kind]
    )
    try:
        with transaction.atomic():
            run = ChecklistRun.objects.create(
                template=template,
                kind=kind,
                user=user,
                starts_on=starts_on,
                ends_on=ends_on,
                handover_to=handover,
                note=(data.get("note") or "")[:500],
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Чек-лист уже запущен.", code="checklist_exists")
    ChecklistRunItem.objects.bulk_create(
        ChecklistRunItem(
            run=run,
            order=n,
            title=title,
            assignee_kind=who,
            assignee=_resolve_assignee(who, user, actor),
            is_blocking=bool(blocking),
            action=action or "",
            due_on=starts_on + dt.timedelta(days=offset or 0),
        )
        for n, (title, who, blocking, action, offset) in enumerate(items, start=1)
    )
    audit.log("checklist_run.started", run, actor, {"kind": kind, "user": str(user.pk)})
    if kind == ChecklistKind.OFFBOARDING:
        _request_approval(actor, run)
    return run


# ------------------------------------------------------------ согласование увольнения
def _request_approval(actor, run):
    """Кто сам вправе действовать над сотрудником, согласует запуском; иначе решает директор."""
    if can_act_on_user(actor, run.user):
        run.approval_status, run.approved_by = ApprovalStatus.APPROVED, actor
    else:
        instance = workflow.start(
            "offboarding_approval",
            object_type="checklist_run",
            object_id=run.pk,
            initiator=actor,
            title=f"Увольнение: {run.user.full_name}",
            context={"user_id": run.user_id, "ends_on": str(run.ends_on)},
        )
        if instance.status == InstanceStatus.FAILED:
            raise conflict("Не найдены согласующие для увольнения.", code="no_approvers")
        run.approval_status, run.workflow_instance_id = ApprovalStatus.PENDING, instance.pk
    run.save(update_fields=["approval_status", "approved_by", "workflow_instance_id", "updated_at"])


def _run_of(instance):
    return (
        ChecklistRun.all_objects.select_for_update(of=("self",))
        .select_related("user__role", "user__profile")
        .get(pk=instance.object_id)
    )


def on_offboarding_approved(instance):
    run = _run_of(instance)
    decision = (
        WorkflowAssignee.objects.filter(step__instance=instance, decision="approved")
        .select_related("user")
        .order_by("-decided_at")
        .first()
    )
    if run.user_id == decision.user_id or not can_act_on_user(decision.user, run.user):
        raise permission_denied()
    run.approval_status, run.approved_by = ApprovalStatus.APPROVED, decision.user
    run.save(update_fields=["approval_status", "approved_by", "updated_at"])
    audit.log("checklist_run.updated", run, decision.user, {"approval_status": ["pending", "approved"]})


def on_offboarding_declined(instance):
    """Отклонено, возвращено или отозвано: чек-лист отменяется, увольнение запускают заново."""
    run = _run_of(instance)
    if run.status != RunStatus.ACTIVE:
        return
    run.status = RunStatus.CANCELLED
    run.save(update_fields=["status", "updated_at"])
    audit.log("checklist_run.cancelled", run, None, {"kind": run.kind, "approval": instance.status})


def register_handlers():
    from apps.workflow.handlers import register_handler

    register_handler("employees.offboarding.approved", on_offboarding_approved)
    register_handler("employees.offboarding.declined", on_offboarding_declined)


def _handover_target(user, handover_id):
    if not handover_id:
        return None
    target = User.staff.filter(pk=handover_id, is_active=True).first()
    if target is None or target.pk == user.pk:
        raise validation_error({"handover_to_id": ["Выберите другого активного сотрудника."]})
    return target


def _locked_run(run):
    return access.get_or_404(
        ChecklistRun.objects.select_for_update(of=("self",)).select_related("user__profile", "approved_by"),
        run.pk,
    )


def _active(run):
    if run.status != RunStatus.ACTIVE:
        raise conflict("Чек-лист уже закрыт.", code="run_closed")


@transaction.atomic
def update_run(actor, run, data):
    run = _locked_run(run)
    require_run(actor, "update", run)
    _active(run)
    changes = {}
    if run.kind == ChecklistKind.OFFBOARDING:
        if "ends_on" in data and data["ends_on"] != run.ends_on:
            if run.access_revoked_at is not None:
                raise conflict("Доступ уже отозван: дату ухода менять нельзя.", code="run_locked")
            if data["ends_on"] is None or data["ends_on"] < _today():
                raise validation_error({"ends_on": ["Дата не может быть пустой или в прошлом."]})
            changes["ends_on"] = [str(run.ends_on), str(data["ends_on"])]
            run.ends_on = data["ends_on"]
        if "handover_to_id" in data:
            target = _handover_target(run.user, data["handover_to_id"])
            if (target.pk if target else None) != run.handover_to_id:
                changes["handover_to_id"] = [str(run.handover_to_id or ""), str(data["handover_to_id"] or "")]
                run.handover_to = target
    elif {"ends_on", "handover_to_id"} & set(data):
        raise conflict("Параметры ухода есть только в увольнении.", code="wrong_kind")
    if "note" in data and (data["note"] or "") != run.note:
        changes["note"] = True
        run.note = (data["note"] or "")[:500]
    if changes:
        run.save()
        audit.log("checklist_run.updated", run, actor, changes)
    return run


@transaction.atomic
def complete_item(actor, run, item_id, note=""):
    run = _locked_run(run)
    require_run(actor, "update", run)
    _active(run)
    item = run.items.select_for_update(of=("self",)).filter(pk=item_id).first()
    if item is None:
        raise access.not_found()
    if item.action in (ItemAction.REVOKE_ACCESS, ItemAction.HANDOVER_TASKS):
        raise conflict("Пункт выполняется системой при отзыве доступа.", code="system_item")
    if item.done_at is None:
        item.done_at, item.done_by, item.note = timezone.now(), actor, (note or "")[:500]
        item.save(update_fields=["done_at", "done_by", "note"])
        audit.log("checklist_run.item_completed", run, actor, {"item": str(item.pk), "title": item.title})
    return run


def _open_tasks(user):
    from apps.tasks.models import ACTIVE_STATUSES, Task

    return list(Task.objects.filter(assignee=user, status__in=ACTIVE_STATUSES).order_by("created_at"))


def _handover_tasks(run):
    tasks = _open_tasks(run.user)
    if not tasks:
        return 0
    if run.handover_to_id is None:
        raise conflict(
            "У сотрудника есть открытые задачи: укажите, кому их передать.",
            code="handover_required",
            details={"open_tasks": [str(len(tasks))]},
        )
    from apps.tasks import services as task_services

    for task in tasks:
        try:
            # задачей распоряжается её руководитель: передача идёт от имени согласовавшего увольнение
            task_services.assign_task(run.approved_by, task.pk, {"assignee_id": run.handover_to_id})
        except ApiError as exc:
            raise conflict(
                "Не удалось передать задачу: передайте её вручную или выберите другого сотрудника.",
                code="handover_failed",
                details={"task_id": [str(task.pk)], "reason": [exc.code]},
            )
    return len(tasks)


def _mark_system_items(run, actor, actions):
    now = timezone.now()
    run.items.filter(action__in=actions, done_at__isnull=True).update(done_at=now, done_by=actor)


def _require_approved(run):
    if run.approval_status != ApprovalStatus.APPROVED or run.approved_by is None:
        raise conflict("Увольнение ещё не согласовано.", code="approval_required")


def _handover(actor, run):
    moved = _handover_tasks(run)
    _mark_system_items(run, actor, [ItemAction.HANDOVER_TASKS])
    return moved


def _deactivate(actor, run):
    """Отключение учётной записи существующим сервисом accounts. Идемпотентно. Ранги проверены при согласовании."""
    _require_approved(run)
    if run.access_revoked_at is not None:
        return
    accounts.set_active(actor, run.user, False, reason="offboarding")
    run.access_revoked_at = timezone.now()
    run.save(update_fields=["access_revoked_at", "updated_at"])
    _mark_system_items(run, actor, [ItemAction.REVOKE_ACCESS])
    audit.log(
        "checklist_run.access_revoked",
        run,
        actor,
        {"user": str(run.user_id), "approved_by": str(run.approved_by_id)},
    )


@transaction.atomic
def revoke_access(actor, run):
    run = _locked_run(run)
    require_run(actor, "update", run)
    if run.kind != ChecklistKind.OFFBOARDING:
        raise conflict("Отзыв доступа есть только в увольнении.", code="wrong_kind")
    _active(run)
    _require_approved(run)
    if run.access_revoked_at is None:
        _handover(actor, run)
        _deactivate(actor, run)
    return run


@transaction.atomic
def complete_run(actor, run):
    run = _locked_run(run)
    require_run(actor, "update", run)
    _active(run)
    pending = list(
        run.items.filter(is_blocking=True, done_at__isnull=True).exclude(
            action__in=[
                ItemAction.REVOKE_ACCESS,
                ItemAction.HANDOVER_TASKS,
            ]
        )
    )
    if run.kind == ChecklistKind.OFFBOARDING and any(i.action == ItemAction.ASSETS for i in pending):
        raise conflict(
            "Имущество не возвращено.",
            code="assets_not_returned",
            details={"items": [i.title for i in pending if i.action == ItemAction.ASSETS]},
        )
    if pending:
        raise conflict(
            "Не закрыты обязательные пункты.",
            code="blocking_items_open",
            details={"items": [i.title for i in pending]},
        )
    if run.kind == ChecklistKind.OFFBOARDING:
        _require_approved(run)
        _handover(actor, run)  # и после отключения по сроку: задачи могли остаться непереданными
        _deactivate(actor, run)
    run.status, run.completed_at = RunStatus.DONE, timezone.now()
    run.save(update_fields=["status", "completed_at", "updated_at"])
    audit.log("checklist_run.completed", run, actor, {"kind": run.kind, "user": str(run.user_id)})
    return run


@transaction.atomic
def cancel_run(actor, run):
    run = _locked_run(run)
    require_run(actor, "update", run)
    _active(run)
    if run.access_revoked_at is not None:
        raise conflict("Доступ уже отозван: отменить увольнение нельзя.", code="access_already_revoked")
    run.status = RunStatus.CANCELLED
    run.save(update_fields=["status", "updated_at"])
    if run.approval_status == ApprovalStatus.PENDING:
        try:
            workflow.cancel(actor, run.workflow_instance_id, "Увольнение отменено")
        except ApiError as exc:
            if exc.status_code == 404:  # чужое согласование отзывает инициатор или директор
                raise permission_denied()
            raise
    audit.log("checklist_run.cancelled", run, actor, {"kind": run.kind})
    return run


@transaction.atomic
def archive_run(actor, run):
    run = _locked_run(run)
    require_run(actor, "archive" if run.kind == ChecklistKind.ONBOARDING else "approve", run)
    if run.status == RunStatus.ACTIVE:
        raise conflict("Сначала отмените или завершите чек-лист.", code="run_active")
    _soft_delete(run, actor)
    audit.log("checklist_run.archived", run, actor, {})
    return run


@transaction.atomic
def _revoke_due(run):
    run = _locked_run(run)
    if run.status != RunStatus.ACTIVE or run.access_revoked_at is not None or run.ends_on > _today():
        return False  # за время ожидания блокировки чек-лист закрыли или перенесли дату
    try:
        with transaction.atomic():
            _handover(run.approved_by, run)
    except ApiError as exc:
        # непереданные задачи не оставляют уволенному доступ: пункт остаётся открытым до закрытия чек-листа
        logger.warning("offboarding %s: задачи не переданы (%s)", run.pk, exc.code)
    _deactivate(run.approved_by, run)
    return True


def process_due_offboarding():
    """Beat: согласованное увольнение отключает учётку не позже `ends_on`, даже если пункты не закрыты
    (чек-лист остаётся активным). Ошибка одного чек-листа не мешает остальным."""
    done = 0
    runs = ChecklistRun.objects.filter(
        kind=ChecklistKind.OFFBOARDING,
        status=RunStatus.ACTIVE,
        approval_status=ApprovalStatus.APPROVED,
        approved_by__isnull=False,
        access_revoked_at__isnull=True,
        ends_on__lte=_today(),
    )
    for run in runs:
        try:
            done += _revoke_due(run)
        except Exception:
            logger.exception("offboarding %s: доступ не отозван", run.pk)
    return done
