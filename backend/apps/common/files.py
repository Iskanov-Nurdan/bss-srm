"""Валидация загружаемых файлов: расширение, magic-MIME, структура OOXML/ODF, лимиты zip, изображения.

Размер и sha256 считаются за один проход чтения.
"""

import hashlib
import os
import warnings
import zipfile
from dataclasses import dataclass

import magic
from django.conf import settings
from PIL import Image

from .exceptions import ApiError

Image.MAX_IMAGE_PIXELS = 40_000_000

CHUNK = 64 * 1024
OOXML_EXT = {"docx", "xlsx", "pptx"}
ODF_EXT = {"odt", "ods"}
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}
ZIP_MAX_ENTRIES = 2000
ZIP_MAX_UNPACKED = 200 * 1024 * 1024

_OLE = {
    "application/CDFV2",
    "application/x-ole-storage",
    "application/vnd.ms-office",
    "application/CDFV2-corrupt",
    "application/octet-stream",
}


@dataclass(frozen=True)
class AllowedType:
    magic: frozenset
    canonical: str


def _t(canonical, *magics):
    return AllowedType(frozenset(magics), canonical)


ZIPISH = ("application/zip", "application/octet-stream", "application/x-zip-compressed")

# Явная таблица: расширение -> допустимые magic-MIME -> канонический MIME для ответа.
# zip и 7z в MVP исключены (нельзя проверить содержимое без антивируса).
ALLOWED_TYPES = {
    "pdf": _t("application/pdf", "application/pdf"),
    "doc": _t("application/msword", "application/msword", "application/vnd.ms-word", *_OLE),
    "docx": _t(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        *ZIPISH,
    ),
    "xls": _t("application/vnd.ms-excel", "application/vnd.ms-excel", *_OLE),
    "xlsx": _t(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        *ZIPISH,
    ),
    "ppt": _t("application/vnd.ms-powerpoint", "application/vnd.ms-powerpoint", *_OLE),
    "pptx": _t(
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        *ZIPISH,
    ),
    "odt": _t("application/vnd.oasis.opendocument.text", "application/vnd.oasis.opendocument.text", *ZIPISH),
    "ods": _t(
        "application/vnd.oasis.opendocument.spreadsheet",
        "application/vnd.oasis.opendocument.spreadsheet",
        *ZIPISH,
    ),
    "txt": _t("text/plain", "text/plain"),
    "csv": _t("text/csv", "text/plain", "text/csv", "application/csv"),
    "rtf": _t("application/rtf", "text/rtf", "application/rtf", "text/plain"),
    "png": _t("image/png", "image/png"),
    "jpg": _t("image/jpeg", "image/jpeg"),
    "jpeg": _t("image/jpeg", "image/jpeg"),
    "gif": _t("image/gif", "image/gif"),
    "webp": _t("image/webp", "image/webp"),
}

# Единый список MIME предпросмотра (документы и вложения задач)
PREVIEWABLE_MIME = frozenset(["application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"])


def allowed_extensions():
    return list(settings.ALLOWED_EXTENSIONS_DISPLAY_ORDER)


def can_preview(mime_type, size):
    return mime_type in PREVIEWABLE_MIME and size <= settings.PREVIEW_MAX_SIZE_MB * 1024 * 1024


@dataclass
class UploadInfo:
    filename: str
    ext: str
    size: int
    sha256: str
    mime: str  # канонический


def get_extension(filename):
    return os.path.splitext(filename or "")[1].lstrip(".").lower()


def sanitize_filename(name):
    name = os.path.basename((name or "file").replace("\\", "/")).strip() or "file"
    return name[:255]


def _unsupported(msg="Этот тип файла не разрешён."):
    return ApiError(415, "unsupported_file_type", msg)


def _check_zip(f, ext):
    try:
        f.seek(0)
        with zipfile.ZipFile(f) as zf:
            infos = zf.infolist()
            if len(infos) > ZIP_MAX_ENTRIES:
                raise _unsupported("Файл повреждён или слишком сложен.")
            if sum(i.file_size for i in infos) > ZIP_MAX_UNPACKED:
                raise _unsupported("Файл повреждён или слишком сложен.")
            names = {i.filename for i in infos}
            if ext in OOXML_EXT and "[Content_Types].xml" not in names:
                raise _unsupported("Структура файла не соответствует его расширению.")
            if ext in ODF_EXT and "mimetype" not in names:
                raise _unsupported("Структура файла не соответствует его расширению.")
    except zipfile.BadZipFile:
        raise _unsupported("Файл повреждён или не соответствует расширению.")
    finally:
        f.seek(0)


def _check_image(f):
    try:
        f.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(f)
            img.verify()
        f.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(f)
            img.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise _unsupported("Изображение слишком большое.")
    except Exception:
        raise _unsupported("Файл повреждён или не является изображением.")
    finally:
        f.seek(0)


def scan_stream(f):
    """Один проход: (size, sha256, head)."""
    f.seek(0)
    h = hashlib.sha256()
    size = 0
    head = b""
    while True:
        chunk = f.read(CHUNK)
        if not chunk:
            break
        if not head:
            head = chunk[:8192]
        size += len(chunk)
        h.update(chunk)
    f.seek(0)
    return size, h.hexdigest(), head


def get_sha256(f):
    """sha256 файла с кэшированием на объекте (чтобы не читать файл повторно)."""
    cached = getattr(f, "_crm_sha256", None)
    if cached:
        return cached
    _, digest, _ = scan_stream(f)
    f._crm_sha256 = digest
    return digest


def validate_upload(f, *, max_size_mb=None, images_only=False):
    """Проверяет файл и возвращает UploadInfo. Бросает ApiError 413/415/400."""
    max_mb = max_size_mb if max_size_mb is not None else settings.FILE_MAX_SIZE_MB
    filename = sanitize_filename(getattr(f, "name", "file"))
    ext = get_extension(filename)
    if ext not in ALLOWED_TYPES or (images_only and ext not in IMAGE_EXT):
        raise _unsupported("Этот тип файла не разрешён.")
    if getattr(f, "size", 0) and f.size > max_mb * 1024 * 1024:
        raise ApiError(413, "file_too_large", f"Файл больше {max_mb} МБ.")
    size, digest, head = scan_stream(f)
    if size == 0:
        raise ApiError(400, "validation_error", "Проверьте введённые данные", {"file": ["Файл пуст."]})
    if size > max_mb * 1024 * 1024:
        raise ApiError(413, "file_too_large", f"Файл больше {max_mb} МБ.")
    detected = magic.from_buffer(head, mime=True)
    spec = ALLOWED_TYPES[ext]
    if detected not in spec.magic:
        raise _unsupported("Содержимое файла не соответствует его расширению.")
    if ext in OOXML_EXT or ext in ODF_EXT:
        _check_zip(f, ext)
    if ext in IMAGE_EXT:
        _check_image(f)
    f._crm_sha256 = digest
    return UploadInfo(filename=filename, ext=ext, size=size, sha256=digest, mime=spec.canonical)
