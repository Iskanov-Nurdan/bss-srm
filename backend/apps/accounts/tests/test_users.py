import io
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.catalog import DEFAULT_MATRIX, PERMISSION_CODES, PERMISSIONS, ROLES
from apps.accounts.models import Permission, Role, User
from apps.audit.models import AuditLog
from tests.helpers import PASSWORD, client_for, make_user, png_bytes

U = "/api/v1/users/"


def body(world, **kw):
    d = {
        "email": "new@corp.kg",
        "first_name": "Нурлан",
        "last_name": "Асанов",
        "position": "Юрист",
        "department_id": str(world.legal.pk),
        "role": "employee",
        "password": "Temp-pass-12345",
    }
    d.update(kw)
    return d


@pytest.mark.django_db
def test_catalog_matches_db(world):
    assert {p.codename for p in Permission.objects.all()} == set(PERMISSION_CODES)
    assert len(PERMISSION_CODES) == len(set(PERMISSION_CODES)) == len(PERMISSIONS)
    assert {r.code: r.rank for r in Role.objects.all()} == {c: rk for c, _, _, rk in ROLES}
    for role in Role.objects.all():
        assert {p.codename for p in role.permissions.all()} == {
            c for c, roles in DEFAULT_MATRIX.items() if role.code in roles
        }


@pytest.mark.django_db
def test_sync_does_not_overwrite_configured_matrix(world):
    from apps.accounts.catalog_sync import sync_catalog

    r = Role.objects.get(code="employee")
    r.permissions.clear()
    sync_catalog(Role, Permission)
    assert r.permissions.count() == 0


