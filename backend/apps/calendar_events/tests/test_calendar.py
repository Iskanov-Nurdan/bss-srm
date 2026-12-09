import datetime as dt
import uuid

import pytest
from django.utils import timezone

from apps.calendar_events.models import CalendarEvent, EventReminder
from apps.calendar_events.tasks import send_event_reminders
from apps.notifications.models import Notification
from tests.helpers import idem, iso, new_task

E = "/api/v1/calendar/events/"


def ev_body(world, **kw):
    start = timezone.now() + dt.timedelta(days=2)
    d = {
        "title": "Планёрка",
        "event_type": "meeting",
        "start_at": iso(start),
        "end_at": iso(start + dt.timedelta(hours=1)),
        "visibility": "participants",
        "participant_ids": [str(world.emp_it.pk)],
    }
    d.update(kw)
    return d


@pytest.mark.django_db
def test_create_and_visibility(world, api):
    r = api(world.head_it).post(E, ev_body(world), format="json", **idem())
    assert r.status_code == 201, r.json()
    ev = r.json()
    assert ev["organizer"]["id"] == str(world.head_it.pk) and ev["can_edit"] and len(ev["participants"]) == 1
    assert Notification.objects.filter(recipient=world.emp_it, type="event_invited").count() == 1
    assert api(world.emp_it).get(f"{E}{ev['id']}/").status_code == 200
    assert api(world.emp_it).get(f"{E}{ev['id']}/").json()["can_edit"] is False
    assert api(world.emp_acc).get(f"{E}{ev['id']}/").status_code == 404
    assert api(world.director).get(f"{E}{ev['id']}/").status_code == 404  # participants-only
    # department
    r = api(world.head_it).post(
        E, ev_body(world, visibility="department", department_id=str(world.it.pk)), format="json"
    )
    assert api(world.emp_it2).get(f"{E}{r.json()['id']}/").status_code == 200
    assert api(world.emp_acc).get(f"{E}{r.json()['id']}/").status_code == 404
    assert api(world.deputy).get(f"{E}{r.json()['id']}/").status_code == 200
    # organization
    r = api(world.director).post(
        E, ev_body(world, visibility="organization", participant_ids=[]), format="json"
    )
    assert r.status_code == 201
    assert api(world.emp_legal).get(f"{E}{r.json()['id']}/").status_code == 200


@pytest.mark.django_db
def test_create_rules(world, api):
    h = api(world.head_it)
    assert h.post(E, ev_body(world, visibility="organization"), format="json").status_code == 403
    assert h.post(E, ev_body(world, visibility="department"), format="json").status_code == 400
    assert (
        h.post(
            E, ev_body(world, visibility="department", department_id=str(world.acc.pk)), format="json"
        ).status_code
        == 403
    )
    assert api(world.observer).post(E, ev_body(world), format="json").status_code == 403
    r = h.post(E, ev_body(world, end_at="2020-01-01T00:00:00Z"), format="json")
    assert r.status_code == 400 and "end_at" in r.json()["error"]["details"]
    assert h.post(E, ev_body(world, participant_ids=[str(uuid.uuid4())]), format="json").status_code == 400
    assert h.post(E, {"title": "x"}, format="json").status_code == 400


@pytest.mark.django_db
def test_all_day_events_bishkek_no_day_shift(world, api):
    c = api(world.head_it)
    r = c.post(E, ev_body(world, all_day=True, start_at="2026-12-08", end_at="2026-12-09"), format="json")
    assert (
        r.status_code == 201 and r.json()["start_at"] == "2026-12-08" and r.json()["end_at"] == "2026-12-09"
    )
    ev = CalendarEvent.objects.get(pk=r.json()["id"])
    assert ev.start_at == dt.datetime(2026, 12, 7, 18, 0, tzinfo=dt.UTC)  # полночь Asia/Bishkek (UTC+6)
    feed = c.get(f"{E}?start=2026-12-01T00:00:00Z&end=2026-12-31T00:00:00Z").json()
    item = [i for i in feed if i["id"] == r.json()["id"]][0]
    assert item["all_day"] is True and item["start"] == "2026-12-08" and item["end"] == "2026-12-09"
    assert (
        c.post(
            E, ev_body(world, all_day=True, start_at="2026-12-08", end_at="2026-12-08"), format="json"
        ).status_code
        == 400
    )


