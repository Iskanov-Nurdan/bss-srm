"""Обрезание списков и экспортов всегда видно клиенту."""

import pytest

from apps.common.limits import capped_response
from apps.timekeeping import absence_views, views

pytestmark = pytest.mark.django_db


def test_capped_response_marks_truncation():
    full = capped_response([1, 2], 2, lambda x: x)
    assert full.data == [1, 2] and "X-Truncated" not in full
    cut = capped_response([1, 2, 3], 2, lambda x: x)
    assert cut.data == [1, 2] and cut["X-Truncated"] == "2"


def test_timesheet_reports_truncation_and_refuses_partial_export(api, world, monkeypatch):
    monkeypatch.setattr(views, "TIMESHEET_LIMIT", 1)
    client = api(world.director)
    res = client.get("/api/v1/timesheet/")
    assert res.status_code == 200
    assert res["X-Truncated"] == "1" and res.data["truncated"] is True and len(res.data["rows"]) == 1
    assert client.get("/api/v1/timesheet/export/").status_code == 400


def test_balances_report_truncation(api, world, monkeypatch):
    monkeypatch.setattr(absence_views, "BALANCES_LIMIT", 1)
    res = api(world.director).get("/api/v1/absences/balances/")
    assert res.status_code == 200 and len(res.data) == 1 and res["X-Truncated"] == "1"
