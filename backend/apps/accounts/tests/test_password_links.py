"""CORE-07: сброс пароля по почте и приглашения."""

import datetime as dt
import re
from unittest import mock

import pytest
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core import mail

from apps.accounts.models import User
from apps.audit.models import AuditLog
from tests.helpers import PASSWORD

pytestmark = pytest.mark.django_db
RESET, CONFIRM = "/api/v1/auth/password-reset/", "/api/v1/auth/password-reset/confirm/"
NEW = "Novyi-Parol-2026"


def at(moment):
    """Часы генератора ссылок."""
    now = dt.datetime.fromisoformat(moment)
    return mock.patch.object(PasswordResetTokenGenerator, "_now", lambda self: now)


def _link(message):
    uid, token = re.search(r"/set-password#uid=([^&\s]+)&token=(\S+)", message.body).groups()
    return {"uid": uid, "token": token}


def _request(anon, capture, email):
    with capture(execute=True):
        return anon.post(RESET, {"email": email}, format="json")


def _confirm(anon, link, password=NEW):
    return anon.post(CONFIRM, {**link, "new_password": password}, format="json")


def _login(anon, email, password):
    return anon.post("/api/v1/auth/login/", {"email": email, "password": password}, format="json")


def test_reset_flow_is_single_use_and_drops_sessions(anon, world, django_capture_on_commit_callbacks):
    email = world.emp_it.email
    assert _login(anon, email, PASSWORD).status_code == 200  # есть открытая сессия
    assert _request(anon, django_capture_on_commit_callbacks, email.upper()).status_code == 202
    assert mail.outbox[0].to == [email]
    link = _link(mail.outbox[0])
    weak = _confirm(anon, link, "123")
    assert weak.status_code == 400 and "new_password" in weak.json()["error"]["details"]
    assert _confirm(anon, link).status_code == 204
    assert _login(anon, email, PASSWORD).status_code == 401
    again = _confirm(anon, link, "Drugoi-Parol-2026")
    assert again.status_code == 400 and again.json()["error"]["code"] == "link_invalid"
    csrf = anon.cookies["csrftoken"].value
    assert anon.post("/api/v1/auth/refresh/", HTTP_X_CSRFTOKEN=csrf).status_code == 401
    assert _login(anon, email, NEW).status_code == 200
    log = AuditLog.objects.get(action="auth.password_set_by_link")
    assert log.changes == {"kind": "reset"} and link["token"] not in str(log.changes)


def test_unknown_and_inactive_emails_look_the_same(anon, world, django_capture_on_commit_callbacks):
    User.objects.filter(pk=world.emp_acc.pk).update(is_active=False)
    known = _request(anon, django_capture_on_commit_callbacks, world.emp_it.email)
    for email in ("nobody@corp.kg", world.emp_acc.email):
        res = _request(anon, django_capture_on_commit_callbacks, email)
        assert (res.status_code, res.content) == (known.status_code, known.content)
    assert [m.to for m in mail.outbox] == [[world.emp_it.email]]


def test_letters_per_address_are_limited(anon, world, django_capture_on_commit_callbacks):
    for _ in range(5):
        assert _request(anon, django_capture_on_commit_callbacks, world.emp_it.email).status_code == 202
    assert len(mail.outbox) == 3


def test_link_expires_and_dies_on_login_email_change_or_deactivation(
    anon, world, django_capture_on_commit_callbacks
):
    user = world.emp_it

    def fresh():
        from django.core.cache import cache

        cache.clear()
        mail.outbox.clear()
        _request(anon, django_capture_on_commit_callbacks, User.objects.get(pk=user.pk).email)
        return _link(mail.outbox[0])

    with at("2026-12-12 10:00:00"):
        link = fresh()
    with at("2026-12-12 11:00:30"):
        assert _confirm(anon, link).status_code == 400
    link = fresh()
    assert _login(anon, user.email, PASSWORD).status_code == 200
    assert _confirm(anon, link).status_code == 400
    link = fresh()
    User.objects.filter(pk=user.pk).update(email="changed@corp.kg")
    assert _confirm(anon, link).status_code == 400
    link = fresh()
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert _confirm(anon, link).status_code == 400


def test_broken_or_foreign_link(anon, world, django_capture_on_commit_callbacks):
    _request(anon, django_capture_on_commit_callbacks, world.emp_it.email)
    _request(anon, django_capture_on_commit_callbacks, world.emp_acc.email)
    mine, other = _link(mail.outbox[0]), _link(mail.outbox[1])
    for bad in (
        {"uid": "!!!", "token": "x"},
        {"uid": "0000", "token": "x-y"},
        {"uid": mine["uid"], "token": "abc"},
        {"uid": other["uid"], "token": mine["token"]},
    ):
        assert _confirm(anon, bad).status_code == 400
    assert _confirm(anon, {"uid": mine["uid"]}).status_code == 400


def _new_user(api, world, capture, **extra):
    body = {
        "email": "novyi@corp.kg",
        "first_name": "Новый",
        "last_name": "Сотрудник",
        "department_id": str(world.it.pk),
        "role": "employee",
        **extra,
    }
    with capture(execute=True):
        return api(world.director).post("/api/v1/users/", body, format="json")


def test_create_without_password_sends_invite(api, anon, world, django_capture_on_commit_callbacks):
    res = _new_user(api, world, django_capture_on_commit_callbacks)
    assert res.status_code == 201 and res.json()["invite_pending"] is True
    assert mail.outbox[0].to == ["novyi@corp.kg"]
    assert _login(anon, "novyi@corp.kg", "").status_code in (400, 401)
    assert _confirm(anon, _link(mail.outbox[0])).status_code == 204
    login = _login(anon, "novyi@corp.kg", NEW)
    assert login.status_code == 200 and login.json()["user"]["must_change_password"] is False
    url = f"/api/v1/users/{res.json()['id']}/"
    assert api(world.director).get(url).json()["invite_pending"] is False
    late = api(world.director).post(f"{url}invite/")
    assert late.status_code == 409 and late.json()["error"]["code"] == "already_accepted"


def test_create_with_password_keeps_old_behaviour(api, world, django_capture_on_commit_callbacks):
    res = _new_user(api, world, django_capture_on_commit_callbacks, password="Vremennyi-2026")
    assert res.status_code == 201 and mail.outbox == []
    assert User.objects.get(pk=res.json()["id"]).must_change_password is True


def test_invite_lives_three_days_and_can_be_resent(api, anon, world, django_capture_on_commit_callbacks):
    with at("2026-12-12 10:00:00"):
        uid = _new_user(api, world, django_capture_on_commit_callbacks).json()["id"]
    link = _link(mail.outbox[0])
    with at("2026-12-15 10:01:00"):
        assert _confirm(anon, link).status_code == 400
    url = f"/api/v1/users/{uid}/invite/"
    assert api(world.emp_it).post(url).status_code == 403
    assert api(world.head_it).post(url).status_code == 403
    with django_capture_on_commit_callbacks(execute=True):
        assert api(world.director).post(url).status_code == 204
    assert _confirm(anon, _link(mail.outbox[1])).status_code == 204


def test_invite_respects_rank(api, world):
    User.objects.filter(pk=world.sa.pk).update(password="!")
    assert api(world.director).post(f"/api/v1/users/{world.sa.pk}/invite/").status_code == 403
