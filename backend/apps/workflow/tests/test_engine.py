import datetime as dt
import uuid
from decimal import Decimal

import pytest
from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import ApiError
from apps.notifications.models import Notification
from apps.platform_events.models import OutboxEvent
from apps.workflow import conditions, definitions, services
from apps.workflow.models import InstanceStatus, WorkflowAssignee, WorkflowEvent, WorkflowInstance
from apps.workflow.tests.conftest import BRANCH_SPEC, pending_step


def err(fn, *a, **kw):
    with pytest.raises(ApiError) as e:
        fn(*a, **kw)
    return e.value


# ------------------------------------------------------------------ conditions
def test_conditions():
    ctx = {"amount": "1500.50", "kind": "a", "flag": True}
    assert conditions.evaluate({"field": "amount", "gte": 1000}, ctx)
    assert not conditions.evaluate({"field": "amount", "lt": Decimal(1000)}, ctx)
    assert conditions.evaluate({"field": "kind", "in": ["a", "b"]}, ctx)
    assert conditions.evaluate({"all": [{"field": "flag", "eq": True}, {"field": "kind", "ne": "z"}]}, ctx)
    assert conditions.evaluate({"not": {"field": "kind", "eq": "z"}}, ctx)
    assert not conditions.evaluate({"field": "missing", "eq": 1}, ctx)  # неизвестное поле: не выполнено


def test_condition_limit_from_settings(settings):
    settings.WORKFLOW_LIMITS = {"LIMIT_L1": 500}
    assert conditions.evaluate({"field": "amount", "gte": "LIMIT_L1"}, {"amount": 600})
    with pytest.raises(conditions.ConditionError):
        conditions.evaluate({"field": "amount", "gte": "LIMIT_NOPE"}, {"amount": 1})


@pytest.mark.parametrize("bad", [{}, {"field": "a"}, {"field": "a", "eq": 1, "gt": 2}, {"x": 1}, {"all": []}])
def test_invalid_conditions_rejected(bad):
    with pytest.raises(conditions.ConditionError):
        conditions.validate(bad)


def test_definition_validation_and_immutability(spec):
    with pytest.raises(definitions.DefinitionError):
        definitions.validate_spec({**BRANCH_SPEC, "steps": []})
    with pytest.raises(definitions.DefinitionError):
        definitions.validate_spec({**BRANCH_SPEC, "steps": [{"key": "x", "approvers": {"rule": "magic"}}]})
    changed = {**BRANCH_SPEC, "steps": BRANCH_SPEC["steps"][:1]}
    with pytest.raises(definitions.DefinitionError):  # опубликованную версию менять нельзя
        definitions.sync_definitions([changed])
    assert definitions.sync_definitions([{**changed, "version": 2}]) == 1
    assert definitions.sync_definitions([BRANCH_SPEC]) == 0  # повторная загрузка идемпотентна


@pytest.mark.django_db
def test_pilot_definition_loaded_by_migrate():
    from apps.workflow.models import WorkflowDefinition

    d = WorkflowDefinition.objects.get(code="document_approval", version=1)
    assert d.object_type == "document" and len(d.spec["steps"]) == 2


