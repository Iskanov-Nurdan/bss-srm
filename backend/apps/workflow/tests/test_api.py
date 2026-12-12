import uuid

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.workflow import services
from apps.workflow.models import WorkflowAssignee
from apps.workflow.tests.conftest import pending_step

A = "/api/v1/approvals/"


def idem_key():
    return {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}


def decide(client, step, decision="approve", comment="", **kw):
    return client.post(
        f"{A}{step.pk}/decide/", {"decision": decision, "comment": comment}, format="json", **kw
    )


@pytest.mark.django_db
def test_my_approvals_pending_and_decided(world, api, start):
    inst = start()
    step = pending_step(inst)
    r = api(world.head_it).get(A)
    assert r.status_code == 200
    item = r.json()["results"][0]
    assert (
        item["id"] == str(step.pk)
        and item["step_key"] == "head"
        and item["initiator"]["id"] == str(world.emp_it.pk)
    )
    assert api(world.head_acc).get(A).json()["results"] == []  # чужие согласования не видны
    assert api(world.head_it).get(A + "?tab=decided").json()["results"] == []
    assert decide(api(world.head_it), step).status_code == 200
    assert api(world.head_it).get(A).json()["results"] == []
    done = api(world.head_it).get(A + "?tab=decided").json()["results"]
    assert done[0]["my_decision"] == "approved" and done[0]["instance_status"] == "approved"
    assert api(world.head_it).get(A + "?tab=bogus").status_code == 400


@pytest.mark.django_db
def test_card_access_by_role(world, api, start):
    step = pending_step(start())
    ok = api(world.head_it).get(f"{A}{step.pk}/")
    assert ok.status_code == 200
    body = ok.json()
    assert body["permissions"]["can_decide"] is True
    assert [s["key"] for s in body["steps"]] == ["head", "director"]
    assert body["history"][0]["event"] == "started"
    assert api(world.emp_it).get(f"{A}{step.pk}/").json()["permissions"]["can_decide"] is False  # инициатор
    assert api(world.director).get(f"{A}{step.pk}/").status_code == 200  # руководитель области
    assert api(world.deputy).get(f"{A}{step.pk}/").status_code == 200
    for outsider in (world.emp_it2, world.emp_acc, world.head_acc):
        assert api(outsider).get(f"{A}{step.pk}/").status_code == 404, outsider.email
    assert api(world.observer).get(f"{A}{step.pk}/").status_code == 403  # нет права просмотра согласований
    assert api(world.sa).get(f"{A}{step.pk}/").status_code == 200  # super_admin действует по всей организации
    assert api(world.head_it).get(f"{A}{uuid.uuid4()}/").status_code == 404
    assert api().get(A).status_code == 401


@pytest.mark.django_db
def test_decide_permissions_and_errors(world, api, start):
    step = pending_step(start())
    d = lambda user, **kw: decide(api(user), step, **kw)  # noqa: E731
    assert d(world.emp_acc).status_code == 404  # чужая область
    assert d(world.emp_it).status_code == 403  # инициатор: нельзя своё
    assert d(world.director).status_code == 403  # виден, но не назначен
    assert decide(api(world.head_it), step, "reject").status_code == 400  # причина обязательна
    assert decide(api(world.head_it), step, "maybe").status_code == 400
    r = d(world.head_it)
    assert r.status_code == 200 and r.json()["instance_status"] == "approved"
    again = d(world.head_it)
    assert again.status_code == 409 and again.json()["error"]["code"] == "invalid_state"


@pytest.mark.django_db
def test_decide_idempotency_key_replays_same_response(world, api, start):
    step = pending_step(start())
    key = idem_key()
    first = decide(api(world.head_it), step, **key)
    replay = decide(api(world.head_it), step, **key)
    assert first.status_code == replay.status_code == 200
    assert replay["Idempotent-Replayed"] == "true"
    assert WorkflowAssignee.objects.filter(step=step, decision="approved").count() == 1


@pytest.mark.django_db
def test_decide_reject_comment_visible_in_card(world, api, start):
    step = pending_step(start())
    r = decide(api(world.head_it), step, "reject", "Не по регламенту")
    assert r.status_code == 200 and r.json()["instance_status"] == "rejected"
    a = r.json()["steps"][0]["assignees"][0]
    assert a["decision"] == "rejected" and a["comment"] == "Не по регламенту"
    assert api(world.emp_it).get(f"{A}{step.pk}/").status_code == 200  # инициатор видит итог


@pytest.mark.django_db
def test_portal_account_has_no_access(world, api, start):
    from apps.accounts.models import User

    step = pending_step(start())
    portal = User.objects.create_user(
        email="p@x.kg", password="x", role=world.emp_it.role, account_type="portal"
    )
    r = api(portal).get(A)
    assert r.status_code in (401, 403, 404)
    assert api(portal).get(f"{A}{step.pk}/").status_code in (401, 403, 404)


@pytest.mark.django_db
def test_list_query_count_is_constant(world, api, start):
    start()
    c = api(world.head_it)
    with CaptureQueriesContext(connection) as few:
        c.get(A)
    for _ in range(6):
        start()
    with CaptureQueriesContext(connection) as many:
        r = c.get(A)
    assert len(r.json()["results"]) == 7
    assert len(many) == len(few)


@pytest.mark.django_db
def test_pilot_document_approval_definition(world, api):
    """Образец: «Согласование документа» работает по определению из репозитория, без правок модуля документов."""
    doc_id = uuid.uuid4()
    with transaction.atomic():
        inst = services.start(
            "document_approval",
            object_type="document",
            object_id=doc_id,
            initiator=world.emp_it,
            department=world.it,
            title="Регламент",
            context={"is_confidential": False},
        )
    step = pending_step(inst)
    assert step.key == "head" and decide(api(world.head_it), step).status_code == 200
    inst.refresh_from_db()
    assert inst.status == "approved" and inst.steps.get(key="director").status == "skipped"
    with transaction.atomic():
        conf = services.start(
            "document_approval",
            object_type="document",
            object_id=uuid.uuid4(),
            initiator=world.emp_it,
            department=world.it,
            context={"is_confidential": True},
        )
    decide(api(world.head_it), pending_step(conf))
    assert pending_step(conf).key == "director"
    assert decide(api(world.director), pending_step(conf)).status_code == 200
    conf.refresh_from_db()
    assert conf.status == "approved"
