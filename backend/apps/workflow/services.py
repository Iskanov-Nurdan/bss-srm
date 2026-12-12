"""Движок согласований (ADR-007). Все мутации — здесь: atomic + select_for_update на WorkflowInstance.

Домен вызывает `start()` внутри своей транзакции и реагирует на итог через `register_handler()`
(та же транзакция) или событие outbox `workflow.instance.<status>`.
"""

import datetime as dt
import logging
import uuid
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import conflict, not_found, permission_denied, validation_error
from apps.notifications.services import notify
from apps.platform_events import services as platform_events

from . import approvers, conditions
from .handlers import get_handler
from .models import (
    InstanceStatus,
    StepStatus,
    WorkflowAssignee,
    WorkflowDefinition,
    WorkflowEvent,
    WorkflowInstance,
    WorkflowStep,
)

logger = logging.getLogger(__name__)

VIEW = "management.approvals.view"
UPDATE = "management.approvals.update"
DECISIONS = {"approve": "approved", "reject": "rejected", "return": "returned"}
FINAL_HANDLER = {
    InstanceStatus.APPROVED: "on_approved",
    InstanceStatus.REJECTED: "on_rejected",
    InstanceStatus.RETURNED: "on_returned",
    InstanceStatus.CANCELLED: "on_cancelled",
}
REMIND_FRACTION = 0.25  # напоминание, когда до срока осталось 25% длительности шага


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (Decimal, uuid.UUID, dt.date, dt.datetime)):
        return str(value)
    return value


def _event(instance, event, actor=None, step=None, **data):
    return WorkflowEvent.objects.create(
        id=uuid.uuid4(), instance=instance, step=step, actor=actor, event=event, data=_json_safe(data)
    )


def _payload(instance, step=None):
    p = {
        "instance_id": str(instance.pk),
        "code": instance.code,
        "object_type": instance.object_type,
        "object_id": str(instance.object_id),
    }
    if step is not None:
        p["step_id"] = str(step.pk)
    return p


def _lock(instance_id):
    return (
        WorkflowInstance.objects.select_for_update()
        .select_related("definition", "initiator")
        .get(pk=instance_id)
    )


# ------------------------------------------------------------------ start
def start(code, *, object_type, object_id, initiator, department=None, title="", context=None):
    """Запустить процесс по объекту. Вызывать внутри транзакции домена: откат уберёт и экземпляр."""
    if not connection.in_atomic_block:
        raise RuntimeError("workflow.start() вызывается только внутри transaction.atomic()")
    definition = WorkflowDefinition.objects.filter(code=code, is_active=True).order_by("-version").first()
    if definition is None:
        raise RuntimeError(f"Нет активного определения процесса {code!r}")
    if definition.object_type != object_type:
        raise ValueError(f"Процесс {code} работает с {definition.object_type}, получен {object_type}")
    if WorkflowInstance.objects.filter(
        object_type=object_type, object_id=object_id, code=code, status=InstanceStatus.RUNNING
    ).exists():
        raise conflict("По этому объекту уже идёт согласование.", "already_running")
    instance = WorkflowInstance.objects.create(
        definition=definition,
        code=code,
        object_type=object_type,
        object_id=object_id,
        title=title[:255],
        department=department,
        initiator=initiator,
        context=_json_safe(context or {}),
    )
    WorkflowStep.objects.bulk_create(
        WorkflowStep(
            instance=instance,
            index=i,
            key=s["key"],
            mode=s.get("mode", "any"),
            spec=s,
        )
        for i, s in enumerate(definition.spec["steps"])
    )
    _event(instance, "started", initiator, definition=f"{code} v{definition.version}")
    audit.log(
        "workflow.started",
        instance,
        initiator,
        {"code": code, "version": definition.version, "object_type": object_type},
    )
    _activate_from(instance, 0)
    return instance


def _activate_from(instance, index):
    steps = list(instance.steps.all())
    for step in steps[index:]:
        when = step.spec.get("when")
        if when is not None:
            try:
                applies = conditions.evaluate(when, instance.context)
            except conditions.ConditionError:
                logger.exception("workflow: условие шага %s", step.key)
                return _finish(instance, InstanceStatus.FAILED, reason=f"condition:{step.key}")
            if not applies:
                step.status = StepStatus.SKIPPED
                step.save(update_fields=["status"])
                _event(instance, "step_skipped", step=step, key=step.key)
                continue
        users = approvers.resolve(step.spec["approvers"], instance)
        if not users:
            return _finish(instance, InstanceStatus.FAILED, reason=f"no_approvers:{step.key}")
        now = timezone.now()
        step.status = StepStatus.PENDING
        step.activated_at = now
        if step.spec.get("due_hours"):
            step.due_at = now + dt.timedelta(hours=step.spec["due_hours"])
        step.save(update_fields=["status", "activated_at", "due_at"])
        WorkflowAssignee.objects.bulk_create(WorkflowAssignee(step=step, user=u) for u in users)
        instance.current_step = step.index
        instance.save(update_fields=["current_step", "updated_at"])
        _event(instance, "step_activated", step=step, key=step.key, approvers=[str(u.pk) for u in users])
        notify(
            users,
            "approval_requested",
            f"Согласование: {instance.title or instance.code}",
            f"Шаг «{step.key}». Инициатор: {instance.initiator.full_name}",
            _payload(instance, step),
            dedup_key=f"approval_requested:{step.pk}",
            actor=instance.initiator,
        )
        return None
    return _finish(instance, InstanceStatus.APPROVED)


