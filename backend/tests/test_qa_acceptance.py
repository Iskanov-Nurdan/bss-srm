"""QA: IDOR по документам, эскалация привилегий, переходы задач, получатели уведомлений (B6),
идемпотентность создания задачи. Дополняет тесты приложений, не заменяет их."""

import datetime as dt
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.notifications.models import Notification
from apps.tasks.models import Task, TaskHistory
from tests.helpers import client_for, idem, iso, make_user, new_task, pdf_file, png_bytes, upload_document

D = "/api/v1/documents/"
T = "/api/v1/tasks/"
U = "/api/v1/users/"

OUTSIDERS_PAYROLL = ["emp_it", "emp_it2", "emp_legal", "head_it", "head_legal", "deputy", "observer", "sa"]
OUTSIDERS_COURT = ["emp_it", "emp_acc", "head_it", "head_acc", "deputy", "observer", "sa"]


def _doc(client, cat, **kw):
    r = upload_document(client, None, category=cat, **kw)
    assert r.status_code == 201, r.json()
    return r.json()


def types_for(user):
    return list(Notification.objects.filter(recipient=user).values_list("type", flat=True))


def recipients_of(type_):
    return {n.recipient_id for n in Notification.objects.filter(type=type_)}


# ------------------------------------------------------------------ IDOR: confidential documents
@pytest.mark.django_db
@pytest.mark.parametrize("role", OUTSIDERS_PAYROLL)
def test_idor_payroll_all_endpoints_and_versions(world, role):
    """Зарплатный документ: подмена UUID в URL не даёт ничего ни по одному маршруту, в т.ч. версии."""
    owner = client_for(world.head_acc)
    doc = _doc(owner, world.cat_payroll, title="Ведомость")
    # вторая версия, чтобы проверить ?version=
    v2 = owner.post(f"{D}{doc['id']}/versions/", {"file": pdf_file("v2.pdf")}, format="multipart")
    assert v2.status_code == 201
    ver_ids = [doc["current_version"]["id"], v2.json()["id"]]
    c = client_for(getattr(world, role))
    base = f"{D}{doc['id']}/"
    assert c.get(base).status_code == 404
    assert c.get(base + "download/").status_code == 404
    assert c.get(base + "download/?inline=true").status_code == 404
    for vid in ver_ids:
        assert c.get(f"{base}download/?version={vid}").status_code == 404
        assert c.get(f"{base}download/?version={vid}&inline=true").status_code == 404
    assert c.get(base + "access/").status_code == 404
    assert (
        c.put(base + "access/", {"grants": [], "confidentiality": "internal"}, format="json").status_code
        == 404
    )
    assert c.patch(base, {"title": "x"}, format="json").status_code == 404
    assert c.delete(base).status_code == 404
    assert c.post(base + "archive/", {"archived": True}, format="json").status_code == 404
    assert c.post(base + "versions/", {"file": pdf_file()}, format="multipart").status_code == 404
    assert doc["id"] not in [x["id"] for x in c.get(D).json()["results"]]
    assert c.get("/api/v1/search/?q=Ведомость").json()["documents"]["total"] == 0
    # аудит по объекту не раскрывает документ (маскирование/404), у остальных нет audit.view
    r = c.get(f"/api/v1/audit/?object_type=document&object_id={doc['id']}")
    if r.status_code == 200:
        for row in r.json()["results"]:
            assert row.get("is_masked") is True or role == "sa" and row.get("is_masked") is not False


@pytest.mark.django_db
@pytest.mark.parametrize("role", OUTSIDERS_COURT)
def test_idor_court_documents(world, role):
    doc = _doc(client_for(world.head_legal), world.cat_court, title="Иск")
    c = client_for(getattr(world, role))
    base = f"{D}{doc['id']}/"
    for url in (base, base + "download/", base + "download/?inline=true", base + "access/"):
        assert c.get(url).status_code == 404, (role, url)
    assert c.post(base + "versions/", {"file": pdf_file()}, format="multipart").status_code == 404


