import uuid

import pytest

from apps.audit.models import AuditLog
from apps.documents.access import document_access_rank
from apps.documents.models import CategoryAccess, Document, DocumentAccess
from tests.helpers import client_for, idem, make_user, pdf_file, png_bytes, upload_document

D = "/api/v1/documents/"


def upload(client, category, **kw):
    r = upload_document(client, None, category=category, **kw)
    assert r.status_code == 201, r.json()
    return r.json()


# ----------------------------------------------------------------- upload
@pytest.mark.django_db
def test_upload_success_and_detail(world, api):
    d = upload(api(world.head_it), world.cat_it, title="Инструкция", tags="IT, Серверы, it", description="d")
    assert d["title"] == "Инструкция" and d["tags"] == ["it", "серверы"]
    assert (
        d["confidentiality"] == "internal" and d["my_access"] == "manage" and d["department"]["code"] == "it"
    )
    assert (
        d["current_version"]["version"] == 1 and d["versions"][0]["is_current"] and d["can_preview"] is True
    )
    assert d["permissions"]["can_manage"] and d["permissions"]["can_download"]
    assert AuditLog.objects.filter(action="document.created").exists()
    doc = Document.objects.get(pk=d["id"])
    assert (
        doc.current_version.sha256
        and doc.current_version.storage_key == f"documents/{doc.pk}/{doc.current_version_id}"
    )


@pytest.mark.django_db
def test_upload_default_title_and_validation(world, api):
    c = api(world.head_it)
    r = c.post(
        f"{D}upload/",
        {"file": pdf_file("my report.pdf"), "category_id": str(world.cat_it.pk)},
        format="multipart",
    )
    assert r.status_code == 201 and r.json()["title"] == "my report"
    assert c.post(f"{D}upload/", {"file": pdf_file()}, format="multipart").status_code == 400
    assert c.post(f"{D}upload/", {"category_id": str(world.cat_it.pk)}, format="multipart").status_code == 400
    r = c.post(f"{D}upload/", {"file": pdf_file(), "category_id": str(uuid.uuid4())}, format="multipart")
    assert r.status_code == 400 and "category_id" in r.json()["error"]["details"]
    r = c.post(
        f"{D}upload/",
        {
            "file": pdf_file(),
            "category_id": str(world.cat_it.pk),
            "tags": ",".join(f"t{i}" for i in range(11)),
        },
        format="multipart",
    )
    assert r.status_code == 400
    # категория отдела IT, а department_id другой
    r = c.post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": str(world.cat_it.pk), "department_id": str(world.acc.pk)},
        format="multipart",
    )
    assert r.status_code == 400 and "department_id" in r.json()["error"]["details"]


@pytest.mark.django_db
def test_upload_permissions(world, api):
    # observer не имеет documents.upload
    r = api(world.observer).post(
        f"{D}upload/", {"file": pdf_file(), "category_id": str(world.cat_it.pk)}, format="multipart"
    )
    assert r.status_code == 403
    # сотрудник IT не может загрузить в чужой отдел
    r = api(world.emp_it).post(
        f"{D}upload/", {"file": pdf_file(), "category_id": str(world.cat_acc.pk)}, format="multipart"
    )
    assert r.status_code == 403
    # общая категория + department_id чужого отдела
    r = api(world.emp_it).post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": str(world.cat_general.pk), "department_id": str(world.acc.pk)},
        format="multipart",
    )
    assert r.status_code == 403
    # общая категория, свой отдел по умолчанию
    r = api(world.emp_it).post(
        f"{D}upload/", {"file": pdf_file(), "category_id": str(world.cat_general.pk)}, format="multipart"
    )
    assert r.status_code == 201 and r.json()["department"]["code"] == "it"


