"""CORE-02 / ADR-005: внешняя учётка не получает ни одного внутреннего маршрута."""

import pathlib
import re
import uuid

import pytest
from django.db import IntegrityError, transaction
from django.urls import URLPattern, URLResolver, get_resolver

from apps.accounts.models import AccountType, User
from apps.accounts.scopes import get_access_context
from tests.helpers import PASSWORD, make_user

pytestmark = pytest.mark.django_db

# маршруты без JWT-аутентификации и то, что порталу разрешено явно
OPEN = {
    "auth-login",
    "auth-refresh",
    "auth-logout",
    "health",
    "auth-me",
    "auth-change-password",
    "kiosk-qr",
} | {
    "auth-password-reset",
    "auth-password-reset-confirm",
}
METHODS = ("get", "post", "put", "patch", "delete")


@pytest.fixture
def portal(world):
    # роль намеренно «богатая»: она не должна ничего давать внешней учётке
    user = make_user("parent@example.com", "director")
    user.account_type = AccountType.PORTAL
    user.save(update_fields=["account_type"])
    return User.objects.get(pk=user.pk)


def _routes(patterns, prefix=""):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _routes(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.name


def _concrete(route):
    def value(match):
        kind = match.group(1)
        return str(uuid.uuid4()) if kind == "uuid" else "1" if kind == "int" else "x"

    return "/" + re.sub(r"<(?:(\w+):)?\w+>", value, route)


def test_every_internal_route_is_closed(api, portal):
    client = api(portal)
    checked, leaks = 0, []
    for route, name in _routes(get_resolver().url_patterns):
        if not route.startswith("api/v1/") or name in OPEN or name == "user-avatar":
            continue
        url = _concrete(route)
        for method in METHODS:
            res = getattr(client, method)(url)
            checked += 1
            if res.status_code != 403 or res.json()["error"]["code"] != "portal_forbidden":
                leaks.append((method, url, res.status_code))
    assert checked > 300, checked
    assert leaks == []


def test_kiosk_route_rejects_user_tokens(api, portal, world):
    for user in (portal, world.sa):
        res = api(user).get("/api/v1/kiosk/qr/")
        assert res.status_code == 401 and res.json()["error"]["code"] == "kiosk_invalid"


def test_avatar_changes_are_closed(api, portal, world):
    url = f"/api/v1/users/{world.emp_it.pk}/avatar/"
    assert api(portal).post(url).status_code == 403
    assert api(portal).delete(url).status_code == 403


def test_portal_has_no_internal_permissions(portal, api):
    ctx = get_access_context(portal)
    assert not ctx.permissions and not ctx.visible and not ctx.is_org_wide
    me = api(portal).get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.json()["permissions"] == [] and me.json()["role"]["code"] == "portal"


def test_portal_can_log_in(anon, portal):
    res = anon.post("/api/v1/auth/login/", {"email": portal.email, "password": PASSWORD}, format="json")
    assert res.status_code == 200, res.content
    assert res.json()["user"]["permissions"] == []


def test_portal_is_invisible_to_staff(api, world, portal):
    client = api(world.director)
    for url in (
        "/api/v1/users/?is_active=all&page_size=100",
        "/api/v1/users/lookup/?search=parent",
        "/api/v1/search/?q=parent",
        "/api/v1/timesheet/",
        "/api/v1/absences/balances/",
        "/api/v1/reports/employees/",
    ):
        res = client.get(url)
        assert res.status_code < 500, url
        assert (
            "parent@example.com" not in res.content.decode() and str(portal.pk) not in res.content.decode()
        ), url
    assert client.get(f"/api/v1/users/{portal.pk}/").status_code == 404


def test_portal_cannot_get_admin_flags(portal):
    portal.is_staff = True
    with pytest.raises(IntegrityError), transaction.atomic():
        portal.save(update_fields=["is_staff"])


def test_domain_code_looks_people_up_through_staff_manager():
    apps = pathlib.Path(__file__).resolve().parents[2]
    # здесь нужны все учётки: вход, токены, уникальность email, блокировка уже найденной строки
    # models.py: синхронизация ФИО всех учёток одного человека
    allowed = {f"accounts/{m}.py" for m in ("auth_views", "authentication", "models", "services")}
    offenders = [
        str(path.relative_to(apps))
        for path in apps.rglob("*.py")
        if not {"tests", "migrations", "management"} & set(path.parts)
        and str(path.relative_to(apps)) not in allowed
        and "User.objects" in path.read_text()
    ]
    assert offenders == []