# ----------------------------------------------------------------- finish
def _finish(instance, status, *, actor=None, reason=""):
    instance.status = status
    instance.finished_at = timezone.now()
    instance.failure_reason = reason[:200]
    instance.save(update_fields=["status", "finished_at", "failure_reason", "updated_at"])
    _event(instance, "finished", actor, status=status, reason=reason)
    audit.log(
        "workflow.failed" if status == InstanceStatus.FAILED else "workflow.finished",
        instance,
        actor,
        {"status": status, "reason": reason},
    )
    if status == InstanceStatus.FAILED:
        # процесс не должен «пройти сам»: сообщаем администраторам и инициатору
        admins = User.staff.filter(is_active=True, role__code__in=["super_admin", "director"])
        notify(
            admins,
            "approval_escalated",
            f"Согласование не запущено: {instance.title or instance.code}",
            f"Не найдены согласующие ({reason}).",
            _payload(instance),
            dedup_key=f"approval_failed:{instance.pk}",
        )
    notify(
        [instance.initiator],
        "approval_decided",
        f"Согласование: {instance.title or instance.code} — {InstanceStatus(status).label.lower()}",
        "",
        {**_payload(instance), "status": status},
        dedup_key=f"approval_decided:{instance.pk}",
        actor=actor,
    )
    handler_name = instance.definition.spec.get(FINAL_HANDLER.get(status, ""))
    if handler_name:
        handler = get_handler(handler_name)
        if handler is None:
            logger.error("workflow: обработчик %s не зарегистрирован", handler_name)
            _event(instance, "handler_missing", handler=handler_name)
        else:
            handler(instance)
    platform_events.publish(
        f"workflow.instance.{status}",
        {**_payload(instance), "status": status},
        aggregate_type="workflow_instance",
        aggregate_id=instance.pk,
    )
    return instance


# ----------------------------------------------------------------- access
def _is_visible(user, instance, ctx):
    if instance.initiator_id == user.pk:
        return True
    if WorkflowAssignee.objects.filter(step__instance=instance, user=user).exists():
        return True
    # руководитель области: право просмотра + отдел в зоне видимости (сотрудник видит только своё)
    dept = instance.department_id
    return ctx.has_perm_in(VIEW, department_id=dept) and (ctx.is_org_wide or dept in ctx.visible)


def visible_step_or_404(user, step_id):
    """Шаг, видимый пользователю: инициатор, согласующий или руководитель области. Иначе 404."""
    step = (
        WorkflowStep.objects.select_related(
            "instance__initiator", "instance__department", "instance__definition"
        )
        .filter(pk=step_id)
        .first()
    )
    if step is None or not _is_visible(user, step.instance, get_access_context(user)):
        raise not_found()
    return step


# ----------------------------------------------------------------- decide
def decide(user, step_id, decision, comment=""):
    if decision not in DECISIONS:
        raise validation_error({"decision": ["Допустимо: approve, reject, return."]})
    comment = (comment or "").strip()
    if decision != "approve" and not comment:
        raise validation_error({"comment": ["Укажите причину."]})
    head = WorkflowStep.objects.filter(pk=step_id).values("instance_id").first()
    if head is None:
        raise not_found()
    with transaction.atomic():
        instance = _lock(head["instance_id"])
        step = instance.steps.get(pk=step_id)
        ctx = get_access_context(user)
        if not _is_visible(user, instance, ctx):
            raise not_found()
        if user.pk == instance.initiator_id:
            raise permission_denied("Нельзя согласовывать своё.")
        assignee = step.assignees.filter(user=user).first()
        if assignee is None or not approvers.can_decide(user, instance.department_id):
            raise permission_denied()
        if assignee.decision is not None:
            raise conflict("Вы уже приняли решение по этому шагу.", "invalid_state")
        if instance.status != InstanceStatus.RUNNING or step.status != StepStatus.PENDING:
            raise conflict("Шаг уже не ожидает решения.", "invalid_state")
        now = timezone.now()
        assignee.decision, assignee.comment, assignee.decided_at = DECISIONS[decision], comment, now
        assignee.save(update_fields=["decision", "comment", "decided_at"])
        _event(instance, "decided", user, step, decision=decision, comment=comment)
        audit.log("workflow.decided", instance, user, {"step": step.key, "decision": decision})
        if decision == "approve":
            if step.mode == "all" and not assignee.is_escalation:
                regular = step.assignees.filter(is_escalation=False)
                if regular.filter(decision__isnull=True).exists():
                    return instance  # ждём остальных
            step.status, step.decided_at = StepStatus.APPROVED, now
            step.save(update_fields=["status", "decided_at"])
            _activate_from(instance, step.index + 1)
        else:
            step.status = StepStatus.REJECTED if decision == "reject" else StepStatus.RETURNED
            step.decided_at = now
            step.save(update_fields=["status", "decided_at"])
            _finish(
                instance,
                InstanceStatus.REJECTED if decision == "reject" else InstanceStatus.RETURNED,
                actor=user,
                reason=comment,
            )
        return instance