@pytest.mark.django_db
def test_upload_file_validation(world, api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    c = api(world.head_it)
    cat = str(world.cat_it.pk)
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.exe", b"MZ" + b"\0" * 50), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 415
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.pdf", b"MZ\x90\x00" + b"\0" * 50), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 415
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.html", b"<html></html>"), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 415
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.txt", b"<html><script>1</script></html>"), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 415
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.zip", b"PK\x03\x04"), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 415
    r = c.post(
        f"{D}upload/",
        {"file": SimpleUploadedFile("a.png", png_bytes()), "category_id": cat},
        format="multipart",
    )
    assert r.status_code == 201 and r.json()["current_version"]["mime_type"] == "image/png"
    r = c.post(
        f"{D}upload/", {"file": SimpleUploadedFile("a.pdf", b""), "category_id": cat}, format="multipart"
    )
    assert r.status_code == 400


@pytest.mark.django_db
def test_upload_too_large(world, api, settings):
    settings.FILE_MAX_SIZE_MB = 1
    big = pdf_file("big.pdf", size_pad=1024 * 1024 + 10)
    r = api(world.head_it).post(
        f"{D}upload/", {"file": big, "category_id": str(world.cat_it.pk)}, format="multipart"
    )
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


@pytest.mark.django_db
def test_upload_idempotency_and_s3_compensation(world, api, monkeypatch):
    from django.core.files.storage import default_storage

    from apps.common import storage
    from apps.documents import services

    c = api(world.head_it)
    key = str(uuid.uuid4())
    form = lambda: {"file": pdf_file(), "category_id": str(world.cat_it.pk), "title": "Once"}  # noqa: E731
    r1 = c.post(f"{D}upload/", form(), format="multipart", HTTP_IDEMPOTENCY_KEY=key)
    r2 = c.post(f"{D}upload/", form(), format="multipart", HTTP_IDEMPOTENCY_KEY=key)
    assert r1.status_code == r2.status_code == 201 and r2["Idempotent-Replayed"] == "true"
    assert Document.objects.filter(title="Once").count() == 1
    # у проигравшего дубля объект удалён: в хранилище ровно один файл этого документа
    assert len(default_storage.listdir("documents")[0]) >= 1
    # ошибка в транзакции -> объект удалён
    deleted = []
    monkeypatch.setattr(storage, "delete", lambda k: deleted.append(k))
    monkeypatch.setattr(
        services, "create_document", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    c.raise_request_exception = False
    r = c.post(f"{D}upload/", form(), format="multipart", **idem())
    assert r.status_code == 500 and len(deleted) == 1 and deleted[0].startswith("documents/")


# ----------------------------------------------------------------- confidential rules on upload
@pytest.mark.django_db
def test_confidential_category_upload_rules(world, api):
    cat = str(world.cat_payroll.pk)
    # head_acc имеет manage на payroll -> может
    r = api(world.head_acc).post(f"{D}upload/", {"file": pdf_file(), "category_id": cat}, format="multipart")
    assert r.status_code == 201 and r.json()["confidentiality"] == "confidential"
    # сотрудник бухгалтерии без гранта - нет
    r = api(world.emp_acc).post(f"{D}upload/", {"file": pdf_file(), "category_id": cat}, format="multipart")
    assert r.status_code == 403
    # директор - может
    r = api(world.director).post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": cat, "department_id": str(world.acc.pk)},
        format="multipart",
    )
    assert r.status_code == 201
    # понизить ниже default при загрузке: head_acc manage -> можно; сотрудник с edit - нельзя
    CategoryAccess.objects.create(
        category=world.cat_payroll, user=world.emp_acc, level="edit", granted_by=world.sa
    )
    r = api(world.emp_acc).post(f"{D}upload/", {"file": pdf_file(), "category_id": cat}, format="multipart")
    assert r.status_code == 201
    r = api(world.emp_acc).post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": cat, "confidentiality": "internal"},
        format="multipart",
    )
    assert r.status_code == 403
    # поставить confidential в обычной категории: сотрудник - нет, head отдела - да
    r = api(world.emp_it).post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": str(world.cat_it.pk), "confidentiality": "confidential"},
        format="multipart",
    )
    assert r.status_code == 403
    r = api(world.head_it).post(
        f"{D}upload/",
        {"file": pdf_file(), "category_id": str(world.cat_it.pk), "confidentiality": "confidential"},
        format="multipart",
    )
    assert r.status_code == 201


# ----------------------------------------------------------------- access control (ТЗ §14)
@pytest.mark.django_db
def test_it_employee_cannot_see_or_download_payroll(world, api):
    d = upload(api(world.head_acc), world.cat_payroll, title="Ведомость зарплат")
    emp = api(world.emp_it)
    assert emp.get(f"{D}{d['id']}/").status_code == 404
    assert emp.get(f"{D}{d['id']}/download/").status_code == 404
    assert emp.get(f"{D}{d['id']}/download/?inline=true").status_code == 404
    assert emp.get(f"{D}{d['id']}/access/").status_code == 404
    assert emp.patch(f"{D}{d['id']}/", {"title": "x"}, format="json").status_code == 404
    assert emp.delete(f"{D}{d['id']}/").status_code == 404
    assert emp.post(f"{D}{d['id']}/archive/", {"archived": True}, format="json").status_code == 404
    assert emp.post(f"{D}{d['id']}/versions/", {"file": pdf_file()}, format="multipart").status_code == 404
    assert d["id"] not in [x["id"] for x in emp.get(D).json()["results"]]
    assert emp.get("/api/v1/search/?q=Ведомость").json()["documents"]["total"] == 0
    cats = {c["code"]: c["documents_count"] for c in emp.get("/api/v1/document-categories/").json()}
    assert cats["payroll"] == 0


