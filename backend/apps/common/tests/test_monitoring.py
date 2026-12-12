import sys

import pytest

from apps.common import monitoring
from apps.platform_events import services
from apps.platform_events.models import OutboxEvent, OutboxStatus


def test_scrub_event_removes_pii():
    event = {
        "request": {
            "url": "https://x/api",
            "data": {"password": "p"},
            "cookies": {"a": 1},
            "headers": {"A": "b"},
        },
        "user": {"id": "u1", "email": "a@b.c", "ip_address": "1.2.3.4"},
    }
    out = monitoring.scrub_event(event)
    assert out["request"] == {"url": "https://x/api"}
    assert out["user"] == {"id": "u1"}


def test_init_sentry_disabled_without_dsn():
    assert monitoring.init_sentry(dsn="") is False


def test_init_sentry_without_sdk_is_safe(monkeypatch):
    monkeypatch.setitem(sys.modules, "sentry_sdk", None)  # import -> ImportError
    assert monitoring.init_sentry(dsn="https://k@example.invalid/1") is False


def test_init_sentry_passes_safe_options(monkeypatch):
    sdk = pytest.importorskip("sentry_sdk")
    captured = {}
    monkeypatch.setattr(sdk, "init", lambda **kw: captured.update(kw))
    assert monitoring.init_sentry(dsn="https://k@example.invalid/1", environment="staging", release="r1")
    assert captured["send_default_pii"] is False
    assert captured["before_send"] is monitoring.scrub_event
    assert captured["environment"] == "staging" and captured["release"] == "r1"


@pytest.mark.django_db
def test_health_reports_stuck_outbox_without_503(anon):
    OutboxEvent.objects.create(event_type="x", status=OutboxStatus.DEAD, last_error="Handler: ValueError")
    r = anon.get("/api/v1/health/")
    body = r.json()
    assert r.status_code == 200
    assert body["status"] == "ok" and body["outbox"] == "stuck" and body["outbox_stuck"] == 1
    assert "Handler" not in r.text  # last_error наружу не отдаётся


@pytest.mark.django_db
def test_health_db_failure_hides_details(anon, monkeypatch):
    def boom():
        raise RuntimeError("password=hunter2 host=db")

    monkeypatch.setattr(services, "stuck_count", boom)
    r = anon.get("/api/v1/health/")
    assert r.status_code == 200 and r.json()["outbox"] == "error"
    assert "hunter2" not in r.text