@pytest.mark.django_db
def test_idor_hidden_and_nonexistent_are_indistinguishable(world):
    """Нет оракула существования: 404 на чужой и на несуществующий UUID с одним и тем же телом."""
    doc = _doc(client_for(world.head_acc), world.cat_payroll)
    c = client_for(world.emp_it)
    a = c.get(f"{D}{doc['id']}/")
    b = c.get(f"{D}{uuid.uuid4()}/")
    assert a.status_code == b.status_code == 404
    assert a.json()["error"]["code"] == b.json()["error"]["code"]
    assert a.json()["error"]["message"] == b.json()["error"]["message"]


@pytest.mark.django_db
def test_idor_version_of_other_document_not_downloadable(world):
    """version=<uuid версии другого документа> не выдаёт чужой файл по своему URL."""
    own = _doc(client_for(world.emp_it), world.cat_it, title="Мой")
    secret = _doc(client_for(world.head_acc), world.cat_payroll, title="Секрет")
    r = client_for(world.emp_it).get(f"{D}{own['id']}/download/?version={secret['current_version']['id']}")
    assert r.status_code in (400, 404)
    assert r.json()["error"]


@pytest.mark.django_db
def test_idor_payroll_not_leaked_through_task_link_notifications_or_audit(world):
    """Связь с видимой задачей, уведомления и аудит не раскрывают название/содержимое зарплатного документа."""
    doc = _doc(client_for(world.head_acc), world.cat_payroll, title="СекретнаяВедомость")
    task = new_task(world, world.head_it, world.it, world.emp_it)
    r = client_for(world.head_acc).post(f"{T}{task.pk}/documents/", {"document_id": doc["id"]}, format="json")
    # head_acc не менеджер IT-задачи: привязка либо запрещена, либо задача невидима
    if r.status_code == 200:
        d = client_for(world.emp_it).get(f"{T}{task.pk}/").json()
        assert "СекретнаяВедомость" not in str(d.get("linked_documents", []))
        assert client_for(world.emp_it).get(f"{D}{doc['id']}/download/").status_code == 404
    for u in (world.emp_it, world.head_it, world.emp_legal, world.observer):
        notes = Notification.objects.filter(recipient=u, type="document_uploaded")
        assert not [n for n in notes if "СекретнаяВедомость" in (n.title + n.body)]
    # поиск / лента аудита сотрудника
    assert client_for(world.emp_it).get("/api/v1/audit/").status_code == 403


@pytest.mark.django_db
def test_task_attachment_idor_other_department(world):
    t = new_task(world, world.head_acc, world.acc, world.emp_acc)
    r = client_for(world.head_acc).post(
        f"{T}{t.pk}/attachments/", {"file": pdf_file()}, format="multipart", **idem()
    )
    assert r.status_code in (200, 201), r.content
    att_id = (
        r.json().get("id") or client_for(world.head_acc).get(f"{T}{t.pk}/").json()["attachments"][0]["id"]
    )
    c = client_for(world.emp_it)
    assert c.get(f"{T}{t.pk}/attachments/{att_id}/download/").status_code == 404
    # чужое вложение через URL своей задачи
    own = new_task(world, world.head_it, world.it, world.emp_it)
    assert c.get(f"{T}{own.pk}/attachments/{att_id}/download/").status_code == 404


@pytest.mark.django_db
def test_unauthenticated_cannot_reach_documents_and_files(world):
    doc = _doc(client_for(world.head_it), world.cat_it)
    a = client_for()
    for url in (D, f"{D}{doc['id']}/", f"{D}{doc['id']}/download/", f"{D}{doc['id']}/download/?inline=true"):
        assert a.get(url).status_code == 401, url


# ------------------------------------------------------------------ privilege escalation
@pytest.mark.django_db
def test_director_cannot_touch_super_admin_in_any_way(world):
    d = client_for(world.director)
    sa = f"{U}{world.sa.pk}/"
    assert d.patch(sa, {"first_name": "X"}, format="json").status_code == 403
    assert (
        d.post(sa + "reset-password/", {"new_password": "Temp-pass-456!"}, format="json").status_code == 403
    )
    assert d.post(sa + "set-active/", {"is_active": False}, format="json").status_code == 403
    assert (
        d.put(
            sa + "access/", {"role": "employee", "supervised_department_ids": []}, format="json"
        ).status_code
        == 403
    )
    world.sa.refresh_from_db()
    assert world.sa.is_active and world.sa.role.code == "super_admin"
    # и не получает его данные «в обход» через stats/activity как редактор
    assert d.get(sa).json()["can_edit"] is False