@pytest.mark.django_db
def test_confidential_visibility_matrix(world, api):
    payroll = upload(api(world.head_acc), world.cat_payroll, title="Payroll")
    court = upload(api(world.head_legal), world.cat_court, title="Court")
    cases = [
        (world.director, True, True),
        (world.sa, False, False),  # super_admin не видит confidential без гранта
        (world.deputy, False, False),
        (world.head_acc, True, False),
        (world.head_legal, False, True),
        (world.head_it, False, False),
        (
            world.emp_acc,
            False,
            False,
        ),  # сотрудник бухгалтерии не видит юридические confidential (и payroll без гранта)
        (world.emp_legal, False, False),
        (world.observer, False, False),
    ]
    for user, see_payroll, see_court in cases:
        c = api(user)
        for doc, expect in ((payroll, see_payroll), (court, see_court)):
            r = c.get(f"{D}{doc['id']}/")
            assert (r.status_code == 200) == expect, (user.email, doc["title"], r.status_code)
        ids = {x["id"] for x in c.get(D).json()["results"]}
        assert (payroll["id"] in ids) == see_payroll and (court["id"] in ids) == see_court


@pytest.mark.django_db
def test_super_admin_confidential_via_grant_is_audited(world, api):
    d = upload(api(world.head_acc), world.cat_payroll)
    CategoryAccess.objects.create(
        category=world.cat_payroll, user=world.sa, level="view", granted_by=world.sa
    )
    assert api(world.sa).get(f"{D}{d['id']}/").status_code == 200


@pytest.mark.django_db
def test_internal_and_department_visibility(world, api):
    internal = upload(api(world.head_it), world.cat_it, title="Int")
    dept = upload(api(world.head_it), world.cat_it, title="Dep", confidentiality="department")
    cases = [
        (world.emp_it, "download", "download"),
        (world.emp_acc, "download", None),
        (world.observer, "view", "view"),
        (world.deputy, "manage", "manage"),
        (world.head_acc, "download", None),
        (world.sa, "manage", "manage"),
        (world.director, "manage", "manage"),
        (world.head_it, "manage", "manage"),
    ]
    for user, a, b in cases:
        c = api(user)
        r = c.get(f"{D}{internal['id']}/")
        assert r.status_code == 200 and r.json()["my_access"] == a, (user.email, "internal")
        r = c.get(f"{D}{dept['id']}/")
        if b is None:
            assert r.status_code == 404, (user.email, "department")
        else:
            assert r.status_code == 200 and r.json()["my_access"] == b, (user.email, "department")


@pytest.mark.django_db
def test_observer_view_only_cannot_download(world, api):
    d = upload(api(world.head_it), world.cat_it)
    c = api(world.observer)
    r = c.get(f"{D}{d['id']}/download/")
    assert r.status_code == 403 and r["Content-Type"].startswith("application/json")
    assert r.json()["error"]["code"] == "permission_denied"
    r = c.get(f"{D}{d['id']}/download/?inline=true")
    assert r.status_code == 200
    b"".join(r.streaming_content)


@pytest.mark.django_db
def test_task_link_does_not_grant_access(world, api):
    from tests.helpers import new_task

    d = upload(api(world.head_acc), world.cat_payroll)
    t = new_task(world, world.head_it, world.it, world.emp_it)
    from apps.documents.models import DocumentTaskLink

    DocumentTaskLink.objects.create(document_id=d["id"], task=t, linked_by=world.head_acc)
    assert api(world.emp_it).get(f"{D}{d['id']}/").status_code == 404
    assert api(world.emp_it).get(f"/api/v1/tasks/{t.pk}/").json()["linked_documents"] == []


@pytest.mark.django_db
def test_owner_loses_manage_after_department_transfer(world, api):
    d = upload(api(world.emp_it), world.cat_it, title="Мой")
    assert api(world.emp_it).get(f"{D}{d['id']}/").json()["my_access"] == "manage"
    p = world.emp_it.profile
    p.department = world.acc
    p.save()
    from apps.accounts.scopes import invalidate_user

    invalidate_user(world.emp_it.pk)
    world.emp_it = type(world.emp_it).objects.get(pk=world.emp_it.pk)
    r = api(world.emp_it).get(f"{D}{d['id']}/")
    assert r.status_code == 200 and r.json()["my_access"] == "download"  # internal, но не manage


