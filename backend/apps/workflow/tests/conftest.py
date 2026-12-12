import uuid

import pytest
from django.db import transaction

from apps.workflow import definitions, handlers, services
from apps.workflow.models import WorkflowDefinition

BRANCH_SPEC = {
    "code": "t_branching",
    "version": 1,
    "object_type": "t_object",
    "steps": [
        {
            "key": "head",
            "approvers": {"rule": "department_manager"},
            "mode": "any",
            "due_hours": 10,
            "escalate_to": {"rule": "role", "role": "director"},
        },
        {
            "key": "director",
            "when": {"field": "amount", "gte": 1000},
            "approvers": {"rule": "role", "role": "director"},
            "mode": "any",
        },
    ],
    "on_approved": "t.approved",
    "on_rejected": "t.rejected",
}


@pytest.fixture
def spec(db):
    definitions.sync_definitions([BRANCH_SPEC])
    return WorkflowDefinition.objects.get(code="t_branching")


@pytest.fixture
def calls():
    log = []
    handlers.register_handler("t.approved", lambda i: log.append(("approved", i.pk)))
    handlers.register_handler("t.rejected", lambda i: log.append(("rejected", i.pk)))
    yield log
    handlers.unregister_handler("t.approved")
    handlers.unregister_handler("t.rejected")


@pytest.fixture
def start(world, spec):
    def _start(initiator=None, amount=10, dept=None, code="t_branching", **kw):
        with transaction.atomic():
            return services.start(
                code,
                object_type="t_object",
                object_id=kw.pop("object_id", uuid.uuid4()),
                initiator=initiator or world.emp_it,
                department=dept or world.it,
                title="Тест",
                context={"amount": amount},
                **kw,
            )

    return _start


def pending_step(instance):
    return instance.steps.get(status="pending")
