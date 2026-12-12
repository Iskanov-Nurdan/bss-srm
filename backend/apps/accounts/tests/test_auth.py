import pytest
from django.conf import settings
from rest_framework_simplejwt.tokens import RefreshToken

from tests.helpers import PASSWORD, client_for, make_user

LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/refresh/"
LOGOUT = "/api/v1/auth/logout/"


def login(client, email, password=PASSWORD):
    return client.post(LOGIN, {"email": email, "password": password}, format="json")


def csrf_headers(client, resp):
    token = resp.cookies["csrftoken"].value
    return {"HTTP_X_CSRFTOKEN": token}


@pytest.mark.django_db
def test_login_success_sets_cookies(world, anon):
    r = login(anon, "director@corp.kg")
    assert r.status_code == 200
    body = r.json()
    assert body["access"] and body["access_expires_at"].endswith("Z")
    assert body["user"]["role"]["code"] == "director"
    from apps.accounts.catalog import DEFAULT_MATRIX

    assert len(body["user"]["permissions"]) == sum("director" in roles for roles in DEFAULT_MATRIX.values())
    assert body["user"]["role_rank"] == 80
    c = r.cookies[settings.AUTH_COOKIE_NAME]
    assert c["httponly"] and c["samesite"] == "Strict" and c["path"] == "/api/v1/auth/"
    assert not c["secure"]  # AUTH_COOKIE_SECURE=false в тестах
    assert "csrftoken" in r.cookies


@pytest.mark.django_db
def test_login_errors(world, anon):
    r = login(anon, "director@corp.kg", "wrong")
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"
    r = login(anon, "nobody@corp.kg")
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"
    r = anon.post(LOGIN, {"email": "x"}, format="json")
    assert r.status_code == 400 and "password" in r.json()["error"]["details"]


@pytest.mark.django_db
def test_login_disabled_only_after_correct_password(world, anon):
    world.emp_it.is_active = False
    world.emp_it.save()
    assert login(anon, "emp.it@corp.kg", "bad").json()["error"]["code"] == "invalid_credentials"
    assert login(anon, "emp.it@corp.kg").json()["error"]["code"] == "account_disabled"


@pytest.mark.django_db
def test_email_failure_throttle_and_reset(world, anon):
    for _ in range(10):
        assert login(anon, "emp.it@corp.kg", "bad").status_code == 401
    r = login(anon, "emp.it@corp.kg")
    assert r.status_code == 429 and r.json()["error"]["code"] == "throttled"
    assert "retry_after" in r.json()["error"]["details"]


@pytest.mark.django_db
def test_foreign_failures_do_not_lock_the_owner(world, anon):
    for _ in range(10):
        login(anon, "emp.it@corp.kg", "bad")
    r = anon.post(
        LOGIN, {"email": "emp.it@corp.kg", "password": PASSWORD}, format="json", REMOTE_ADDR="203.0.113.7"
    )
    assert r.status_code == 200, r.content


@pytest.mark.django_db
def test_email_total_limit_stops_distributed_guessing(world, anon, settings):
    settings.THROTTLE_RATES = {**settings.THROTTLE_RATES, "login_email_total_fail": (3, 3600)}
    for i in range(3):
        body = {"email": "emp.it@corp.kg", "password": "bad"}
        assert anon.post(LOGIN, body, format="json", REMOTE_ADDR=f"203.0.113.{i}").status_code == 401
    assert login(anon, "emp.it@corp.kg").status_code == 429


@pytest.mark.django_db
def test_login_failed_audit_and_no_password(world, anon):
    from apps.audit.models import AuditLog

    login(anon, "emp.it@corp.kg", "SuperSecret-1")
    row = AuditLog.objects.get(action="auth.login_failed")
    assert "SuperSecret-1" not in str(row.changes)