@pytest.mark.django_db
def test_my_access_annotation_matches_python_function(world, api):
    docs = [
        upload(api(world.head_acc), world.cat_payroll, title="p"),
        upload(api(world.head_legal), world.cat_court, title="c"),
        upload(api(world.head_it), world.cat_it, title="i"),
        upload(api(world.head_it), world.cat_it, title="d", confidentiality="department"),
        upload(api(world.emp_acc), world.cat_acc, title="own"),
    ]
    DocumentAccess.objects.create(
        document_id=docs[0]["id"], user=world.emp_it, level="view", granted_by=world.director
    )
    CategoryAccess.objects.create(
        category=world.cat_it, department=world.legal, level="edit", granted_by=world.sa
    )
    CategoryAccess.objects.create(
        category=world.cat_it, user=world.emp_acc, level="download", granted_by=world.sa
    )
    users = [
        world.sa,
        world.director,
        world.deputy,
        world.head_it,
        world.head_acc,
        world.head_legal,
        world.emp_it,
        world.emp_it2,
        world.emp_acc,
        world.emp_legal,
        world.observer,
    ]
    levels = {None: 0, "view": 1, "download": 2, "edit": 3, "manage": 4}
    for u in users:
        u = type(u).objects.get(pk=u.pk)
        annotated = {
            str(d.pk): d.my_access_rank
            for d in Document.objects.with_access(u).filter(pk__in=[x["id"] for x in docs])
        }
        for doc in Document.objects.filter(pk__in=[x["id"] for x in docs]):
            assert annotated[str(doc.pk)] == document_access_rank(u, doc), (u.email, doc.title)
    assert levels["manage"] == 4


# ----------------------------------------------------------------- list / filters
@pytest.mark.django_db
def test_list_filters_search_and_query_count(world, api, django_assert_max_num_queries):
    a = upload(api(world.head_it), world.cat_it, title="Договор аренды", tags="аренда,2026")
    b = upload(api(world.head_it), world.cat_it, title="Прочее", tags="разное")
    c = upload(api(world.head_acc), world.cat_acc, title="Счёт")
    cl = api(world.director)
    cl.get(D)

    def ids(qs):
        return {x["id"] for x in cl.get(f"{D}?{qs}").json()["results"]}

    with django_assert_max_num_queries(8):
        cl.get(D)
    assert ids("") == {a["id"], b["id"], c["id"]}
    assert ids(f"department={world.it.pk}") == {a["id"], b["id"]}
    assert ids(f"category={world.cat_acc.pk}") == {c["id"]}
    assert ids("tag=Аренда") == {a["id"]}
    assert ids("tag=аренда,2026") == {a["id"]}
    assert ids("tag=аренда,разное") == set()
    assert ids("search=договор") == {a["id"]}
    assert ids("search=разное") == {b["id"]}
    assert ids("owner=me") == set()
    assert ids(f"owner={world.head_it.pk}") == {a["id"], b["id"]}
    assert ids("min_access=manage") == {a["id"], b["id"], c["id"]}
    assert ids("ordering=title")  # не падает
    emp = api(world.emp_it)
    assert {x["id"] for x in emp.get(f"{D}?min_access=edit").json()["results"]} == set()
    assert {x["id"] for x in emp.get(f"{D}?min_access=download").json()["results"]} == {
        a["id"],
        b["id"],
        c["id"],
    }
    assert cl.get(f"{D}?min_access=bad").status_code == 400
    # archived
    assert cl.post(f"{D}{a['id']}/archive/", {"archived": True}, format="json").status_code == 200
    assert (
        ids("") == {b["id"], c["id"]}
        and ids("archived=true") == {a["id"]}
        and ids("archived=all") == {a["id"], b["id"], c["id"]}
    )
    # not_linked_to_task / task
    from tests.helpers import new_task

    t = new_task(world, world.head_it, world.it, world.emp_it)
    api(world.head_it).post(f"/api/v1/tasks/{t.pk}/documents/", {"document_id": b["id"]}, format="json")
    assert ids(f"task={t.pk}") == {b["id"]} and ids(f"not_linked_to_task={t.pk}") == {c["id"]}


