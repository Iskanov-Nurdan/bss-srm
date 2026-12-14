import pathlib
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit import services as audit
from apps.audit.actions import ACTIONS, OBJECT_TYPES, object_type_for
from apps.documents.models import CategoryAccess
from tests.helpers import client_for, make_user, new_task, pdf_file, upload_document

A = "/api/v1/audit/"


def up(client, cat, title):
    r = upload_document(client, None, category=cat, title=title)
    assert r.status_code == 201
    return r.json()


@pytest.mark.django_db
def test_audit_list_filters_and_access(world, api, django_assert_max_num_queries):
    d = up(api(world.head_it), world.cat_it, "Документ")
    api(world.emp_it).get(f"/api/v1/documents/{d['id']}/download/").streaming_content
    c = api(world.director)
    c.get(A)
    with django_assert_max_num_queries(8):
        r = c.get(A)
    assert r.status_code == 200 and r.json()["count"] >= 1 and "is_masked" in r.json()["results"][0]
    assert c.get(f"{A}?action=document.*").json()["count"] >= 1
    assert all(x["action"].startswith("document.") for x in c.get(f"{A}?action=document.*").json()["results"])
    assert c.get(f"{A}?object_type=document&object_id={d['id']}").json()["count"] == 2
    assert c.get(f"{A}?actor={world.head_it.pk}").json()["count"] >= 1
    assert c.get(f"{A}?search=head.it").json()["count"] >= 1
    assert c.get(f"{A}?ordering=created_at").status_code == 200
    # без audit.view
    assert api(world.emp_it).get(A).status_code == 403
    assert api(world.head_it).get(A).status_code == 403
    assert client_for().get(A).status_code == 401
    for m in ("post", "put", "patch", "delete"):
        assert getattr(c, m)(A, {}, format="json").status_code == 405


@pytest.mark.django_db
def test_audit_slices(world, api):
    d = up(api(world.head_it), world.cat_it, "Документ")
    # история документа: manage - да; download - 403; невидимый - 404
    assert api(world.head_it).get(f"{A}?object_type=document&object_id={d['id']}").status_code == 200
    assert api(world.emp_it).get(f"{A}?object_type=document&object_id={d['id']}").status_code == 403
    pay = up(api(world.head_acc), world.cat_payroll, "Зарплата")
    assert api(world.emp_it).get(f"{A}?object_type=document&object_id={pay['id']}").status_code == 404
    assert api(world.emp_it).get(f"{A}?object_type=document&object_id=not-a-uuid").status_code == 404
    # история прав: roles.manage - да (но без audit.view у sa есть audit.view; проверим роль без него)
    from apps.accounts.models import Permission, Role
    from apps.accounts.scopes import bump_generation

    Role.objects.get(code="director").permissions.remove(Permission.objects.get(codename="audit.view"))
    Role.objects.get(code="director").permissions.add(Permission.objects.get(codename="roles.manage"))
    bump_generation()
    c = api(world.director)
    assert c.get(f"{A}?target_user={world.emp_it.pk}").status_code == 200
    assert c.get(A).status_code == 403
    Role.objects.get(code="director").permissions.remove(Permission.objects.get(codename="roles.manage"))
    bump_generation()
    # users.manage + ранг: director не может смотреть историю super_admin
    assert c.get(f"{A}?target_user={world.emp_it.pk}").status_code == 200
    assert c.get(f"{A}?target_user={world.sa.pk}").status_code == 403
    assert c.get(f"{A}?target_user={uuid.uuid4()}").status_code == 404
    assert api(world.emp_it).get(f"{A}?target_user={world.emp_acc.pk}").status_code == 403


@pytest.mark.django_db
def test_audit_masks_confidential_for_super_admin(world, api):
    d = up(api(world.head_acc), world.cat_payroll, "Секретная ведомость")
    api(world.head_acc).get(f"/api/v1/documents/{d['id']}/download/")
    sa = api(world.sa).get(f"{A}?object_type=document").json()
    assert sa["count"] >= 1
    for row in sa["results"]:
        assert (
            row["is_masked"] is True
            and row["object_repr"] == "Конфиденциальный документ"
            and row["changes"] == {}
        )
        assert "Секретная" not in str(row)
    dr = api(world.director).get(f"{A}?object_type=document").json()["results"]
    assert dr[0]["is_masked"] is False and dr[0]["object_repr"] == "Секретная ведомость"
    # super_admin с грантом видит
    CategoryAccess.objects.create(
        category=world.cat_payroll, user=world.sa, level="view", granted_by=world.sa
    )
    assert api(world.sa).get(f"{A}?object_type=document").json()["results"][0]["is_masked"] is False


