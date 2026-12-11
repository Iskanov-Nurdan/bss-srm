"""Рабочие сутки считаются в поясе филиала сотрудника, а не организации."""

import datetime as dt

import pytest

from apps.organizations.models import Branch, Company, Organization
from apps.timekeeping import services
from apps.timekeeping.models import MarkKind, MarkMethod

pytestmark = pytest.mark.django_db

# 22:30 14.12 в Бишкеке (UTC+6) = 01:30 15.12 в Токио (UTC+9)
LATE_EVENING = dt.datetime(2026, 12, 14, 16, 30, tzinfo=dt.UTC)


def _move_to_tokyo(user):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Альфа")
    branch = Branch.objects.create(company=company, name="Токио", timezone="Asia/Tokyo")
    user.profile.company, user.profile.branch = company, branch
    user.profile.save()


def test_workday_uses_organization_timezone_without_branch(world):
    _, workday = services._create_mark(world.emp_it, MarkKind.IN, LATE_EVENING, MarkMethod.MANUAL)
    assert workday == dt.date(2026, 12, 14)


def test_workday_uses_branch_timezone(world):
    _move_to_tokyo(world.emp_it)
    _, workday = services._create_mark(world.emp_it, MarkKind.IN, LATE_EVENING, MarkMethod.MANUAL)
    assert workday == dt.date(2026, 12, 15)
    assert services.next_kind(world.emp_it, LATE_EVENING + dt.timedelta(hours=1)) == MarkKind.OUT