@pytest.mark.django_db
def test_ip_throttle_login_429_not_audited(world, anon, settings):
    from apps.audit.models import AuditLog

    settings.THROTTLE_RATES = {**settings.THROTTLE_RATES, "login_ip": (2, 60)}
    for _ in range(2):
        login(anon, "emp.it@corp.kg", "bad")
    before = AuditLog.objects.filter(action="auth.login_failed").count()
    r = login(anon, "emp.it@corp.kg", "bad")
    assert r.status_code == 429
    assert AuditLog.objects.filter(action="auth.login_failed").count() == before


@pytest.mark.django_db
def test_throttle_distinguishes_clients_behind_proxy(world, anon, settings):
    settings.THROTTLE_RATES = {**settings.THROTTLE_RATES, "login_ip": (1, 60)}
    r1 = anon.post(LOGIN, {"email": "a@a.kg", "password": "x"}, format="json", HTTP_X_FORWARDED_FOR="1.1.1.1")
    r2 = anon.post(LOGIN, {"email": "a@a.kg", "password": "x"}, format="json", HTTP_X_FORWARDED_FOR="2.2.2.2")
    r3 = anon.post(LOGIN, {"email": "a@a.kg", "password": "x"}, format="json", HTTP_X_FORWARDED_FOR="1.1.1.1")
    assert (r1.status_code, r2.status_code, r3.status_code) == (401, 401, 429)


@pytest.mark.django_db
def test_me_requires_auth_and_expired_token(world, anon):
    assert anon.get("/api/v1/auth/me/").json()["error"]["code"] == "not_authenticated"
    c = client_for()
    c.credentials(HTTP_AUTHORIZATION="Bearer garbage")
    r = c.get("/api/v1/auth/me/")
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_invalid"
    # истёкший access
    token = RefreshToken.for_user(world.director).access_token
    token.set_exp(lifetime=-__import__("datetime").timedelta(seconds=10))
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert c.get("/api/v1/auth/me/").json()["error"]["code"] == "token_invalid"


@pytest.mark.django_db
def test_me_shape_and_patch(world, api):
    c = api(world.head_it)
    me = c.get("/api/v1/auth/me/").json()
    assert me["department"]["code"] == "it"
    assert me["managed_department_ids"] == [str(world.it.pk)]
    assert me["organization"]["timezone"] == "Asia/Bishkek"
    assert me["organization"]["workday_start"] == "09:00"
    r = c.patch(
        "/api/v1/auth/me/",
        {"email_notifications": False, "phone": "+996555000111", "role": "director", "email": "x@x.kg"},
        format="json",
    )
    assert r.status_code == 200
    assert r.json()["email_notifications"] is False and r.json()["role"]["code"] == "department_head"
    world.head_it.refresh_from_db()
    assert world.head_it.email == "head.it@corp.kg" and world.head_it.profile.phone == "+996555000111"


@pytest.mark.django_db
def test_must_change_password_gate(world, api):
    u = make_user("temp@corp.kg", "employee", world.it, must_change_password=True)
    c = api(u)
    assert c.get("/api/v1/auth/me/").status_code == 200
    assert c.get("/api/v1/organization/").status_code == 200
    r = c.get("/api/v1/tasks/")
    assert r.status_code == 403 and r.json()["error"]["code"] == "password_change_required"
    assert c.patch("/api/v1/organization/", {"name": "x"}, format="json").status_code == 403
    r = c.post(
        "/api/v1/auth/change-password/",
        {"current_password": PASSWORD, "new_password": "N3w-strong-pass-77"},
        format="json",
    )
    assert r.status_code == 204
    assert c.get("/api/v1/tasks/").status_code == 200


@pytest.mark.django_db
def test_change_password_validation(world, api):
    c = api(world.emp_it)
    r = c.post(
        "/api/v1/auth/change-password/", {"current_password": "bad", "new_password": "123"}, format="json"
    )
    assert r.status_code == 400
    d = r.json()["error"]["details"]
    assert d["current_password"] == ["Неверный пароль."]
    r = c.post(
        "/api/v1/auth/change-password/",
        {"current_password": PASSWORD, "new_password": "short"},
        format="json",
    )
    assert "new_password" in r.json()["error"]["details"]


