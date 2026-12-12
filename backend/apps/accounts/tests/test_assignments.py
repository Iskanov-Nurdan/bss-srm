"""CORE-03 / ADR-004: дополнительные роли с областью действия."""

import datetime as dt

import pytest
from django.utils import timezone

from apps.accounts import scopes
from apps.accounts.models import AccountType, RoleAssignment
from apps.audit.models import AuditLog
from apps.organizations.models import Branch, Company, Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def places(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Альфа")
    return {
        "company": company,
        "a": Branch.objects.create(company=company, name="Центр"),
        "b": Branch.objects.create(company=company, name="Ош"),
    }


def _ctx(user):
    user._acl_ctx = None
    scopes.invalidate_user(user.pk)
    return scopes.get_access_context(user)


def _assign(api, actor, target, **body):
    return api(actor).post(f"/api/v1/users/{target.pk}/assignments/", body, format="json")


def test_user_without_assignments_keeps_legacy_access(world):
    """T-10: без дополнительных ролей права и области прежние."""
    ctx = _ctx(world.head_it)
    assert ctx.managed == frozenset([world.it.pk]) and ctx.visible == frozenset([world.it.pk])
    assert ctx.has_perm("tasks.manage") and len(ctx.grants) == 1
    assert _ctx(world.director).branch_scope() is None
    assert _ctx(world.emp_it).branch_scope() == frozenset()


def test_department_scoped_head_role_extends_managed_departments(api, world):
    res = _assign(
        api,
        world.sa,
        world.head_it,
        role="department_head",
        scope_type="department",
        scope_id=str(world.acc.pk),
    )
    assert res.status_code == 201, res.data
    ctx = _ctx(world.head_it)
    assert ctx.managed == frozenset([world.it.pk, world.acc.pk])
    assert ctx.has_perm_in("tasks.manage", department_id=world.acc.pk)
    assert not ctx.has_perm_in("tasks.manage", department_id=world.legal.pk)


def test_branch_scoped_role_does_not_leak_into_legacy_modules(api, world, places):
    res = _assign(
        api,
        world.sa,
        world.emp_it,
        role="department_head",
        scope_type="branch",
        scope_id=str(places["a"].pk),
    )
    assert res.status_code == 201
    ctx = _ctx(world.emp_it)
    assert not ctx.managed and not ctx.has_perm("tasks.manage")  # существующие модули видят только отделы
    assert ctx.has_perm_in("tasks.manage", branch_id=places["a"].pk)
    assert not ctx.has_perm_in("tasks.manage", branch_id=places["b"].pk)
    assert ctx.branch_scope() == frozenset([places["a"].pk])


def test_company_scope_covers_all_its_branches(api, world, places):
    _assign(
        api,
        world.sa,
        world.emp_it,
        role="observer",
        scope_type="company",
        scope_id=str(places["company"].pk),
    )
    assert _ctx(world.emp_it).branch_scope() == frozenset([places["a"].pk, places["b"].pk])


def test_own_branch_is_an_implicit_scope(world, places):
    world.emp_it.profile.branch = places["a"]
    world.emp_it.profile.company = places["company"]
    world.emp_it.profile.save()
    assert _ctx(world.emp_it).branch_scope() == frozenset([places["a"].pk])


def test_expired_and_future_assignments_are_ignored(world):
    role = world.head_it.role
    today = timezone.now().date()
    windows = (
        (world.acc, None, today - dt.timedelta(days=1)),
        (world.legal, today + dt.timedelta(days=1), None),
    )
    for dept, start, end in windows:
        RoleAssignment.objects.create(
            user=world.emp_it,
            role=role,
            scope_type="department",
            scope_id=dept.pk,
            valid_from=start,
            valid_to=end,
        )
    assert not _ctx(world.emp_it).managed


def test_assignment_cannot_escalate(api, world):
    body = {"scope_type": "organization"}
    # roles.manage есть только у super_admin: остальные получают 403 независимо от выдаваемой роли
    for actor in (world.head_it, world.director, world.deputy):
        for role in ("employee", "director", "super_admin"):
            assert _assign(api, actor, world.emp_it, role=role, **body).status_code == 403
    assert _assign(api, world.sa, world.emp_it, role="super_admin", **body).status_code == 201


def test_assignment_validation(api, world):
    d = world.sa
    assert _assign(api, d, world.emp_it, role="nope", scope_type="organization").status_code == 400
    assert _assign(api, d, world.emp_it, role="observer", scope_type="branch").status_code == 400
    assert (
        _assign(
            api,
            d,
            world.emp_it,
            role="observer",
            scope_type="branch",
            scope_id="3f1c0000-0000-0000-0000-000000000000",
        ).status_code
        == 400
    )
    assert (
        _assign(
            api, d, world.emp_it, role="observer", scope_type="organization", scope_id=str(world.it.pk)
        ).status_code
        == 400
    )
    ok = dict(role="observer", scope_type="department", scope_id=str(world.it.pk))
    assert (
        _assign(api, d, world.emp_it, valid_from="2026-02-01", valid_to="2026-01-01", **ok).status_code == 400
    )
    assert _assign(api, d, world.emp_it, **ok).status_code == 201
    assert _assign(api, d, world.emp_it, **ok).status_code == 409


def test_portal_account_gets_no_internal_roles(api, world):
    world.emp_it.account_type = AccountType.PORTAL
    world.emp_it.save(update_fields=["account_type"])
    res = _assign(api, world.sa, world.emp_it, role="observer", scope_type="organization")
    assert res.status_code in (400, 404)


def test_list_and_remove_with_audit_and_cache_reset(api, world):
    res = _assign(
        api,
        world.sa,
        world.head_it,
        role="department_head",
        scope_type="department",
        scope_id=str(world.acc.pk),
    )
    aid = res.data["id"]
    assert _ctx(world.head_it).managed >= {world.acc.pk}
    listing = api(world.sa).get(f"/api/v1/users/{world.head_it.pk}/assignments/")
    assert [a["id"] for a in listing.data] == [aid]
    assert (
        api(world.head_it).get(f"/api/v1/users/{world.head_it.pk}/assignments/").status_code == 200
    )  # свои видны
    assert api(world.emp_it).get(f"/api/v1/users/{world.head_it.pk}/assignments/").status_code == 403
    assert (
        api(world.head_it).delete(f"/api/v1/users/{world.head_it.pk}/assignments/{aid}/").status_code == 403
    )
    assert api(world.sa).delete(f"/api/v1/users/{world.head_it.pk}/assignments/{aid}/").status_code == 204
    assert _ctx(world.head_it).managed == frozenset([world.it.pk])
    assert api(world.sa).delete(f"/api/v1/users/{world.head_it.pk}/assignments/{aid}/").status_code == 404
    actions = set(AuditLog.objects.filter(target_user=world.head_it).values_list("action", flat=True))
    assert {"user.assignment_added", "user.assignment_removed"} <= actions


def test_branch_assignment_opens_scoped_modules_only(api, world, places):
    """Право на филиал открывает модули с проверкой филиала и не открывает старые модули."""
    user = world.emp_it
    client = api(user)
    assert client.get("/api/v1/persons/").status_code == 403
    for role in ("education_manager", "director"):
        res = _assign(api, world.sa, user, role=role, scope_type="branch", scope_id=str(places["a"].pk))
        assert res.status_code == 201, res.data
    assert client.get("/api/v1/persons/").status_code == 200
    ctx = _ctx(user)
    assert ctx.has_perm_anywhere("users.manage") and not ctx.has_perm("users.manage")
    # роль директора на один филиал не даёт организационных прав
    for url in ("/api/v1/audit/", "/api/v1/checkpoints/"):
        assert client.get(url).status_code == 403, url
    assert client.post("/api/v1/departments/", {"name": "X", "code": "x"}, format="json").status_code == 403
    me = client.get("/api/v1/auth/me/").json()
    assert "platform.identity.view" in me["scoped_permissions"]
    assert "users.manage" not in me["permissions"]
    assert not set(me["scoped_permissions"]) & set(me["permissions"])


def test_scoped_permissions_are_empty_without_branch_roles(api, world):
    for who in (world.sa, world.director, world.head_it, world.emp_it):
        assert api(who).get("/api/v1/auth/me/").json()["scoped_permissions"] == []