@pytest.mark.django_db
def test_roles_endpoints(world, api):
    r = api(world.emp_it).get("/api/v1/roles/")
    assert (
        r.status_code == 200
        and len(r.json()["roles"]) == len(ROLES)
        and len(r.json()["permissions"]) == len(PERMISSIONS)
    )
    assert api(world.sa).put(
        "/api/v1/roles/employee/permissions/", {"permissions": ["users.view"]}, format="json"
    ).json()["permissions"] == ["users.view"]
    assert (
        api(world.director)
        .put("/api/v1/roles/employee/permissions/", {"permissions": []}, format="json")
        .status_code
        == 403
    )
    assert (
        api(world.sa)
        .put("/api/v1/roles/employee/permissions/", {"permissions": ["bad.code"]}, format="json")
        .status_code
        == 400
    )
    assert (
        api(world.sa)
        .put("/api/v1/roles/super_admin/permissions/", {"permissions": ["users.view"]}, format="json")
        .status_code
        == 400
    )
    assert (
        api(world.sa).put("/api/v1/roles/nope/permissions/", {"permissions": []}, format="json").status_code
        == 404
    )
    assert AuditLog.objects.filter(action="role.permissions_changed").count() == 1
    # кэш прав сброшен: employee больше не может создавать задачи
    assert (
        api(world.emp_it)
        .post(
            "/api/v1/tasks/",
            {"title": "x", "department_id": str(world.it.pk)},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        .status_code
        == 403
    )


@pytest.mark.django_db
def test_users_list_lookup_detail(world, api, django_assert_max_num_queries):
    c = api(world.emp_it)
    c.get(U)
    with django_assert_max_num_queries(7):
        r = c.get(U)
    assert r.json()["count"] == 11 and r.json()["results"][0]["role"]["code"]
    assert [u["id"] for u in c.get(f"{U}?department={world.acc.pk}&role=employee").json()["results"]] == [
        str(world.emp_acc.pk)
    ]
    assert c.get(f"{U}?search=emp.legal").json()["count"] == 1
    world.emp_legal.is_active = False
    world.emp_legal.save()
    assert c.get(f"{U}?search=emp.legal").json()["count"] == 0
    assert c.get(f"{U}?search=emp.legal&is_active=all").json()["count"] == 1
    # lookup
    assert c.get(f"{U}lookup/").status_code == 400
    assert c.get(f"{U}lookup/?search=e").status_code == 400
    r = c.get(f"{U}lookup/?department={world.it.pk}")
    assert r.status_code == 200 and {u["id"] for u in r.json()} == {
        str(world.emp_it.pk),
        str(world.emp_it2.pk),
        str(world.head_it.pk),
    }
    assert [u["id"] for u in c.get(f"{U}lookup/?ids={world.emp_acc.pk}").json()] == [str(world.emp_acc.pk)]
    assert c.get(f"{U}lookup/?search=emp.legal").json() == []  # неактивный не выдаётся
    with django_assert_max_num_queries(4):
        c.get(f"{U}lookup/?department={world.it.pk}")
    # detail + чувствительные поля
    world.emp_it2.profile.phone = "+996555"
    world.emp_it2.profile.save()
    d = c.get(f"{U}{world.emp_it2.pk}/").json()
    assert d["phone"] is None and d["can_edit"] is False
    assert api(world.head_it).get(f"{U}{world.emp_it2.pk}/").json()["phone"] == "+996555"
    assert api(world.emp_it2).get(f"{U}{world.emp_it2.pk}/").json()["phone"] == "+996555"
    assert c.get(f"{U}{uuid.uuid4()}/").status_code == 404
    # без users.view
    from apps.accounts.models import Role as R

    R.objects.get(code="employee").permissions.remove(Permission.objects.get(codename="users.view"))
    from apps.accounts.scopes import bump_generation

    bump_generation()
    assert api(world.emp_it).get(U).status_code == 403
    assert api(world.emp_it).get(f"{U}lookup/?department={world.it.pk}").status_code == 200


@pytest.mark.django_db
def test_create_user_rules(world, api):
    d = api(world.director)
    r = d.post(U, body(world), format="json")
    assert (
        r.status_code == 201
        and r.json()["role"]["code"] == "employee"
        and r.json()["department"]["code"] == "legal"
    )
    assert User.objects.get(email="new@corp.kg").must_change_password is True
    assert d.post(U, body(world), format="json").status_code == 409
    assert d.post(U, body(world, email="NEW@corp.kg"), format="json").status_code == 409
    for role in ("department_head", "deputy_director", "director", "super_admin"):
        assert d.post(U, body(world, email=f"{role}@corp.kg", role=role), format="json").status_code == 403, (
            role
        )
    assert (
        d.post(
            U, body(world, email="o@corp.kg", role="observer", department_id=None), format="json"
        ).status_code
        == 201
    )
    assert (
        d.post(
            U, body(world, email="s@corp.kg", supervised_department_ids=[str(world.it.pk)]), format="json"
        ).status_code
        == 403
    )
    assert d.post(U, body(world, email="w@corp.kg", password="123"), format="json").status_code == 400
    assert d.post(U, body(world, email="x@corp.kg", role="zzz"), format="json").status_code == 400
    assert api(world.emp_it).post(U, body(world, email="e@corp.kg"), format="json").status_code == 403
    sa = api(world.sa)
    r = sa.post(U, body(world, email="h@corp.kg", role="department_head"), format="json")
    assert r.status_code == 201
    r = sa.post(
        U,
        body(
            world,
            email="dp@corp.kg",
            role="deputy_director",
            department_id=None,
            supervised_department_ids=[str(world.it.pk)],
        ),
        format="json",
    )
    assert r.status_code == 201 and len(r.json()["supervised_departments"]) == 1
    assert AuditLog.objects.filter(action="user.created").count() >= 3


@pytest.mark.django_db
def test_rank_protection(world, api):
    d = api(world.director)
    other_dir = make_user("dir2@corp.kg", "director")
    for target in (world.sa, other_dir):
        assert d.patch(f"{U}{target.pk}/", {"email": "hacked@corp.kg"}, format="json").status_code == 403
        assert (
            d.post(
                f"{U}{target.pk}/reset-password/", {"new_password": "Temp-pass-456!"}, format="json"
            ).status_code
            == 403
        )
        assert d.post(f"{U}{target.pk}/set-active/", {"is_active": False}, format="json").status_code == 403
        assert (
            d.post(
                f"{U}{target.pk}/avatar/",
                {"file": SimpleUploadedFile("a.png", png_bytes())},
                format="multipart",
            ).status_code
            == 403
        )
        assert d.delete(f"{U}{target.pk}/avatar/").status_code == 403
        assert d.get(f"{U}{target.pk}/").json()["can_edit"] is False
    assert d.patch(f"{U}{world.emp_it.pk}/", {"position": "Старший"}, format="json").status_code == 200
    # super_admin может над super_admin и director
    assert api(world.sa).patch(f"{U}{other_dir.pk}/", {"position": "x"}, format="json").status_code == 200
    # head с выданным users.manage не трогает чужой отдел
    Role.objects.get(code="department_head").permissions.add(Permission.objects.get(codename="users.manage"))
    from apps.accounts.scopes import bump_generation

    bump_generation()
    h = api(world.head_it)
    assert h.patch(f"{U}{world.emp_it.pk}/", {"position": "z"}, format="json").status_code == 200
    assert h.patch(f"{U}{world.emp_acc.pk}/", {"position": "z"}, format="json").status_code == 403
    assert (
        h.patch(f"{U}{world.head_acc.pk}/", {"position": "z"}, format="json").status_code == 403
    )  # равный ранг
    assert h.patch(f"{U}{world.director.pk}/", {"position": "z"}, format="json").status_code == 403


@pytest.mark.django_db
def test_patch_user_validation_and_head_clear(world, api):
    d = api(world.director)
    assert d.patch(f"{U}{world.emp_it.pk}/", {"email": "fresh@corp.kg"}, format="json").status_code == 200
    assert d.patch(f"{U}{world.emp_it.pk}/", {"email": "head.it@corp.kg"}, format="json").status_code == 409
    assert d.patch(f"{U}{world.emp_it.pk}/", {"email": "bad"}, format="json").status_code == 400
    assert (
        d.patch(f"{U}{world.emp_it.pk}/", {"department_id": str(uuid.uuid4())}, format="json").status_code
        == 400
    )
    r = d.patch(f"{U}{world.head_it.pk}/", {"department_id": str(world.acc.pk)}, format="json")
    assert r.status_code == 200 and r.json()["warnings"] == ["department_head_cleared"]
    world.it.refresh_from_db()
    assert world.it.head_id is None
    assert (
        api(world.emp_it).patch(f"{U}{world.emp_it.pk}/", {"position": "x"}, format="json").status_code == 403
    )


@pytest.mark.django_db
def test_set_active_flow(world, api):
    d = api(world.director)
    r = d.post(
        f"{U}{world.head_it.pk}/set-active/", {"is_active": False, "reason": "Увольнение"}, format="json"
    )
    assert (
        r.status_code == 200
        and r.json()["is_active"] is False
        and r.json()["warnings"] == ["department_head_cleared"]
    )
    assert r.json()["open_tasks_count"] == 0
    # токены отозваны, access отвергается
    assert client_for(world.head_it).get("/api/v1/auth/me/").json()["error"]["code"] == "account_disabled"
    assert (
        d.post(f"{U}{world.head_it.pk}/set-active/", {"is_active": False}, format="json").status_code == 200
    )  # повтор
    assert (
        d.post(f"{U}{world.head_it.pk}/set-active/", {"is_active": True}, format="json").json()["is_active"]
        is True
    )
    assert (
        d.post(f"{U}{world.director.pk}/set-active/", {"is_active": False}, format="json").status_code == 403
    )
    assert (
        api(world.sa).post(f"{U}{world.sa.pk}/set-active/", {"is_active": False}, format="json").status_code
        == 409
    )
    sa2 = make_user("sa2@corp.kg", "super_admin")
    assert (
        api(world.sa).post(f"{U}{sa2.pk}/set-active/", {"is_active": False}, format="json").status_code == 200
    )
    assert api(world.sa).post(f"{U}{world.emp_it.pk}/set-active/", {}, format="json").status_code == 400
    assert AuditLog.objects.filter(action__in=["user.deactivated", "user.activated"]).count() == 3


@pytest.mark.django_db
def test_reset_password_and_access(world, api):
    d = api(world.director)
    assert (
        d.post(f"{U}{world.emp_it.pk}/reset-password/", {"new_password": "123"}, format="json").status_code
        == 400
    )
    assert (
        d.post(
            f"{U}{world.emp_it.pk}/reset-password/", {"new_password": "Temp-pass-456!"}, format="json"
        ).status_code
        == 204
    )
    world.emp_it.refresh_from_db()
    assert world.emp_it.must_change_password and world.emp_it.check_password("Temp-pass-456!")
    assert AuditLog.objects.filter(action="auth.password_reset_by_admin", target_user=world.emp_it).exists()
    # PUT access
    sa = api(world.sa)
    assert (
        d.put(f"{U}{world.emp_it.pk}/access/", {"role": "observer"}, format="json").status_code == 403
    )  # нет roles.manage
    r = sa.put(
        f"{U}{world.emp_it.pk}/access/",
        {"role": "deputy_director", "supervised_department_ids": [str(world.it.pk), str(world.acc.pk)]},
        format="json",
    )
    assert (
        r.status_code == 200
        and r.json()["role"]["code"] == "deputy_director"
        and len(r.json()["supervised_departments"]) == 2
    )
    assert (
        AuditLog.objects.filter(
            action__in=["user.role_changed", "user.scope_changed"], target_user=world.emp_it
        ).count()
        == 2
    )
    me = client_for(User.objects.get(pk=world.emp_it.pk)).get("/api/v1/auth/me/").json()
    assert len(me["managed_department_ids"]) == 2
    assert sa.put(f"{U}{world.emp_it.pk}/access/", {"role": "bad"}, format="json").status_code == 400
    # смена роли head -> снимает head
    r = sa.put(f"{U}{world.head_it.pk}/access/", {"role": "employee"}, format="json")
    assert r.json()["warnings"] == ["department_head_cleared"]
    # последний super_admin
    assert sa.put(f"{U}{world.sa.pk}/access/", {"role": "director"}, format="json").status_code == 409
    # роль не ниже собственной - нельзя (роль roles.manage выдадим директору)
    Role.objects.get(code="director").permissions.add(Permission.objects.get(codename="roles.manage"))
    from apps.accounts.scopes import bump_generation

    bump_generation()
    assert d.put(f"{U}{world.emp_acc.pk}/access/", {"role": "director"}, format="json").status_code == 403
    assert (
        d.put(f"{U}{world.emp_acc.pk}/access/", {"role": "department_head"}, format="json").status_code == 200
    )
    assert d.put(f"{U}{world.sa.pk}/access/", {"role": "employee"}, format="json").status_code == 403


@pytest.mark.django_db
def test_avatar_flow(world, api, anon):
    c = api(world.emp_it)
    big = Image.new("RGB", (800, 300), (1, 2, 3))
    buf = io.BytesIO()
    big.save(buf, "JPEG")
    r = c.post(
        f"{U}{world.emp_it.pk}/avatar/",
        {"file": SimpleUploadedFile("a.jpg", buf.getvalue())},
        format="multipart",
    )
    assert r.status_code == 200 and "?v=" in r.json()["avatar_url"]
    g = anon.get(f"{U}{world.emp_it.pk}/avatar/")
    assert (
        g.status_code == 200
        and g["Content-Type"] == "image/webp"
        and g["X-Content-Type-Options"] == "nosniff"
    )
    img = Image.open(io.BytesIO(g.content))
    assert img.size == (512, 512) and img.format == "WEBP"
    assert "avatar" in client_for(world.head_it).get(f"{U}{world.emp_it.pk}/").json()["avatar_url"]
    assert (
        c.post(
            f"{U}{world.emp_it2.pk}/avatar/",
            {"file": SimpleUploadedFile("a.png", png_bytes())},
            format="multipart",
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"{U}{world.emp_it.pk}/avatar/",
            {"file": SimpleUploadedFile("a.gif", b"GIF89a")},
            format="multipart",
        ).status_code
        == 415
    )
    assert (
        c.post(
            f"{U}{world.emp_it.pk}/avatar/",
            {"file": SimpleUploadedFile("a.pdf", b"%PDF-1.4")},
            format="multipart",
        ).status_code
        == 415
    )
    assert (
        api(world.head_it)
        .post(
            f"{U}{world.emp_it.pk}/avatar/",
            {"file": SimpleUploadedFile("a.png", png_bytes())},
            format="multipart",
        )
        .status_code
        == 403
    )
    assert c.delete(f"{U}{world.emp_it.pk}/avatar/").status_code == 204
    assert anon.get(f"{U}{world.emp_it.pk}/avatar/").status_code == 404


@pytest.mark.django_db
def test_avatar_throttle_anon(world, anon, settings):
    settings.THROTTLE_RATES = {**settings.THROTTLE_RATES, "avatar": (1, 60)}
    anon.get(f"{U}{world.emp_it.pk}/avatar/")
    assert anon.get(f"{U}{world.emp_it.pk}/avatar/").status_code == 429


@pytest.mark.django_db
def test_stats_and_activity_access(world, api):
    from tests.helpers import new_task

    t = new_task(world, world.head_it, world.it, world.emp_it, requires_review=False)
    api(world.emp_it).post(f"/api/v1/tasks/{t.pk}/transition/", {"action": "start"}, format="json")
    api(world.emp_it).post(f"/api/v1/tasks/{t.pk}/transition/", {"action": "complete"}, format="json")
    url = f"{U}{world.emp_it.pk}/stats/"
    r = api(world.emp_it).get(url)
    assert r.status_code == 200
    d = r.json()
    assert (
        d["completed_count"] == 1 and d["on_time_rate"] == 1.0 and d["by_priority_completed"]["medium"] == 1
    )
    assert d["trend"] and d["user"]["id"] == str(world.emp_it.pk) and d["avg_completion_hours"] is not None
    assert api(world.head_it).get(url).status_code == 200
    assert api(world.director).get(url).status_code == 200
    assert api(world.head_acc).get(url).status_code == 403
    assert api(world.emp_it2).get(url).status_code == 403
    assert (
        api(world.emp_it)
        .get(f"{U}{world.emp_it.pk}/stats/?date_from=2026-02-01&date_to=2026-01-01")
        .status_code
        == 400
    )
    a = api(world.emp_it).get(f"{U}{world.emp_it.pk}/activity/")
    assert (
        a.status_code == 200
        and a.json()["count"] >= 2
        and a.json()["results"][0]["task"]["number"] == t.number
    )
    assert api(world.emp_it2).get(f"{U}{world.emp_it.pk}/activity/").status_code == 403
    _ = PASSWORD