@pytest.mark.django_db
def test_refresh_rotation_grace_and_csrf(world, anon):
    r = login(anon, "emp.it@corp.kg")
    old = r.cookies[settings.AUTH_COOKIE_NAME].value
    hdr = csrf_headers(anon, r)
    # без CSRF
    c2 = client_for(csrf=True)
    c2.cookies[settings.AUTH_COOKIE_NAME] = old
    r0 = c2.post(REFRESH, {}, format="json")
    assert r0.status_code == 403 and r0.json()["error"]["code"] == "csrf_failed"
    # с CSRF
    c2.cookies["csrftoken"] = hdr["HTTP_X_CSRFTOKEN"]
    r1 = c2.post(REFRESH, {}, format="json", **hdr)
    assert r1.status_code == 200
    new1 = r1.cookies[settings.AUTH_COOKIE_NAME].value
    assert new1 != old and r1.json()["access"]
    # повтор старого в пределах окна -> тот же новый refresh
    c3 = client_for(csrf=True)
    c3.cookies[settings.AUTH_COOKIE_NAME] = old
    c3.cookies["csrftoken"] = hdr["HTTP_X_CSRFTOKEN"]
    r2 = c3.post(REFRESH, {}, format="json", **hdr)
    assert r2.status_code == 200 and r2.cookies[settings.AUTH_COOKIE_NAME].value == new1
    # после окна -> 401
    from apps.common.utils import redis_client

    redis_client().flushdb()
    c3.cookies[settings.AUTH_COOKIE_NAME] = old
    r3 = c3.post(REFRESH, {}, format="json", **hdr)
    assert r3.status_code == 401 and r3.json()["error"]["code"] == "refresh_invalid"


@pytest.mark.django_db
def test_refresh_without_cookie_and_origin_csrf(world, anon):
    r = login(anon, "emp.it@corp.kg")
    hdr = csrf_headers(anon, r)
    c = client_for(csrf=True)
    c.cookies["csrftoken"] = hdr["HTTP_X_CSRFTOKEN"]
    r = c.post(REFRESH, {}, format="json", **hdr)
    assert r.status_code == 401 and r.json()["error"]["code"] == "refresh_invalid"
    # Origin dev-фронта проходит
    r = c.post(REFRESH, {}, format="json", HTTP_ORIGIN="http://localhost:5173", **hdr)
    assert r.status_code == 401  # не 403: CSRF пройден
    r = c.post(REFRESH, {}, format="json", HTTP_ORIGIN="http://evil.example", **hdr)
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"


@pytest.mark.django_db
def test_refresh_inactive_user_and_logout(world, anon):
    r = login(anon, "emp.it@corp.kg")
    hdr = csrf_headers(anon, r)
    old = r.cookies[settings.AUTH_COOKIE_NAME].value
    c = client_for(csrf=True)
    c.cookies[settings.AUTH_COOKIE_NAME] = old
    c.cookies["csrftoken"] = hdr["HTTP_X_CSRFTOKEN"]
    r = c.post(LOGOUT, {}, format="json", **hdr)
    assert r.status_code == 204
    r = c.post(REFRESH, {}, format="json", **hdr)
    assert r.status_code == 401 and r.json()["error"]["code"] == "refresh_invalid"
    # logout без валидной cookie тоже 204
    c4 = client_for(csrf=True)
    c4.cookies["csrftoken"] = hdr["HTTP_X_CSRFTOKEN"]
    assert c4.post(LOGOUT, {}, format="json", **hdr).status_code == 204
    # logout без CSRF -> 403
    assert client_for(csrf=True).post(LOGOUT, {}, format="json").status_code == 403


@pytest.mark.django_db
def test_ws_ticket(world, api):
    r = api(world.emp_it).post("/api/v1/auth/ws-ticket/", {}, format="json")
    assert r.status_code == 201 and r.json()["expires_in"] == 60 and r.json()["ticket"]
    assert client_for().post("/api/v1/auth/ws-ticket/", {}, format="json").status_code == 401