@pytest.mark.django_db
def test_director_cannot_assign_roles_or_create_privileged_users(world):
    d = client_for(world.director)
    for role in ("super_admin", "director", "deputy_director", "department_head"):
        r = d.post(
            U,
            {
                "email": f"x.{role}@corp.kg",
                "first_name": "A",
                "last_name": "B",
                "role": role,
                "department_id": str(world.it.pk),
                "password": "Temp-pass-123",
            },
            format="json",
        )
        assert r.status_code == 403, (role, r.status_code, r.content)
    # PUT access: без roles.manage - 403, роль не меняется
    for role in ("super_admin", "director", "department_head"):
        r = d.put(
            f"{U}{world.emp_it.pk}/access/", {"role": role, "supervised_department_ids": []}, format="json"
        )
        assert r.status_code == 403
    world.emp_it.refresh_from_db()
    assert world.emp_it.role.code == "employee"


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["head_it", "emp_it", "deputy", "observer"])
def test_non_admin_roles_cannot_manage_users_or_roles(world, actor):
    c = client_for(getattr(world, actor))
    target = f"{U}{world.emp_it2.pk}/"
    assert c.post(target + "set-active/", {"is_active": False}, format="json").status_code == 403
    assert (
        c.post(target + "reset-password/", {"new_password": "Temp-pass-456!"}, format="json").status_code
        == 403
    )
    assert (
        c.put(
            target + "access/", {"role": "director", "supervised_department_ids": []}, format="json"
        ).status_code
        == 403
    )
    assert c.put(
        "/api/v1/roles/employee/permissions/", {"permissions": ["users.manage"]}, format="json"
    ).status_code in (403,)
    world.emp_it2.refresh_from_db()
    assert world.emp_it2.is_active and world.emp_it2.role.code == "employee"


@pytest.mark.django_db
def test_self_escalation_denied(world):
    c = client_for(world.emp_it)
    assert (
        c.put(
            f"{U}{world.emp_it.pk}/access/",
            {"role": "super_admin", "supervised_department_ids": []},
            format="json",
        ).status_code
        == 403
    )
    r = c.patch(
        "/api/v1/auth/me/", {"role": "super_admin", "is_superuser": True, "is_staff": True}, format="json"
    )
    assert r.status_code in (200, 400)
    world.emp_it.refresh_from_db()
    assert (
        world.emp_it.role.code == "employee" and not world.emp_it.is_superuser and not world.emp_it.is_staff
    )


@pytest.mark.django_db
def test_super_admin_cannot_deactivate_self_or_last_sa(world):
    c = client_for(world.sa)
    assert c.post(f"{U}{world.sa.pk}/set-active/", {"is_active": False}, format="json").status_code == 409
    assert (
        c.put(
            f"{U}{world.sa.pk}/access/", {"role": "director", "supervised_department_ids": []}, format="json"
        ).status_code
        == 409
    )


# ------------------------------------------------------------------ task transitions
def _transition(user, task, action, **extra):
    return client_for(user).post(f"{T}{task.pk}/transition/", {"action": action, **extra}, format="json")


@pytest.mark.django_db
def test_assignee_cannot_complete_when_review_required(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, requires_review=True)
    assert _transition(world.emp_it, t, "start").status_code == 200
    r = _transition(world.emp_it, t, "complete")
    assert r.status_code in (403, 409)
    assert r.json()["error"]["code"] in ("permission_denied", "invalid_transition")
    assert Task.objects.get(pk=t.pk).status == "in_progress"
    # approve из in_progress / самому себе нельзя
    assert _transition(world.emp_it, t, "approve").status_code in (403, 409)
    assert _transition(world.emp_it, t, "submit").status_code == 200
    assert _transition(world.emp_it, t, "approve").status_code == 403
    assert Task.objects.get(pk=t.pk).status == "on_review"
    # менеджер проверяет и закрывает
    assert _transition(world.head_it, t, "approve", quality_score=4).status_code == 200
    assert Task.objects.get(pk=t.pk).status == "done"