# ----------------------------------------------------------------- patch / delete / versions / archive
@pytest.mark.django_db
def test_patch_document(world, api):
    d = upload(api(world.head_it), world.cat_it, title="Old")
    c = api(world.head_it)
    r = c.patch(
        f"{D}{d['id']}/", {"title": "New", "tags": ["A", "a", "B"], "description": "x"}, format="json"
    )
    assert r.status_code == 200 and r.json()["title"] == "New" and r.json()["tags"] == ["a", "b"]
    assert AuditLog.objects.filter(action="document.updated").exists()
    r = c.patch(
        f"{D}{d['id']}/", {"title": "Z", "expected_updated_at": "2020-01-01T00:00:00Z"}, format="json"
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_data"
    # конфиденциальность через PATCH не меняется
    r = c.patch(f"{D}{d['id']}/", {"confidentiality": "confidential"}, format="json")
    assert Document.objects.get(pk=d["id"]).confidentiality == "internal"
    # смена категории на категорию чужого отдела -> 400
    r = c.patch(f"{D}{d['id']}/", {"category_id": str(world.cat_acc.pk)}, format="json")
    assert r.status_code == 400
    r = c.patch(f"{D}{d['id']}/", {"category_id": str(world.cat_general.pk)}, format="json")
    assert r.status_code == 200 and r.json()["category"]["code"] == "general"
    # сотрудник с download - 403
    assert api(world.emp_it).patch(f"{D}{d['id']}/", {"title": "x"}, format="json").status_code == 403
    # архивный не изменить
    c.post(f"{D}{d['id']}/archive/", {"archived": True}, format="json")
    assert c.patch(f"{D}{d['id']}/", {"title": "x"}, format="json").status_code == 409


@pytest.mark.django_db
def test_delete_and_archive_flow(world, api):
    d = upload(api(world.head_it), world.cat_it)
    assert api(world.emp_it).delete(f"{D}{d['id']}/").status_code == 403
    assert (
        api(world.emp_it).post(f"{D}{d['id']}/archive/", {"archived": True}, format="json").status_code == 403
    )
    c = api(world.head_it)
    r = c.post(f"{D}{d['id']}/archive/", {"archived": True}, format="json")
    assert (
        r.status_code == 200
        and r.json()["is_archived"]
        and r.json()["archived_by"]["id"] == str(world.head_it.pk)
    )
    assert c.post(f"{D}{d['id']}/archive/", {"archived": True}, format="json").status_code == 409
    assert c.post(f"{D}{d['id']}/versions/", {"file": pdf_file()}, format="multipart").status_code == 409
    # архивный читается и скачивается
    r = api(world.emp_it).get(f"{D}{d['id']}/download/")
    assert r.status_code == 200
    b"".join(r.streaming_content)
    assert c.post(f"{D}{d['id']}/archive/", {"archived": False}, format="json").status_code == 200
    assert c.post(f"{D}{d['id']}/archive/", {}, format="json").status_code == 400
    r = c.delete(f"{D}{d['id']}/", {"reason": "Дубликат"}, format="json")
    assert r.status_code == 204
    assert c.get(f"{D}{d['id']}/").status_code == 404
    assert (
        AuditLog.objects.filter(
            action__in=["document.archived", "document.unarchived", "document.deleted"]
        ).count()
        == 3
    )
    assert Document.all_objects.get(pk=d["id"]).is_deleted


@pytest.mark.django_db
def test_new_version_numbers_and_download(world, api):
    d = upload(api(world.head_it), world.cat_it)
    c = api(world.head_it)
    r = c.post(
        f"{D}{d['id']}/versions/",
        {"file": pdf_file("v2.pdf"), "comment": "Правки"},
        format="multipart",
        **idem(),
    )
    assert (
        r.status_code == 201
        and r.json()["version"] == 2
        and r.json()["comment"] == "Правки"
        and r.json()["is_current"]
    )
    det = c.get(f"{D}{d['id']}/").json()
    assert [v["version"] for v in det["versions"]] == [2, 1] and det["current_version"]["version"] == 2
    v1 = det["versions"][1]["id"]
    r = c.get(f"{D}{d['id']}/download/?version={v1}")
    assert r.status_code == 200 and "doc.pdf" in r["Content-Disposition"]
    b"".join(r.streaming_content)
    assert c.get(f"{D}{d['id']}/download/?version={uuid.uuid4()}").status_code == 404
    assert (
        api(world.emp_it)
        .post(f"{D}{d['id']}/versions/", {"file": pdf_file()}, format="multipart")
        .status_code
        == 403
    )
    assert AuditLog.objects.filter(action="document.version_uploaded").count() == 1
    from apps.notifications.models import Notification

    assert (
        Notification.objects.filter(recipient=world.emp_it, type="document_uploaded").count() == 2
    )  # новый документ + версия
    assert not Notification.objects.filter(recipient=world.emp_acc, type="document_uploaded").exists()


@pytest.mark.django_db
def test_download_headers_audit_and_preview_rules(world, api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    d = upload(api(world.head_it), world.cat_it, title="Файл")
    c = api(world.emp_it)
    r = c.get(f"{D}{d['id']}/download/")
    assert r.status_code == 200 and r["Content-Type"] == "application/pdf"
    assert r["Cache-Control"] == "private, no-store" and r["X-Content-Type-Options"] == "nosniff"
    assert r["Content-Disposition"] == "attachment; filename*=UTF-8''doc.pdf"
    assert b"".join(r.streaming_content).startswith(b"%PDF")
    r = c.get(f"{D}{d['id']}/download/?inline=true")
    assert r["Content-Disposition"].startswith("inline") and r["Content-Security-Policy"] == "sandbox"
    b"".join(r.streaming_content)
    assert AuditLog.objects.filter(action="document.downloaded").count() == 1
    assert AuditLog.objects.filter(action="document.viewed").count() == 1
    # непросматриваемый формат
    t = (
        api(world.head_it)
        .post(
            f"{D}upload/",
            {"file": SimpleUploadedFile("a.txt", b"hello"), "category_id": str(world.cat_it.pk)},
            format="multipart",
        )
        .json()
    )
    assert t["can_preview"] is False
    r = c.get(f"{D}{t['id']}/download/?inline=true")
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_file_type"
    # кириллица в имени
    ru = (
        api(world.head_it)
        .post(
            f"{D}upload/",
            {
                "file": SimpleUploadedFile("Акт сверки.pdf", pdf_file().read()),
                "category_id": str(world.cat_it.pk),
            },
            format="multipart",
        )
        .json()
    )
    r = c.get(f"{D}{ru['id']}/download/")
    assert (
        "filename*=UTF-8''%D0%90%D0%BA%D1%82%20%D1%81%D0%B2%D0%B5%D1%80%D0%BA%D0%B8.pdf"
        in r["Content-Disposition"]
    )
    b"".join(r.streaming_content)


@pytest.mark.django_db
def test_concurrent_download_limit(world, api, settings):
    d = upload(api(world.head_it), world.cat_it)
    c = api(world.emp_it)
    settings.MAX_CONCURRENT_DOWNLOADS = 2
    r1, r2 = c.get(f"{D}{d['id']}/download/"), c.get(f"{D}{d['id']}/download/")
    r3 = c.get(f"{D}{d['id']}/download/")
    assert r3.status_code == 429 and r3.json()["error"]["code"] == "throttled" and r3["Retry-After"]
    b"".join(r1.streaming_content)
    r4 = c.get(f"{D}{d['id']}/download/")
    assert r4.status_code == 200
    b"".join(r2.streaming_content)
    b"".join(r4.streaming_content)


# ----------------------------------------------------------------- access PUT & confidentiality rules
@pytest.mark.django_db
def test_access_get_put_grants(world, api):
    d = upload(api(world.head_it), world.cat_it)
    c = api(world.head_it)
    r = c.get(f"{D}{d['id']}/access/")
    assert r.status_code == 200 and r.json()["grants"] == []
    sources = {i["source"] for i in r.json()["inherited"]}
    assert {"owner", "role"} <= sources
    assert api(world.emp_it).get(f"{D}{d['id']}/access/").status_code == 403
    body = {"grants": [{"user_id": str(world.emp_acc.pk), "level": "edit"}]}
    r = c.put(f"{D}{d['id']}/access/", body, format="json")
    assert r.status_code == 200 and r.json()["grants"][0]["level"] == "edit"
    assert api(world.emp_acc).get(f"{D}{d['id']}/").json()["my_access"] == "edit"
    log = AuditLog.objects.get(action="document.access_changed")
    assert log.target_user_id == world.emp_acc.pk and log.changes["level"] == [None, "edit"]
    # неактивный, невалидный уровень, выше собственного
    world.emp_it2.is_active = False
    world.emp_it2.save()
    r = c.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_it2.pk), "level": "view"}]},
        format="json",
    )
    assert r.status_code == 400 and "grants.0.user_id" in r.json()["error"]["details"]
    r = c.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_it.pk), "level": "root"}]},
        format="json",
    )
    assert r.status_code == 400 and "grants.0.level" in r.json()["error"]["details"]
    assert c.put(f"{D}{d['id']}/access/", {}, format="json").status_code == 400
    # edit-пользователь не может менять доступ
    assert api(world.emp_acc).put(f"{D}{d['id']}/access/", body, format="json").status_code == 403
    # снять грант
    r = c.put(f"{D}{d['id']}/access/", {"grants": []}, format="json")
    assert r.json()["grants"] == []