@pytest.mark.django_db
def test_log_masks_passwords(world):
    row = audit.log(
        "user.created",
        None,
        world.sa,
        {"new_password": "x", "nested": {"current_password": "y"}, "ok": 1},
        object_type="user",
        object_id="1",
    )
    assert row.changes == {"new_password": "***", "nested": {"current_password": "***"}, "ok": 1}
    with pytest.raises(AssertionError):
        audit.log("unknown.action")


def test_every_audit_action_is_written_somewhere():
    root = pathlib.Path(__file__).resolve().parents[2]
    src = "\n".join(
        p.read_text(encoding="utf-8")
        for p in root.rglob("*.py")
        if "tests" not in p.parts and "migrations" not in p.parts and p.name != "actions.py"
    )
    missing = [a for a in ACTIONS if f'"{a}"' not in src and f"'{a}'" not in src]
    assert not missing, missing
    assert len(OBJECT_TYPES) == len(set(OBJECT_TYPES))
    assert {object_type_for(a) for a in ACTIONS} <= set(OBJECT_TYPES)


# ------------------------------------------------------------------ search
@pytest.mark.django_db
def test_search(world, api):
    t = new_task(world, world.head_it, world.it, world.emp_it, title="Сверка актов")
    up(api(world.head_it), world.cat_it, "Акт сверки")
    pay = up(api(world.head_acc), world.cat_payroll, "Акт зарплаты")
    c = api(world.emp_it)
    d = c.get("/api/v1/search/?q=акт").json()
    assert d["tasks"]["total"] == 1 and d["documents"]["total"] == 1 and d["users"] is not None
    assert d["tasks"]["items"][0]["id"] == str(t.pk)
    assert pay["id"] not in str(d)
    assert c.get(f"/api/v1/search/?q=T-{t.number}").json()["tasks"]["total"] == 1
    assert c.get("/api/v1/search/?q=emp.it2").json()["users"]["total"] == 1
    assert c.get("/api/v1/search/?q=a").status_code == 400
    assert c.get("/api/v1/search/?q=акт&limit=1").json()["documents"]["items"][0]["title"] == "Акт сверки"
    assert api(world.director).get("/api/v1/search/?q=акт").json()["documents"]["total"] == 2
    assert api(world.emp_acc).get("/api/v1/search/?q=Сверка").json()["tasks"]["total"] == 0
    from apps.accounts.models import Permission, Role
    from apps.accounts.scopes import bump_generation

    Role.objects.get(code="employee").permissions.remove(Permission.objects.get(codename="users.view"))
    bump_generation()
    assert api(world.emp_it).get("/api/v1/search/?q=акт").json()["users"] is None


# ------------------------------------------------------------------ common
@pytest.mark.django_db
def test_health_schema_docs(anon, world):
    r = anon.get("/api/v1/health/")
    assert r.status_code == 200 and r.json() == {
        "status": "ok",
        "db": "ok",
        "redis": "ok",
        "outbox": "ok",
        "outbox_stuck": 0,
    }
    r = anon.get("/api/schema/")
    assert r.status_code == 200
    assert anon.get("/api/docs/").status_code == 200


@pytest.mark.django_db
def test_health_degraded_when_redis_down(anon, monkeypatch):
    from apps.common import views

    class Boom:
        def ping(self):
            raise ConnectionError("down")

    monkeypatch.setattr(views, "redis_client", lambda: Boom())
    r = anon.get("/api/v1/health/")
    assert r.status_code == 503 and r.json()["status"] == "degraded" and r.json()["redis"] == "error"
    assert "error" not in r.json() and "down" not in r.text