@pytest.mark.django_db
def test_return_for_rework_requires_reason_and_restarts_work(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, requires_review=True)
    _transition(world.emp_it, t, "start")
    _transition(world.emp_it, t, "submit")
    r = _transition(world.head_it, t, "return")
    assert r.status_code == 400 and r.json()["error"]["code"] == "validation_error"
    assert "reason" in r.json()["error"]["details"]
    assert _transition(world.emp_it, t, "return", reason="сам себе").status_code in (403, 409)
    r = _transition(world.head_it, t, "return", reason="Нет акта сверки")
    assert r.status_code == 200
    t.refresh_from_db()
    assert t.status == "in_progress"
    h = TaskHistory.objects.filter(task=t, event="status_changed", reason="Нет акта сверки")
    assert h.exists()
    assert (
        Notification.objects.filter(
            recipient=world.emp_it, type="task_returned", body="Нет акта сверки"
        ).count()
        == 1
    )
    # после возврата можно снова сдать и закрыть
    assert _transition(world.emp_it, t, "submit").status_code == 200
    assert _transition(world.head_it, t, "approve").status_code == 200


@pytest.mark.django_db
def test_stranger_and_observer_cannot_transition(world):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    for u in (world.emp_it2, world.observer, world.emp_acc, world.head_acc):
        assert _transition(u, t, "start").status_code in (403, 404)
    assert Task.objects.get(pk=t.pk).status == "assigned"


@pytest.mark.django_db
def test_deadline_change_requires_reason_and_is_recorded(world):
    t = new_task(world, world.head_it, world.it, world.emp_it)
    new_dl = iso(timezone.now() + dt.timedelta(days=10))
    c = client_for(world.head_it)
    r = c.patch(f"{T}{t.pk}/", {"deadline": new_dl}, format="json")
    assert r.status_code == 400 and "deadline_change_reason" in r.json()["error"]["details"]
    r = c.patch(f"{T}{t.pk}/", {"deadline": new_dl, "deadline_change_reason": "   "}, format="json")
    assert r.status_code == 400
    r = c.patch(
        f"{T}{t.pk}/", {"deadline": new_dl, "deadline_change_reason": "Контрагент задерживает"}, format="json"
    )
    assert r.status_code == 200
    h = TaskHistory.objects.get(task=t, event="deadline_changed")
    assert h.reason == "Контрагент задерживает"
    # исполнитель не меняет дедлайн
    r = client_for(world.emp_it).patch(
        f"{T}{t.pk}/",
        {"deadline": iso(timezone.now() + dt.timedelta(days=20)), "deadline_change_reason": "хочу"},
        format="json",
    )
    assert r.status_code == 403
    # дедлайн в прошлом
    r = c.patch(
        f"{T}{t.pk}/",
        {"deadline": iso(timezone.now() - dt.timedelta(days=1)), "deadline_change_reason": "ошибка"},
        format="json",
    )
    assert r.status_code == 400


@pytest.mark.django_db
def test_done_task_is_frozen(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, requires_review=False)
    _transition(world.emp_it, t, "start")
    assert _transition(world.emp_it, t, "complete").status_code == 200
    assert client_for(world.head_it).patch(f"{T}{t.pk}/", {"title": "new"}, format="json").status_code == 409
    assert _transition(world.emp_it, t, "start").status_code == 409
    assert _transition(world.head_it, t, "submit").status_code in (403, 409)


# ------------------------------------------------------------------ B6: notification recipients by type
@pytest.mark.django_db
def test_notify_task_assigned_and_co_assignees(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, co_assignee_ids=[world.emp_it2.pk], title="Т")
    assigned = Notification.objects.filter(type="task_assigned")
    assert {n.recipient_id for n in assigned} == {world.emp_it.pk, world.emp_it2.pk}
    assert not Notification.objects.filter(recipient=world.head_it).exists()  # автор
    assert all(n.payload.get("task_id") == str(t.pk) for n in assigned)
    assert not Notification.objects.filter(recipient=world.emp_acc).exists()


