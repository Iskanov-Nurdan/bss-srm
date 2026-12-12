import pytest

from apps.platform_events.models import OutboxEvent
from tests.helpers import idem


@pytest.mark.django_db
def test_task_creation_writes_outbox_event(world, api):
    r = api(world.head_it).post(
        "/api/v1/tasks/", {"title": "Событие", "department_id": str(world.it.pk)}, format="json", **idem()
    )
    assert r.status_code == 201
    ev = OutboxEvent.objects.get(event_type="task.created")
    assert ev.aggregate_type == "task" and str(ev.aggregate_id) == r.json()["id"]
    assert ev.payload == {
        "task_id": r.json()["id"],
        "department_id": str(world.it.pk),
        "creator_id": str(world.head_it.pk),
    }


@pytest.mark.django_db
def test_failed_task_creation_leaves_no_event(world, api):
    r = api(world.head_it).post(
        "/api/v1/tasks/", {"title": "x", "department_id": "bad"}, format="json", **idem()
    )
    assert r.status_code == 400
    assert not OutboxEvent.objects.exists()
