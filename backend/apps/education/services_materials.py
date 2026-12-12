"""Учебные материалы курса или группы: файл (через общий слой хранения) или ссылка."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import permission_denied, validation_error

from .access import can_grade
from .models import LearningMaterial, MaterialKind
from .services_people import _soft_delete


def is_available(material, now=None):
    now = now or timezone.now()
    return material.is_visible and (material.available_from is None or material.available_from <= now)


def shows_content(user, material):
    """Адрес скрытой ссылки виден только тому, у кого есть право изменять материал (без запросов на строку)."""
    if is_available(material):
        return True
    ctx = get_access_context(user)
    if material.group_id:
        return ctx.has_perm_in("education.learning_materials.update", branch_id=material.group.branch_id)
    return ctx.has_perm("education.courses.manage")


def _authorize(actor, material, perm):
    """Материал группы пишет тот, кто ведёт группу; материал курса (каталог общий на организацию) - только право
    управления курсами на уровне организации, не выданное на один филиал."""
    if material.group_id:
        can_grade(actor, material.group, perm)
    elif not get_access_context(actor).has_perm("education.courses.manage"):
        raise permission_denied()


def _check_url(url):
    if not url or not url.lower().startswith(("http://", "https://")):
        raise validation_error({"url": ["Нужна ссылка http:// или https://."]})
    return url


@transaction.atomic
def create_material(actor, owner_group, owner_course, data, upload=None):
    """`upload` - (key, UploadInfo) уже записанного в S3 файла (запись до atomic делает вызывающий)."""
    kind = data["kind"]
    if kind == MaterialKind.FILE and upload is None:
        raise validation_error({"file": ["Приложите файл."]})
    if kind == MaterialKind.LINK and upload is not None:
        raise validation_error({"file": ["К ссылке файл не прикладывается."]})
    url = _check_url(data.get("url")) if kind == MaterialKind.LINK else ""
    material = LearningMaterial(
        group=owner_group,
        course=owner_course,
        title=data["title"].strip(),
        description=data.get("description") or "",
        kind=kind,
        url=url,
        is_visible=data.get("is_visible", False),
        available_from=data.get("available_from"),
        created_by=actor,
    )
    _authorize(actor, material, "education.learning_materials.create")
    if upload:
        key, info = upload
        material.storage_key, material.original_filename = key, info.filename
        material.mime_type, material.size, material.sha256 = info.mime, info.size, info.sha256
    material.save()
    audit.log("learning_material.created", material, actor, {"kind": kind, "visible": material.is_visible})
    return material


@transaction.atomic
def update_material(actor, material, data):
    material = (
        LearningMaterial.objects.select_for_update(of=("self",))
        .select_related("group__branch")
        .get(pk=material.pk)
    )
    _authorize(actor, material, "education.learning_materials.update")
    if "url" in data:
        if material.kind != MaterialKind.LINK:
            raise validation_error({"url": ["Адрес задаётся только у ссылки."]})
        data["url"] = _check_url(data["url"])
    changes = {}
    for f in ("title", "description", "url", "is_visible", "available_from"):
        if f in data and getattr(material, f) != data[f]:
            changes[f] = [str(getattr(material, f)), str(data[f])]
            setattr(material, f, data[f].strip() if f == "title" else data[f])
    if changes:
        material.save()
        audit.log("learning_material.updated", material, actor, changes)
    return material


@transaction.atomic
def archive_material(actor, material):
    material = (
        LearningMaterial.objects.select_for_update(of=("self",))
        .select_related("group__branch")
        .get(pk=material.pk)
    )
    _authorize(actor, material, "education.learning_materials.archive")
    _soft_delete(material, actor)
    audit.log("learning_material.archived", material, actor, {})


def check_download(actor, material):
    """До `available_from` или пока материал скрыт, файл получает только тот, кто вправе его менять."""
    if not is_available(material):
        _authorize(actor, material, "education.learning_materials.update")


def log_download(actor, material):
    audit.log("learning_material.downloaded", material, actor, {"name": material.original_filename})