@pytest.mark.django_db
def test_notify_assign_reassign_unassigned(world):
    t = new_task(world, world.head_it, world.it, None)
    Notification.objects.all().delete()
    c = client_for(world.head_it)
    dl = iso(timezone.now() + dt.timedelta(days=3))
    r = c.post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it.pk), "deadline": dl}, format="json")
    assert r.status_code == 200, r.content
    assert recipients_of("task_assigned") == {world.emp_it.pk}
    assert recipients_of("task_unassigned") == set()
    r = c.post(f"{T}{t.pk}/assign/", {"assignee_id": str(world.emp_it2.pk)}, format="json")
    assert r.status_code == 200, r.content
    assert recipients_of("task_unassigned") == {world.emp_it.pk}
    assert Notification.objects.filter(type="task_assigned", recipient=world.emp_it2).count() == 1


@pytest.mark.django_db
def test_notify_request_received_recipients(world):
    # сотрудник IT создаёт поручение бухгалтерии без исполнителя -> начальник бухгалтерии
    r = client_for(world.emp_it).post(
        T, {"title": "Нужны данные", "department_id": str(world.acc.pk)}, format="json", **idem()
    )
    assert r.status_code == 201, r.content
    assert recipients_of("request_received") == {world.head_acc.pk}
    # начальник отдела создаёт без исполнителя в своём отделе - сам себе не уведомляет
    Notification.objects.all().delete()
    client_for(world.head_it).post(
        T, {"title": "Черновик", "department_id": str(world.it.pk)}, format="json", **idem()
    )
    assert recipients_of("request_received") == set()
    # директор создаёт без исполнителя - уведомляется начальник
    client_for(world.director).post(
        T, {"title": "От директора", "department_id": str(world.it.pk)}, format="json", **idem()
    )
    assert recipients_of("request_received") == {world.head_it.pk}
    # неактивный head -> фолбэк на других (deputy с отделом)
    Notification.objects.all().delete()
    world.head_acc.is_active = False
    world.head_acc.save()
    client_for(world.emp_acc).post(
        T, {"title": "Предложение", "department_id": str(world.acc.pk)}, format="json", **idem()
    )
    assert recipients_of("request_received") == {world.deputy.pk}


@pytest.mark.django_db
def test_notify_deadline_changed_recipients(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, co_assignee_ids=[world.emp_it2.pk])
    client_for(world.head_it).post(
        f"{T}{t.pk}/watchers/", {"user_ids": [str(world.observer.pk)]}, format="json"
    )
    Notification.objects.all().delete()
    r = client_for(world.head_it).patch(
        f"{T}{t.pk}/",
        {"deadline": iso(timezone.now() + dt.timedelta(days=9)), "deadline_change_reason": "перенос"},
        format="json",
    )
    assert r.status_code == 200
    assert recipients_of("task_deadline_changed") == {world.emp_it.pk, world.emp_it2.pk}
    assert "перенос" in Notification.objects.filter(type="task_deadline_changed").first().body


@pytest.mark.django_db
def test_notify_comment_participants_without_author(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, co_assignee_ids=[world.emp_it2.pk])
    client_for(world.head_it).post(
        f"{T}{t.pk}/watchers/", {"user_ids": [str(world.observer.pk)]}, format="json"
    )
    Notification.objects.all().delete()
    r = client_for(world.emp_it).post(f"{T}{t.pk}/comments/", {"body": "Готово"}, format="json", **idem())
    assert r.status_code == 201
    got = recipients_of("task_comment")
    assert world.emp_it.pk not in got  # автор
    assert {world.head_it.pk, world.emp_it2.pk, world.observer.pk} <= got
    assert world.emp_acc.pk not in got and world.emp_legal.pk not in got