# ----------------------------------------------------------------- cancel
def cancel(user, instance_id, reason=""):
    with transaction.atomic():
        instance = WorkflowInstance.objects.filter(pk=instance_id).values("pk").first()
        if instance is None:
            raise not_found()
        instance = _lock(instance_id)
        ctx = get_access_context(user)
        if not _is_visible(user, instance, ctx):
            raise not_found()
        if instance.initiator_id != user.pk and not ctx.has_perm_in(
            UPDATE, department_id=instance.department_id
        ):
            raise permission_denied()
        if instance.status != InstanceStatus.RUNNING:
            raise conflict("Согласование уже завершено.", "invalid_state")
        instance.steps.filter(status__in=[StepStatus.PENDING, StepStatus.WAITING]).update(
            status=StepStatus.SKIPPED
        )
        audit.log("workflow.cancelled", instance, user, {"reason": reason})
        return _finish(instance, InstanceStatus.CANCELLED, actor=user, reason=reason)


# --------------------------------------------------------------- deadlines
def check_deadlines(now=None):
    """Напоминания, просрочка и эскалация. Вызывается из Celery beat; безопасно при повторных запусках."""
    now = now or timezone.now()
    ids = (
        WorkflowStep.objects.filter(
            status=StepStatus.PENDING, due_at__isnull=False, instance__status=InstanceStatus.RUNNING
        )
        .filter(Q(due_at__lte=now) | Q(remind_sent_at__isnull=True))
        .filter(Q(escalated_at__isnull=True) | Q(overdue_notified_at__isnull=True))
        .values_list("pk", flat=True)
    )
    done = 0
    for step_id in list(ids):
        done += _process_deadline(step_id, now)
    return done


def _process_deadline(step_id, now):
    head = WorkflowStep.objects.filter(pk=step_id).values("instance_id").first()
    if head is None:
        return 0
    with transaction.atomic():
        instance = _lock(head["instance_id"])
        step = instance.steps.get(pk=step_id)
        if (
            instance.status != InstanceStatus.RUNNING
            or step.status != StepStatus.PENDING
            or step.due_at is None
        ):
            return 0
        waiting = [a.user for a in step.assignees.select_related("user") if a.decision is None]
        changed = 0
        if now < step.due_at:
            window = (step.due_at - step.activated_at) * REMIND_FRACTION
            if step.remind_sent_at is None and now >= step.due_at - window:
                step.remind_sent_at = now
                step.save(update_fields=["remind_sent_at"])
                notify(
                    waiting,
                    "approval_requested",
                    f"Скоро срок согласования: {instance.title or instance.code}",
                    f"Шаг «{step.key}», срок до {step.due_at:%d.%m.%Y %H:%M} UTC",
                    _payload(instance, step),
                    dedup_key=f"approval_reminder:{step.pk}",
                )
                _event(instance, "reminded", step=step)
                changed = 1
            return changed
        if step.overdue_notified_at is None:
            step.overdue_notified_at = now
            step.save(update_fields=["overdue_notified_at"])
            notify(
                waiting,
                "approval_overdue",
                f"Согласование просрочено: {instance.title or instance.code}",
                f"Шаг «{step.key}»",
                _payload(instance, step),
                dedup_key=f"approval_overdue:{step.pk}",
            )
            _event(instance, "overdue", step=step)
            changed = 1
        if step.escalated_at is None:
            step.escalated_at = now
            step.save(update_fields=["escalated_at"])
            rule = step.spec.get("escalate_to")
            if rule:
                existing = set(step.assignees.values_list("user_id", flat=True))
                users = approvers.resolve(rule, instance, exclude_ids=existing)
                if users:
                    WorkflowAssignee.objects.bulk_create(
                        WorkflowAssignee(step=step, user=u, is_escalation=True) for u in users
                    )
                    notify(
                        users,
                        "approval_escalated",
                        f"Эскалация согласования: {instance.title or instance.code}",
                        f"Шаг «{step.key}» просрочен",
                        _payload(instance, step),
                        dedup_key=f"approval_escalated:{step.pk}",
                    )
                    _event(instance, "escalated", step=step, to=[str(u.pk) for u in users])
                    audit.log("workflow.escalated", instance, None, {"step": step.key})
                else:
                    _event(instance, "escalation_skipped", step=step, reason="no_approvers")
            changed = 1
        return changed