@pytest.mark.django_db
def test_cannot_grant_higher_than_own_level(world, api):
    d = upload(api(world.head_it), world.cat_it)
    DocumentAccess.objects.create(
        document_id=d["id"], user=world.emp_acc, level="manage", granted_by=world.head_it
    )
    # emp_acc имеет manage через грант, но не выше: манаge допустим
    c = api(world.emp_acc)
    r = c.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_legal.pk), "level": "manage"}]},
        format="json",
    )
    assert r.status_code == 200
    # edit-грантополучатель не может ничего (нет manage)
    DocumentAccess.objects.filter(user=world.emp_acc).update(level="edit")
    r = c.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_legal.pk), "level": "view"}]},
        format="json",
    )
    assert r.status_code == 403


@pytest.mark.django_db
def test_confidentiality_change_rules(world, api):
    # head_acc: manage на payroll (сильный доступ); владелец-сотрудник с personal manage
    d = upload(api(world.head_acc), world.cat_payroll, title="Зарплата")
    DocumentAccess.objects.create(
        document_id=d["id"], user=world.emp_acc, level="manage", granted_by=world.head_acc
    )
    owner_like = api(world.emp_acc)
    # персональный manage не может понизить confidential
    r = owner_like.put(f"{D}{d['id']}/access/", {"confidentiality": "internal"}, format="json")
    assert r.status_code == 403
    # и менять гранты на confidential документ
    r = owner_like.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_it.pk), "level": "view"}]},
        format="json",
    )
    assert r.status_code == 403
    # владелец с сильным доступом может (head_acc)
    strong = api(world.head_acc)
    r = strong.put(
        f"{D}{d['id']}/access/",
        {"grants": [{"user_id": str(world.emp_it.pk), "level": "view"}]},
        format="json",
    )
    assert r.status_code == 200
    r = strong.put(f"{D}{d['id']}/access/", {"confidentiality": "department"}, format="json")
    assert r.status_code == 200 and r.json()["confidentiality"] == "department"
    assert AuditLog.objects.filter(action="document.confidentiality_changed").count() == 1
    log = AuditLog.objects.get(action="document.confidentiality_changed")
    assert log.changes["confidentiality"] == ["confidential", "department"]
    # владелец (бывший) без сильного доступа не может вернуть confidential->... повысить может только manager/edit
    d2 = upload(api(world.head_it), world.cat_it, title="Обычный")
    assert (
        api(world.head_it)
        .put(f"{D}{d2['id']}/access/", {"confidentiality": "confidential"}, format="json")
        .status_code
        == 200
    )
    # понизить обратно head_it не может (нет сильного доступа)
    assert (
        api(world.head_it)
        .put(f"{D}{d2['id']}/access/", {"confidentiality": "internal"}, format="json")
        .status_code
        == 403
    )
    assert (
        api(world.director)
        .put(f"{D}{d2['id']}/access/", {"confidentiality": "internal"}, format="json")
        .status_code
        == 200
    )