@pytest.mark.django_db
def test_notify_review_requested_and_returned_and_status_changed(world):
    t = new_task(world, world.head_it, world.it, world.emp_it, requires_review=True)
    client_for(world.head_it).post(
        f"{T}{t.pk}/watchers/", {"user_ids": [str(world.observer.pk)]}, format="json"
    )
    _transition(world.emp_it, t, "start")
    Notification.objects.all().delete()
    _transition(world.emp_it, t, "submit")
    t.refresh_from_db()
    reviewer = t.reviewer or world.head_it
    assert recipients_of("task_review_requested") == {reviewer.pk}
    assert world.emp_it.pk not in recipients_of("task_review_requested")
    # return -> только исполнитель
    Notification.objects.all().delete()
    _transition(reviewer, t, "return", reason="Доработать")
    assert recipients_of("task_returned") == {world.emp_it.pk}
    assert recipients_of("task_status_changed") == set()
    # pause / resume -> исполнитель, постановщик, наблюдатели, кроме автора
    Notification.objects.all().delete()
    assert _transition(world.emp_it, t, "pause", reason="сам").status_code == 403  # pause только менеджер
    assert _transition(world.head_it, t, "pause", reason="жду данные").status_code == 200
    got = recipients_of("task_status_changed")
    assert world.head_it.pk not in got  # автор действия
    assert {world.emp_it.pk, world.observer.pk} <= got
    assert world.emp_acc.pk not in got
    # approve -> исполнитель получает
    _transition(world.head_it, t, "resume")
    _transition(world.emp_it, t, "submit")
    Notification.objects.all().delete()
    assert _transition(reviewer, t, "approve").status_code == 200
    assert world.emp_it.pk in recipients_of("task_status_changed")
    assert reviewer.pk not in recipients_of("task_status_changed")


@pytest.mark.django_db
def test_notify_deadline_soon_and_overdue_recipients(world):
    from apps.tasks.tasks import mark_overdue, send_deadline_reminders

    t = new_task(world, world.head_it, world.it, world.emp_it, co_assignee_ids=[world.emp_it2.pk])
    now = timezone.now()
    Task.objects.filter(pk=t.pk).update(
        remind_at=now - dt.timedelta(minutes=1), deadline=now + dt.timedelta(hours=20)
    )
    Notification.objects.all().delete()
    assert send_deadline_reminders() == 1
    assert recipients_of("task_deadline_soon") == {world.emp_it.pk, world.emp_it2.pk}
    Task.objects.filter(pk=t.pk).update(deadline=now - dt.timedelta(minutes=5), status="in_progress")
    Notification.objects.all().delete()
    assert mark_overdue() == 1
    over = recipients_of("task_overdue")
    assert world.emp_it.pk in over and world.head_it.pk in over
    assert world.emp_acc.pk not in over and world.director.pk not in over
    # неактивный исполнитель не получает
    t2 = new_task(world, world.head_it, world.it, world.emp_it2)
    Task.objects.filter(pk=t2.pk).update(deadline=now - dt.timedelta(minutes=5), status="in_progress")
    world.emp_it2.is_active = False
    world.emp_it2.save()
    Notification.objects.all().delete()
    mark_overdue()
    assert world.emp_it2.pk not in recipients_of("task_overdue")


@pytest.mark.django_db
def test_notify_document_uploaded_audience_respects_access(world):
    # internal-документ IT: сотрудники IT и директор, но не бухгалтерия/юристы
    _doc(client_for(world.head_it), world.cat_it, title="Инструкция IT")
    got = recipients_of("document_uploaded")
    assert {world.emp_it.pk, world.emp_it2.pk} <= got
    assert world.head_it.pk not in got
    assert world.emp_acc.pk not in got and world.emp_legal.pk not in got
    # confidential payroll: IT, юристы и даже наблюдатель/sa не получают
    Notification.objects.all().delete()
    _doc(client_for(world.head_acc), world.cat_payroll, title="Ведомость")
    got = recipients_of("document_uploaded")
    assert not got & {world.emp_it.pk, world.emp_legal.pk, world.head_it.pk, world.observer.pk, world.sa.pk}
    assert world.director.pk in got
    # новая версия - те же правила
    doc = _doc(client_for(world.head_acc), world.cat_payroll, title="Ведомость2")
    Notification.objects.all().delete()
    r = client_for(world.head_acc).post(
        f"{D}{doc['id']}/versions/", {"file": pdf_file("v2.pdf")}, format="multipart"
    )
    assert r.status_code == 201
    assert not recipients_of("document_uploaded") & {world.emp_it.pk, world.emp_legal.pk, world.sa.pk}