# ------------------------------------------------------------------ branching
@pytest.mark.django_db
def test_below_threshold_skips_director_step(world, start, calls):
    inst = start(amount=10)
    step = pending_step(inst)
    assert step.key == "head"
    assert list(step.assignees.values_list("user_id", flat=True)) == [world.head_it.pk]
    services.decide(world.head_it, step.pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.APPROVED
    assert inst.steps.get(key="director").status == "skipped"
    assert calls == [("approved", inst.pk)]
    assert OutboxEvent.objects.filter(event_type="workflow.instance.approved").count() == 1


@pytest.mark.django_db
def test_above_threshold_goes_to_director(world, start, calls):
    inst = start(amount=5000)
    services.decide(world.head_it, pending_step(inst).pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.RUNNING and inst.current_step == 1
    step = pending_step(inst)
    assert step.key == "director"
    assert world.director.pk in step.assignees.values_list("user_id", flat=True)
    services.decide(world.director, step.pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.APPROVED and calls == [("approved", inst.pk)]


@pytest.mark.django_db
def test_reject_and_return_finish_process(world, start, calls):
    a = start(amount=5000)
    services.decide(world.head_it, pending_step(a).pk, "reject", "Нет бюджета")
    a.refresh_from_db()
    assert a.status == InstanceStatus.REJECTED and a.failure_reason == "Нет бюджета"
    assert calls == [("rejected", a.pk)]
    b = start()
    services.decide(world.head_it, pending_step(b).pk, "return", "Доработать")
    b.refresh_from_db()
    assert b.status == InstanceStatus.RETURNED
    # после возврата можно отправить заново
    assert start(object_id=b.object_id).status == InstanceStatus.RUNNING


@pytest.mark.django_db
def test_comment_required_for_reject(world, start):
    inst = start()
    e = err(services.decide, world.head_it, pending_step(inst).pk, "reject", "")
    assert e.status_code == 400 and "comment" in e.details


@pytest.mark.django_db
def test_notifications_created_in_transaction(world, start):
    inst = start()
    assert Notification.objects.filter(recipient=world.head_it, type="approval_requested").count() == 1
    services.decide(world.head_it, pending_step(inst).pk, "approve")
    assert Notification.objects.filter(recipient=world.emp_it, type="approval_decided").count() == 1


@pytest.mark.django_db
def test_history_is_immutable_and_complete(world, start, calls):
    from apps.common.models import ImmutableError

    inst = start()
    services.decide(world.head_it, pending_step(inst).pk, "approve")
    events = list(WorkflowEvent.objects.filter(instance=inst).values_list("event", flat=True))
    assert events[0] == "started" and "decided" in events and events[-1] == "finished"
    ev = WorkflowEvent.objects.filter(instance=inst).first()
    with pytest.raises(ImmutableError):
        ev.save()
    with pytest.raises(ImmutableError):
        WorkflowEvent.objects.filter(instance=inst).update(event="x")
    from django.db import connection

    with pytest.raises(Exception, match="append-only"):  # триггер PostgreSQL
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute("UPDATE workflow_workflowevent SET event = 'x'")


# ------------------------------------------------------------------ rules
@pytest.mark.django_db
def test_initiator_excluded_and_falls_back_to_next_level(world, start):
    inst = start(initiator=world.head_it)  # сам руководитель: согласует следующий уровень
    users = set(pending_step(inst).assignees.values_list("user_id", flat=True))
    assert world.head_it.pk not in users and users == {world.deputy.pk}  # head -> deputy -> director


@pytest.mark.django_db
def test_failed_when_nobody_can_approve(world, start):
    inst = start(initiator=world.director, dept=world.it)
    world.head_it.is_active = False
    world.head_it.save()
    from apps.accounts.models import User

    User.staff.filter(role__code__in=["department_head", "deputy_director"]).update(is_active=False)
    inst2 = start(initiator=world.director, dept=world.legal)
    assert inst2.status == InstanceStatus.FAILED and inst2.failure_reason.startswith("no_approvers")
    assert Notification.objects.filter(recipient=world.sa, type="approval_escalated").exists()
    assert inst.pk != inst2.pk


@pytest.mark.django_db
def test_mode_all_requires_everyone(world, start, spec):
    all_spec = {
        "code": "t_all",
        "version": 1,
        "object_type": "t_object",
        "steps": [
            {"key": "both", "mode": "all", "approvers": {"rule": "explicit", "user_ids": []}},
        ],
    }
    all_spec["steps"][0]["approvers"]["user_ids"] = [str(world.head_it.pk), str(world.director.pk)]
    definitions.sync_definitions([all_spec])
    inst = start(code="t_all")
    step = pending_step(inst)
    services.decide(world.head_it, step.pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.RUNNING
    services.decide(world.director, step.pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.APPROVED


@pytest.mark.django_db
def test_user_field_rule(world, start, spec):
    definitions.sync_definitions(
        [
            {
                "code": "t_owner",
                "version": 1,
                "object_type": "t_object",
                "steps": [{"key": "owner", "approvers": {"rule": "user_field", "field": "owner_id"}}],
            }
        ]
    )
    with transaction.atomic():
        inst = services.start(
            "t_owner",
            object_type="t_object",
            object_id=uuid.uuid4(),
            initiator=world.emp_it,
            department=world.it,
            context={"owner_id": world.head_it.pk},
        )
    assert list(pending_step(inst).assignees.values_list("user_id", flat=True)) == [world.head_it.pk]


# ------------------------------------------------------------------ decide rules
@pytest.mark.django_db
def test_repeat_decision_is_409(world, start):
    inst = start(amount=5000)
    step = pending_step(inst)
    services.decide(world.head_it, step.pk, "approve")
    e = err(services.decide, world.head_it, step.pk, "approve")
    assert e.status_code == 409 and e.code == "invalid_state"
    assert WorkflowAssignee.objects.filter(step=step, decision="approved").count() == 1


@pytest.mark.django_db
def test_decision_on_finished_instance_is_409(world, start):
    inst = start()
    step = pending_step(inst)
    services.decide(world.head_it, step.pk, "approve")
    # директор виден по роли, но шаг закрыт
    assert err(services.decide, world.director, step.pk, "approve").status_code in (403, 409)


@pytest.mark.django_db
def test_self_approval_forbidden(world, start):
    inst = start(initiator=world.head_it)
    step = pending_step(inst)
    e = err(services.decide, world.head_it, step.pk, "approve")
    assert e.status_code == 403
    assert err(services.decide, world.director, uuid.uuid4(), "approve").status_code == 404


@pytest.mark.django_db
def test_foreign_scope_is_404_and_participant_without_right_is_403(world, start):
    inst = start()
    step = pending_step(inst)
    assert err(services.decide, world.emp_acc, step.pk, "approve").status_code == 404  # чужой, не участник
    assert (
        err(services.decide, world.head_acc, step.pk, "approve").status_code == 404
    )  # руководитель чужого отдела
    # директор видит, но не назначен на шаг head
    assert err(services.decide, world.director, step.pk, "approve").status_code == 403


@pytest.mark.django_db
def test_scoped_role_assignment_limits_approval(world, start):
    """Роль head, назначенная только на отдел бухгалтерии, не даёт права решать в IT."""
    from apps.accounts.models import Role, RoleAssignment
    from apps.accounts.scopes import invalidate_user

    RoleAssignment.objects.create(
        user=world.emp_it2,
        role=Role.objects.get(code="department_head"),
        scope_type="department",
        scope_id=world.acc.pk,
    )
    invalidate_user(world.emp_it2.pk)
    from apps.workflow import approvers

    assert approvers.can_decide(world.emp_it2, world.acc.pk)
    assert not approvers.can_decide(world.emp_it2, world.it.pk)
    # правило role находит его только для отдела области назначения
    rule = {"rule": "role", "role": "department_head"}
    inst_it = start()
    inst_acc = start(dept=world.acc, initiator=world.emp_acc)
    assert world.emp_it2 not in approvers.resolve(rule, inst_it)
    assert world.emp_it2 in approvers.resolve(rule, inst_acc)


# ------------------------------------------------------------------ rollback
@pytest.mark.django_db
def test_rollback_discards_instance_events_notifications(world, spec):
    class Boom(Exception):
        pass

    with pytest.raises(Boom):
        with transaction.atomic():
            services.start(
                "t_branching",
                object_type="t_object",
                object_id=uuid.uuid4(),
                initiator=world.emp_it,
                department=world.it,
                context={"amount": 1},
            )
            raise Boom
    assert not WorkflowInstance.objects.exists()
    assert not Notification.objects.filter(type="approval_requested").exists()


@pytest.mark.django_db
def test_failing_handler_rolls_back_decision(world, start):
    from apps.workflow import handlers

    handlers.unregister_handler("t.approved")
    handlers.register_handler("t.approved", lambda i: (_ for _ in ()).throw(RuntimeError("boom")))
    try:
        inst = start()
        step = pending_step(inst)
        with pytest.raises(RuntimeError):
            services.decide(world.head_it, step.pk, "approve")
    finally:
        handlers.unregister_handler("t.approved")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.RUNNING
    assert WorkflowAssignee.objects.get(step=step, user=world.head_it).decision is None
    assert not OutboxEvent.objects.filter(event_type="workflow.instance.approved").exists()


@pytest.mark.django_db
def test_start_requires_transaction_and_one_running(world, start, spec):
    oid = uuid.uuid4()
    start(object_id=oid)
    e = err(start, object_id=oid)
    assert e.status_code == 409 and e.code == "already_running"


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_start_outside_transaction_raises(world, spec):
    with pytest.raises(RuntimeError):
        services.start("t_branching", object_type="t_object", object_id=uuid.uuid4(), initiator=world.emp_it)


# ------------------------------------------------------------------ cancel
@pytest.mark.django_db
def test_cancel_by_initiator_only_or_manager(world, start, calls):
    inst = start()
    assert err(services.cancel, world.emp_it2, inst.pk).status_code == 404
    services.cancel(world.emp_it, inst.pk, "передумал")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.CANCELLED
    assert not inst.steps.filter(status="pending").exists()
    assert err(services.cancel, world.emp_it, inst.pk).status_code == 409
    other = start()
    services.cancel(world.director, other.pk)  # право update в области
    other.refresh_from_db()
    assert other.status == InstanceStatus.CANCELLED


# ------------------------------------------------------------------ deadlines
@pytest.mark.django_db
def test_reminder_then_overdue_then_escalation_once(world, start):
    inst = start()
    step = pending_step(inst)
    t0 = step.activated_at
    assert services.check_deadlines(now=t0 + dt.timedelta(hours=1)) == 0  # рано
    assert services.check_deadlines(now=t0 + dt.timedelta(hours=8)) == 1  # осталось <25% от 10 ч
    assert Notification.objects.filter(
        recipient=world.head_it, dedup_key=f"approval_reminder:{step.pk}"
    ).exists()
    assert services.check_deadlines(now=t0 + dt.timedelta(hours=9)) == 0  # напоминание не повторяется
    late = t0 + dt.timedelta(hours=11)
    assert services.check_deadlines(now=late) == 1
    step.refresh_from_db()
    assert step.escalated_at and step.overdue_notified_at
    assert Notification.objects.filter(recipient=world.head_it, type="approval_overdue").count() == 1
    esc = step.assignees.get(user=world.director)
    assert esc.is_escalation
    assert Notification.objects.filter(recipient=world.director, type="approval_escalated").count() == 1
    assert services.check_deadlines(now=late + dt.timedelta(hours=5)) == 0  # эскалация один раз
    # эскалированный согласующий может решить шаг
    services.decide(world.director, step.pk, "approve")
    inst.refresh_from_db()
    assert inst.status == InstanceStatus.APPROVED
    assert {"reminded", "overdue", "escalated"} <= set(inst.events.values_list("event", flat=True))


@pytest.mark.django_db
def test_decided_step_not_escalated(world, start):
    inst = start()
    step = pending_step(inst)
    services.decide(world.head_it, step.pk, "approve")
    assert services.check_deadlines(now=step.activated_at + dt.timedelta(days=5)) == 0
    assert not Notification.objects.filter(type="approval_overdue").exists()


@pytest.mark.django_db
def test_celery_task_runs(world, start):
    from apps.workflow.tasks import check_deadlines

    start()
    assert check_deadlines() == 0
    assert timezone.now()