@pytest.mark.django_db
def test_error_formats(world, api):
    c = api(world.emp_it)
    r = c.delete("/api/v1/auth/me/")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
    r = c.get("/api/v1/nope/")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = c.get(f"/api/v1/tasks/{uuid.uuid4()}/")
    assert r.status_code == 404 and r.json()["error"]["details"] == {}
    r = c.post(
        "/api/v1/tasks/",
        data="{bad json",
        content_type="application/json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )
    assert r.status_code == 400 and r.json()["error"]["code"] == "validation_error"


@pytest.mark.django_db
def test_nested_validation_paths_flat(world, api):
    c = api(world.head_it)
    d = up(c, world.cat_it, "Док")
    r = c.put(
        f"/api/v1/documents/{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_it.pk), "level": "view"}, {"user_id": "bad", "level": "zz"}]},
        format="json",
    )
    assert r.status_code == 400
    det = r.json()["error"]["details"]
    assert (
        "grants.1.user_id" in det
        and "grants.1.level" in det
        and all(isinstance(v, list) for v in det.values())
    )


@pytest.mark.django_db
def test_500_is_json_without_traceback(world, monkeypatch):
    from apps.tasks import views

    def boom(*a, **k):
        raise RuntimeError("secret internals")

    monkeypatch.setattr(views.selectors, "annotate_list", boom)
    c = client_for(world.director)
    c.raise_request_exception = False
    r = c.get("/api/v1/tasks/")
    assert r.status_code == 500 and r.json()["error"]["code"] == "server_error"
    assert "secret" not in r.content.decode()


@pytest.mark.django_db
def test_throttle_user_429(world, settings):
    settings.THROTTLE_RATES = {**settings.THROTTLE_RATES, "user": (2, 60)}
    c = client_for(world.emp_it)
    assert c.get("/api/v1/auth/me/").status_code == 200
    assert c.get("/api/v1/auth/me/").status_code == 200
    r = c.get("/api/v1/auth/me/")
    assert r.status_code == 429 and r.json()["error"]["details"]["retry_after"] >= 1 and r["Retry-After"]


@pytest.mark.django_db
def test_soft_delete_models(world):
    from apps.tasks.models import Task

    t = new_task(world, world.head_it, world.it)
    t.soft_delete(world.head_it)
    assert not Task.objects.filter(pk=t.pk).exists() and Task.all_objects.filter(pk=t.pk).exists()
    assert Task.all_objects.get(pk=t.pk).deleted_by == world.head_it


@pytest.mark.django_db
def test_acl_cache_fallback_without_redis(world, monkeypatch):
    from django.core import cache as cache_mod

    from apps.accounts import scopes

    def boom(*a, **k):
        raise ConnectionError("redis down")

    monkeypatch.setattr(scopes.cache, "get", boom)
    monkeypatch.setattr(scopes.cache, "set", boom)
    u = type(world.head_it).objects.get(pk=world.head_it.pk)
    ctx = scopes.get_access_context(u)
    assert world.it.pk in ctx.managed and "tasks.manage" in ctx.permissions
    _ = cache_mod


# ------------------------------------------------------------------ files
@pytest.mark.django_db
def test_file_validation_unit(settings):
    import io
    import zipfile

    from apps.common.exceptions import ApiError
    from apps.common.files import PREVIEWABLE_MIME, validate_upload
    from tests.helpers import make_docx_bytes

    info = validate_upload(SimpleUploadedFile("a.docx", make_docx_bytes()))
    assert info.mime.endswith("wordprocessingml.document")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("random.txt", "x")
    with pytest.raises(ApiError) as e:
        validate_upload(SimpleUploadedFile("a.docx", buf.getvalue()))
    assert e.value.status_code == 415
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        for i in range(2001):
            z.writestr(f"f{i}", "")
    with pytest.raises(ApiError):
        validate_upload(SimpleUploadedFile("b.docx", bomb.getvalue()))
    with pytest.raises(ApiError):
        validate_upload(SimpleUploadedFile("evil.pdf", b"MZ" + b"\0" * 40))
    assert "application/pdf" in PREVIEWABLE_MIME and "text/html" not in PREVIEWABLE_MIME
    assert validate_upload(pdf_file()).sha256
    _ = make_user