@pytest.mark.django_db
def test_notify_event_invited_and_reminder(world):
    from apps.calendar_events.tasks import send_event_reminders

    start = timezone.now() + dt.timedelta(minutes=20)
    r = client_for(world.head_it).post(
        "/api/v1/calendar/events/",
        {
            "title": "Совещание",
            "event_type": "meeting",
            "start_at": iso(start),
            "end_at": iso(start + dt.timedelta(hours=1)),
            "visibility": "participants",
            "participant_ids": [str(world.emp_it.pk), str(world.emp_it2.pk)],
            "remind_minutes_before": 30,
        },
        format="json",
        **idem(),
    )
    assert r.status_code == 201, r.content
    assert recipients_of("event_invited") == {world.emp_it.pk, world.emp_it2.pk}
    send_event_reminders()
    # участники и организатор
    assert recipients_of("event_reminder") == {world.emp_it.pk, world.emp_it2.pk, world.head_it.pk}
    assert world.emp_acc.pk not in recipients_of("event_reminder")


@pytest.mark.django_db
def test_notifications_are_private_to_recipient(world):
    new_task(world, world.head_it, world.it, world.emp_it)
    mine = client_for(world.emp_it).get("/api/v1/notifications/").json()
    other = client_for(world.emp_it2).get("/api/v1/notifications/").json()
    assert mine["count"] >= 1 and other["count"] == 0
    nid = mine["results"][0]["id"]
    r = client_for(world.emp_it2).post("/api/v1/notifications/read/", {"ids": [nid]}, format="json")
    assert r.json()["updated"] == 0
    assert not Notification.objects.get(pk=nid).is_read


# ------------------------------------------------------------------ idempotency
@pytest.mark.django_db
def test_task_create_idempotency_replay_header_conflict_and_isolation(world):
    key = str(uuid.uuid4())
    body = {"title": "Идемпотентная", "department_id": str(world.it.pk)}
    c = client_for(world.head_it)
    r1 = c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    r2 = c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    assert r2.headers.get("Idempotent-Replayed") == "true"
    assert Task.objects.filter(title="Идемпотентная").count() == 1
    # тот же ключ, другое тело -> 409
    r3 = c.post(T, {**body, "title": "Другая"}, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r3.status_code == 409 and r3.json()["error"]["code"] == "idempotency_conflict"
    # ключ другого пользователя не создаёт повтор (изоляция)
    r4 = client_for(world.director).post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert r4.status_code == 201 and r4.json()["id"] != r1.json()["id"]
    # без ключа и с не-UUID - 400
    assert c.post(T, body, format="json").json()["error"]["code"] == "idempotency_key_required"
    assert c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY="bad key!").status_code == 400


@pytest.mark.django_db
def test_avatar_upload_forbidden_for_foreign_user_png(world):
    r = client_for(world.emp_it).post(
        f"{U}{world.emp_it2.pk}/avatar/",
        {"file": SimpleUploadedFile("a.png", png_bytes())},
        format="multipart",
    )
    assert r.status_code == 403


@pytest.mark.django_db
def test_make_user_helper_inactive_cannot_login(world):
    u = make_user("gone@corp.kg", "employee", world.it, is_active=False)
    r = client_for().post(
        "/api/v1/auth/login/", {"email": u.email, "password": "Str0ng-Pass-123"}, format="json"
    )
    assert r.status_code in (401, 403)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad",
    [
        "not-a-uuid",
        "12345678",
        "a" * 40,
        "6ba7b810-9dad-11d1-80b4-00c04fd430c8",  # UUID v1
        "6ba7b811-9dad-31d1-80b4-00c04fd430c8",  # UUID v3
        "00000000-0000-0000-0000-000000000000",
        "f47ac10b58cc4372a5670e02b2c3d479",  # без дефисов
    ],
)
def test_idempotency_key_must_be_uuid_v4(world, bad):
    body = {"title": "UUID", "department_id": str(world.it.pk)}
    r = client_for(world.head_it).post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=bad)
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "validation_error" and "Idempotency-Key" in err["details"]
    assert not Task.objects.filter(title="UUID").exists()


@pytest.mark.django_db
def test_idempotency_key_valid_uuid_v4_accepted_and_uppercase(world):
    body = {"title": "UUID ok", "department_id": str(world.it.pk)}
    c = client_for(world.head_it)
    r = c.post(T, body, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert r.status_code == 201
    r = c.post(T, {**body, "title": "UUID up"}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()).upper())
    assert r.status_code == 201


@pytest.mark.django_db
def test_idempotency_key_missing_where_required(world):
    r = client_for(world.head_it).post(T, {"title": "x", "department_id": str(world.it.pk)}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "idempotency_key_required"
