"""Обёртка над default_storage (S3/MinIO) и потоковая отдача файлов."""

import logging
from urllib.parse import quote

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import connection
from django.http import StreamingHttpResponse

from .exceptions import ApiError
from .utils import redis_client

logger = logging.getLogger(__name__)
CHUNK = 64 * 1024


def put(key, fileobj):
    fileobj.seek(0)
    saved = default_storage.save(key, fileobj)
    if saved != key:
        default_storage.delete(saved)
        raise RuntimeError("Storage returned unexpected key")
    return key


def open_stream(key):
    return default_storage.open(key, "rb")


def delete(key):
    try:
        default_storage.delete(key)
    except Exception:  # noqa: BLE001 - ошибки удаления только логируются
        logger.exception("Failed to delete object %s", key)


def exists(key):
    return default_storage.exists(key)


class UploadGuard:
    """Компенсация: объекты, записанные в S3 до atomic, удаляются при ошибке/откате."""

    def __init__(self):
        self.keys = []
        self._discarded = False

    def put(self, key, fileobj):
        put(key, fileobj)
        self.keys.append(key)

    def discard(self):
        if self._discarded:
            return
        self._discarded = True
        for key in self.keys:
            delete(key)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.discard()
        return False


def content_disposition(kind, filename):
    return f"{kind}; filename*=UTF-8''{quote(filename, safe='')}"


def _slot_key(user_id):
    return f"downloads:{user_id}"


def acquire_download_slot(user_id):
    limit = settings.MAX_CONCURRENT_DOWNLOADS
    r = redis_client()
    key = _slot_key(user_id)
    n = r.incr(key)
    r.expire(key, 300)
    if n > limit:
        r.decr(key)
        raise ApiError(
            429,
            "throttled",
            "Слишком много одновременных скачиваний.",
            {"retry_after": 5},
            {"Retry-After": "5"},
        )


def release_download_slot(user_id):
    try:
        r = redis_client()
        key = _slot_key(user_id)
        if r.decr(key) <= 0:
            r.delete(key)
    except Exception:  # noqa: BLE001
        logger.exception("release slot failed")


def stream_file(*, user_id, key, filename, mime, size, inline=False):
    """Права и аудит должны быть выполнены ДО вызова. Занимает слот скачивания и стримит из S3."""
    acquire_download_slot(user_id)
    try:
        fh = open_stream(key)
    except Exception:
        release_download_slot(user_id)
        raise ApiError(404, "not_found", "Файл не найден в хранилище.")

    def gen():
        try:
            while True:
                chunk = fh.read(CHUNK)
                if not chunk:
                    break
                yield chunk
        finally:
            try:
                fh.close()
            finally:
                release_download_slot(user_id)

    # соединение с БД не удерживаем на время стрима (вне atomic-блока, например в тестах)
    if not connection.in_atomic_block:
        connection.close()
    resp = StreamingHttpResponse(gen(), content_type=mime)
    resp["Content-Length"] = str(size)
    resp["Content-Disposition"] = content_disposition("inline" if inline else "attachment", filename)
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    if inline:
        resp["Content-Security-Policy"] = "sandbox"
    return resp
