"""Idempotency-Key (ARCHITECTURE §14).

Строка ключа вставляется в той же транзакции, что и действие; ответ дописывается в конце.
Сохраняются только 2xx-ответы: при не-2xx или исключении транзакция откатывается вместе с ключом.
"""

import hashlib
import json
import re
import uuid

from django.db import IntegrityError, OperationalError, connection, transaction
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from .exceptions import ApiError
from .files import get_sha256
from .models import IdempotencyKey

_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.IGNORECASE)


def is_valid_key(key):
    """Контракт §0.5: Idempotency-Key - UUID v4 (канонический вид с дефисами)."""
    if not _UUID_RE.fullmatch(key):
        return False
    try:
        return uuid.UUID(key).version == 4
    except ValueError:
        return False


def hash_request(request):
    data = request.data
    payload = {}
    if hasattr(data, "lists"):
        for k, v in data.lists():
            payload[k] = list(v)
    else:
        payload = data
    files = {}
    for name, flist in getattr(request, "FILES", request._request.FILES).lists():
        files[name] = [get_sha256(f) for f in flist]
    raw = json.dumps({"d": payload, "f": files}, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _replay(rec, req_hash):
    if rec.request_hash != req_hash:
        raise ApiError(409, "idempotency_conflict", "Этот ключ уже использован с другим запросом.")
    resp = Response(rec.response_body, status=rec.response_status)
    resp["Idempotent-Replayed"] = "true"
    return resp


def _is_lock_timeout(exc):
    cause = exc.__cause__
    return cause is not None and cause.__class__.__name__ in ("LockNotAvailable", "QueryCanceled")


def run_idempotent(request, endpoint, handler, *, required=False):
    """handler() -> Response. Возвращает Response (возможно, воспроизведённый)."""
    key = request.headers.get("Idempotency-Key")
    if not key:
        if required:
            raise ApiError(400, "idempotency_key_required", "Требуется заголовок Idempotency-Key.")
        return handler()
    if not is_valid_key(key):
        raise ApiError(
            400,
            "validation_error",
            "Проверьте введённые данные",
            {"Idempotency-Key": ["Ключ должен быть UUID v4."]},
        )

    user = request.user
    req_hash = hash_request(request)

    existing = IdempotencyKey.objects.filter(user=user, endpoint=endpoint, key=key).first()
    if existing and existing.response_status is not None:
        return _replay(existing, req_hash)

    with transaction.atomic():
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute("SET LOCAL lock_timeout = '10s'")
                rec = IdempotencyKey.objects.create(
                    user=user, endpoint=endpoint, key=key, request_hash=req_hash
                )
        except IntegrityError:
            rec = None
        except OperationalError as e:
            if _is_lock_timeout(e):
                raise ApiError(409, "request_in_progress", "Запрос с этим ключом ещё выполняется.")
            raise
        if rec is None:
            existing = IdempotencyKey.objects.filter(user=user, endpoint=endpoint, key=key).first()
            if existing is None or existing.response_status is None:
                raise ApiError(409, "request_in_progress", "Запрос с этим ключом ещё выполняется.")
            return _replay(existing, req_hash)
        with connection.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = DEFAULT")

        response = handler()
        if 200 <= response.status_code < 300:
            body = json.loads(JSONRenderer().render(response.data)) if response.data is not None else None
            rec.response_status = response.status_code
            rec.response_body = body
            rec.save(update_fields=["response_status", "response_body"])
        else:
            transaction.set_rollback(True)
        return response