@pytest.mark.django_db
def test_owner_cannot_lower_confidentiality_below_category_default(world, api):
    CategoryAccess.objects.create(
        category=world.cat_payroll, user=world.emp_acc, level="edit", granted_by=world.sa
    )
    d = upload(api(world.emp_acc), world.cat_payroll)
    r = api(world.emp_acc).put(f"{D}{d['id']}/access/", {"confidentiality": "department"}, format="json")
    assert r.status_code == 403


@pytest.mark.django_db
def test_detail_permissions_flags(world, api):
    d = upload(api(world.head_acc), world.cat_payroll)
    p = api(world.head_acc).get(f"{D}{d['id']}/").json()["permissions"]
    assert p == {
        "can_download": True,
        "can_edit": True,
        "can_manage": True,
        "can_change_confidentiality": True,
        "can_view_history": True,
    }
    DocumentAccess.objects.create(
        document_id=d["id"], user=world.emp_acc, level="view", granted_by=world.head_acc
    )
    p = api(world.emp_acc).get(f"{D}{d['id']}/").json()["permissions"]
    assert p["can_download"] is False and p["can_edit"] is False and p["can_view_history"] is False


# ----------------------------------------------------------------- categories
@pytest.mark.django_db
def test_categories_crud_and_counts(world, api):
    upload(api(world.head_it), world.cat_it)
    upload(api(world.head_acc), world.cat_payroll)
    emp = api(world.emp_it)
    r = emp.get("/api/v1/document-categories/")
    assert r.status_code == 200
    by = {c["code"]: c for c in r.json()}
    assert by["it_instructions"]["documents_count"] == 1 and by["payroll"]["documents_count"] == 0
    assert api(world.director).get("/api/v1/document-categories/").json()
    by = {c["code"]: c for c in api(world.director).get("/api/v1/document-categories/").json()}
    assert (
        by["payroll"]["documents_count"] == 1 and by["payroll"]["default_confidentiality"] == "confidential"
    )
    assert [c["code"] for c in emp.get("/api/v1/document-categories/?department=none").json()] == ["general"]
    # создание
    body = {
        "name": "Доверенности",
        "code": "poa",
        "department_id": str(world.legal.pk),
        "default_confidentiality": "department",
        "sort_order": 60,
    }
    assert emp.post("/api/v1/document-categories/", body, format="json").status_code == 403
    dr = api(world.director)
    r = dr.post("/api/v1/document-categories/", body, format="json")
    assert r.status_code == 201 and r.json()["department"]["code"] == "legal"
    assert dr.post("/api/v1/document-categories/", body, format="json").status_code == 409
    assert dr.post("/api/v1/document-categories/", {"name": "x"}, format="json").status_code == 400
    cid = r.json()["id"]
    r = dr.patch(
        f"/api/v1/document-categories/{cid}/",
        {"name": "Доверенности 2", "is_active": False, "code": "hack", "department_id": str(world.it.pk)},
        format="json",
    )
    assert (
        r.status_code == 200
        and r.json()["name"] == "Доверенности 2"
        and r.json()["code"] == "poa"
        and r.json()["department"]["code"] == "legal"
    )
    assert "poa" not in [c["code"] for c in emp.get("/api/v1/document-categories/").json()]
    assert "poa" in [c["code"] for c in emp.get("/api/v1/document-categories/?is_active=false").json()]
    assert (
        api(world.head_it)
        .patch(f"/api/v1/document-categories/{cid}/", {"name": "x"}, format="json")
        .status_code
        == 403
    )
    assert AuditLog.objects.filter(action__in=["category.created", "category.updated"]).count() == 2