@pytest.mark.django_db
def test_feed_events_and_deadlines(world, api, django_assert_max_num_queries):
    t = new_task(world, world.head_it, world.it, world.emp_it, deadline_days=3)
    api(world.head_it).post(E, ev_body(world, participant_ids=[]), format="json")
    start, end = iso(timezone.now()), iso(timezone.now() + dt.timedelta(days=10))
    c = api(world.emp_it)
    c.get(f"{E}?start={start}&end={end}")
    with django_assert_max_num_queries(8):
        feed = c.get(f"{E}?start={start}&end={end}").json()
    kinds = {i["kind"] for i in feed}
    assert kinds == {"task_deadline"}  # событие head без участников emp_it не видно
    d = feed[0]
    assert (
        d["id"] == str(t.pk)
        and d["can_edit"] is False
        and d["event_type"] is None
        and d["task"]["number"] == t.number
    )
    assert d["color_key"] == "medium" and d["start"] == d["end"]
    feed = api(world.head_it).get(f"{E}?start={start}&end={end}").json()
    assert {i["kind"] for i in feed} == {"event", "task_deadline"}
    assert [i["kind"] for i in api(world.head_it).get(f"{E}?start={start}&end={end}&kinds=event").json()] == [
        "event"
    ]
    assert api(world.head_it).get(f"{E}?start={start}&end={end}&overdue=true").json() == []
    assert (
        len(
            api(world.head_it)
            .get(f"{E}?start={start}&end={end}&user={world.emp_it.pk}&kinds=task_deadline")
            .json()
        )
        == 1
    )
    assert (
        api(world.head_it)
        .get(f"{E}?start={start}&end={end}&department={world.acc.pk}&kinds=task_deadline")
        .json()
        == []
    )
    # чужие задачи не попадают
    assert api(world.emp_acc).get(f"{E}?start={start}&end={end}").json() == []
    assert c.get(E).status_code == 400
    assert c.get(f"{E}?start=2026-01-01T00:00:00Z&end=2026-12-01T00:00:00Z").status_code == 400


@pytest.mark.django_db
def test_patch_delete_permissions(world, api):
    r = api(world.head_it).post(
        E, ev_body(world, department_id=str(world.it.pk), visibility="department"), format="json"
    )
    eid = r.json()["id"]
    assert api(world.emp_it).patch(f"{E}{eid}/", {"title": "x"}, format="json").status_code == 403
    assert api(world.emp_acc).patch(f"{E}{eid}/", {"title": "x"}, format="json").status_code == 404
    new_start = timezone.now() + dt.timedelta(days=5)
    r = api(world.head_it).patch(
        f"{E}{eid}/",
        {
            "title": "Новое",
            "start_at": iso(new_start),
            "end_at": iso(new_start + dt.timedelta(hours=2)),
            "participant_ids": [str(world.emp_it2.pk)],
        },
        format="json",
    )
    assert (
        r.status_code == 200
        and r.json()["title"] == "Новое"
        and [p["id"] for p in r.json()["participants"]] == [str(world.emp_it2.pk)]
    )
    assert Notification.objects.filter(recipient=world.emp_it2, type="event_invited").exists()
    assert (
        api(world.head_it).patch(f"{E}{eid}/", {"end_at": "2020-01-01T00:00:00Z"}, format="json").status_code
        == 400
    )
    assert api(world.deputy).delete(f"{E}{eid}/").status_code == 204  # менеджер отдела события
    assert api(world.head_it).get(f"{E}{eid}/").status_code == 404
    assert CalendarEvent.all_objects.get(pk=eid).is_deleted


@pytest.mark.django_db
def test_event_reminders_idempotent(world, api):
    r = api(world.head_it).post(E, ev_body(world, remind_minutes_before=30), format="json")
    eid = r.json()["id"]
    soon = timezone.now() + dt.timedelta(minutes=20)
    CalendarEvent.objects.filter(pk=eid).update(start_at=soon, end_at=soon + dt.timedelta(hours=1))
    assert send_event_reminders() == 2  # участник + организатор
    assert send_event_reminders() == 0
    assert Notification.objects.filter(type="event_reminder").count() == 2
    assert EventReminder.objects.filter(event_id=eid).count() == 2


@pytest.mark.django_db
def test_null_location_and_description_tolerated(world, api):
    c = api(world.head_it)
    r = c.post(E, ev_body(world, location=None, description=None), format="json", **idem())
    assert r.status_code == 201, r.json()
    assert r.json()["location"] == "" and r.json()["description"] == ""
    r2 = c.patch(f"{E}{r.json()['id']}/", {"location": "Каб. 1"}, format="json")
    assert r2.status_code == 200 and r2.json()["location"] == "Каб. 1"
    r3 = c.patch(f"{E}{r.json()['id']}/", {"location": None, "description": None}, format="json")
    assert r3.status_code == 200 and r3.json()["location"] == "" and r3.json()["description"] == ""