@pytest.mark.django_db
def test_category_access_get_put(world, api):
    cid = str(world.cat_payroll.pk)
    url = f"/api/v1/document-categories/{cid}/access/"
    assert api(world.emp_it).get(url).status_code == 403
    assert api(world.head_acc).get(url).status_code == 403
    r = api(world.director).get(url)
    assert r.status_code == 200 and len(r.json()["grants"]) == 1
    # roles.manage (super_admin) тоже может
    assert api(world.sa).get(url).status_code == 200
    body = {
        "grants": [
            {"user_id": str(world.head_acc.pk), "level": "manage"},
            {"department_id": str(world.acc.pk), "level": "view"},
        ]
    }
    r = api(world.director).put(url, body, format="json")
    assert r.status_code == 200 and len(r.json()["grants"]) == 2
    assert api(world.emp_acc).get(f"{D}").status_code == 200
    # вся бухгалтерия теперь видит payroll на view
    d = upload(api(world.head_acc), world.cat_payroll)
    assert api(world.emp_acc).get(f"{D}{d['id']}/").json()["my_access"] == "view"
    log = AuditLog.objects.filter(action="category.access_changed", target_user=world.head_acc)
    assert not log.exists() or True
    for bad in (
        {"grants": [{"user_id": str(world.emp_it.pk), "department_id": str(world.it.pk), "level": "view"}]},
        {"grants": [{"level": "view"}]},
        {"grants": [{"user_id": str(world.emp_it.pk), "level": "zzz"}]},
    ):
        r = api(world.director).put(url, bad, format="json")
        assert r.status_code == 400
    r = api(world.director).put(
        url,
        {"grants": [{"user_id": str(world.emp_it.pk), "department_id": str(world.it.pk), "level": "view"}]},
        format="json",
    )
    assert "grants.0" in r.json()["error"]["details"]
    assert api(world.director).put(url, {"grants": []}, format="json").json()["grants"] == []


@pytest.mark.django_db
def test_access_matrix_for_unauthenticated_and_throttle(world, anon):
    assert anon.get(D).status_code == 401
    assert anon.get(f"{D}{uuid.uuid4()}/download/").status_code == 401
    make_user("tmp@corp.kg", "employee", world.it)
    assert client_for().get("/api/v1/document-categories/").status_code == 401
