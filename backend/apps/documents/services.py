"""Бизнес-логика документов."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context, invalidate_user
from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, not_found, permission_denied, validation_error
from apps.notifications.services import notify
from apps.organizations.models import Department

from .access import (
    can_set_confidential,
    category_access_rank,
    document_access_rank,
    has_strong_access,
)
from .models import (
    CONF_RANK,
    LEVEL_RANK,
    AccessLevel,
    CategoryAccess,
    Confidentiality,
    Document,
    DocumentAccess,
    DocumentCategory,
    DocumentTaskLink,
    DocumentVersion,
)

DIRECTOR = "director"


def normalize_tags(tags):
    out = []
    for t in tags or []:
        t = str(t).strip().lower()
        if not t:
            continue
        if len(t) > 50:
            raise validation_error({"tags": ["Тег не длиннее 50 символов."]})
        if t not in out:
            out.append(t)
    if len(out) > 10:
        raise validation_error({"tags": ["Не больше 10 тегов."]})
    return out


def doc_label(doc):
    return f"Документ «{doc.title}»"


def _is_conf(doc):
    return doc.confidentiality == Confidentiality.CONFIDENTIAL


def check_category_for_department(category, department):
    if category.department_id is not None and category.department_id != department.pk:
        raise validation_error({"category_id": ["Категория относится к другому отделу."]})


def check_can_use_category(actor, category, department):
    """Загрузка в категорию: confidential по умолчанию - director или CategoryAccess >= edit."""
    ctx = get_access_context(actor)
    if category.default_confidentiality == Confidentiality.CONFIDENTIAL:
        if ctx.role_code != DIRECTOR and category_access_rank(actor, category) < LEVEL_RANK["edit"]:
            raise permission_denied("Загрузка в конфиденциальную категорию недоступна.")


def prepare_upload(actor, data):
    """Проверки загрузки нового документа (до записи в S3). Возвращает dict с категорией, отделом и т.п."""
    ctx = get_access_context(actor)
    category = (
        DocumentCategory.objects.select_related("department")
        .filter(pk=data["category_id"], is_active=True)
        .first()
    )
    if category is None:
        raise validation_error({"category_id": ["Категория не найдена или неактивна."]})
    dept_id = data.get("department_id")
    if dept_id:
        department = Department.objects.filter(pk=dept_id, is_active=True).first()
        if department is None:
            raise validation_error({"department_id": ["Отдел не найден."]})
        if category.department_id and category.department_id != department.pk:
            raise validation_error({"department_id": ["Отдел должен совпадать с отделом категории."]})
    elif category.department_id:
        department = category.department
    else:
        own = ctx.department_id
        department = Department.objects.filter(pk=own).first() if own else None
        if department is None:
            raise validation_error({"department_id": ["Укажите отдел документа."]})
    own_dept = ctx.department_id
    if department.pk != own_dept and department.pk not in ctx.managed:
        raise permission_denied("Нельзя загружать документы в чужой отдел.")
    check_category_for_department(category, department)
    check_can_use_category(actor, category, department)
    conf = data.get("confidentiality") or category.default_confidentiality
    if conf == Confidentiality.CONFIDENTIAL and not can_set_confidential(actor, department.pk, category):
        raise permission_denied("Вы не можете пометить документ как конфиденциальный.")
    if CONF_RANK[conf] < CONF_RANK[category.default_confidentiality]:
        if ctx.role_code != DIRECTOR and category_access_rank(actor, category) < LEVEL_RANK["manage"]:
            raise permission_denied("Нельзя понизить конфиденциальность ниже значения категории.")
    task = None
    if data.get("task_id"):
        from apps.tasks.models import Task
        from apps.tasks.permissions import task_permissions
        from apps.tasks.state_machine import build_relation

        task = Task.objects.visible_to(actor).prefetch_related("members").filter(pk=data["task_id"]).first()
        if task is None:
            raise validation_error({"task_id": ["Задача не найдена."]})
        rel = build_relation(task, actor, ctx)
        if not task_permissions(task, actor, ctx, rel)["can_link_documents"]:
            raise permission_denied("Нельзя привязать документ к этой задаче.")
    return {"category": category, "department": department, "confidentiality": conf, "task": task}


def document_audience(doc, exclude_user):
    """Получатели document_uploaded: доступ >= view; для internal - сотрудники отдела документа и наблюдатели
    связанных задач (чтобы не рассылать всем)."""
    from apps.tasks.models import TaskMember

    candidates = {}
    for u in User.objects.filter(is_active=True, profile__department_id=doc.department_id).select_related(
        "role", "profile"
    ):
        candidates[u.pk] = u
    for u in User.objects.filter(is_active=True, role__code="director").select_related("role", "profile"):
        candidates[u.pk] = u
    for g in DocumentAccess.objects.filter(document=doc).select_related("user__role", "user__profile"):
        if g.user.is_active:
            candidates[g.user_id] = g.user
    cat_users = CategoryAccess.objects.filter(category_id=doc.category_id)
    for g in cat_users.select_related("user__role", "user__profile"):
        if g.user_id and g.user.is_active:
            candidates[g.user_id] = g.user
        elif g.department_id:
            for u in User.objects.filter(
                is_active=True, profile__department_id=g.department_id
            ).select_related("role", "profile"):
                candidates[u.pk] = u
    for m in TaskMember.objects.filter(task__document_links__document=doc, role="watcher").select_related(
        "user__role", "user__profile"
    ):
        if m.user.is_active:
            candidates[m.user_id] = m.user
    out = []
    for u in candidates.values():
        if u.pk == exclude_user.pk:
            continue
        if document_access_rank(u, doc) >= 1:
            out.append(u)
    return out


def create_document(actor, *, doc_id, version_id, prepared, info, key, data):
    category, department, conf, task = (
        prepared["category"],
        prepared["department"],
        prepared["confidentiality"],
        prepared["task"],
    )
    title = (data.get("title") or "").strip() or info.filename.rsplit(".", 1)[0]
    with transaction.atomic():
        doc = Document.objects.create(
            id=doc_id,
            title=title[:255],
            description=data.get("description") or "",
            department=department,
            category=category,
            tags=normalize_tags(data.get("tags")),
            confidentiality=conf,
            owner=actor,
        )
        version = DocumentVersion.objects.create(
            id=version_id,
            document=doc,
            version=1,
            storage_key=key,
            original_filename=info.filename,
            mime_type=info.mime,
            size=info.size,
            sha256=info.sha256,
            comment=data.get("comment") or "",
            uploaded_by=actor,
        )
        doc.current_version = version
        doc.save(update_fields=["current_version", "updated_at"])
        if task is not None:
            DocumentTaskLink.objects.create(document=doc, task=task, linked_by=actor)
            from apps.tasks.models import HistoryEvent
            from apps.tasks.services import add_history

            add_history(
                task,
                actor,
                HistoryEvent.DOCUMENT_LINKED,
                "document",
                None,
                {"id": str(doc.pk), "title": doc.title},
            )
        audit.log(
            "document.created",
            doc,
            actor,
            {"title": doc.title, "confidentiality": conf},
            is_confidential=_is_conf(doc),
        )
        notify(
            document_audience(doc, actor),
            "document_uploaded",
            f"Загружен документ «{doc.title}»",
            f"{actor.full_name} загрузил документ",
            {"document_id": str(doc.pk), "version": 1},
            actor=actor,
        )
    return doc


def add_version(actor, doc_id, *, version_id, info, key, comment=""):
    for attempt in (1, 2):
        try:
            with transaction.atomic():
                doc = Document.objects.select_for_update(of=("self",)).filter(pk=doc_id).first()
                if doc is None:
                    raise not_found()
                if document_access_rank(actor, doc) < LEVEL_RANK["edit"]:
                    raise permission_denied()
                if doc.is_archived:
                    raise conflict("Документ в архиве.")
                last = doc.versions.order_by("-version").values_list("version", flat=True).first() or 0
                version = DocumentVersion.objects.create(
                    id=version_id,
                    document=doc,
                    version=last + 1,
                    storage_key=key,
                    original_filename=info.filename,
                    mime_type=info.mime,
                    size=info.size,
                    sha256=info.sha256,
                    comment=comment or "",
                    uploaded_by=actor,
                )
                doc.current_version = version
                doc.save(update_fields=["current_version", "updated_at"])
                audit.log(
                    "document.version_uploaded",
                    doc,
                    actor,
                    {"version": version.version, "filename": info.filename},
                    is_confidential=_is_conf(doc),
                )
                notify(
                    document_audience(doc, actor),
                    "document_uploaded",
                    f"Новая версия документа «{doc.title}»",
                    f"{actor.full_name} загрузил версию {version.version}",
                    {"document_id": str(doc.pk), "version": version.version},
                    actor=actor,
                )
            return version
        except IntegrityError:
            if attempt == 2:
                raise
    raise RuntimeError("unreachable")


def update_document(actor, doc_id, data):
    with transaction.atomic():
        doc = (
            Document.objects.select_for_update(of=("self",))
            .select_related("category", "department")
            .filter(pk=doc_id)
            .first()
        )
        if doc is None:
            raise not_found()
        if document_access_rank(actor, doc) < LEVEL_RANK["edit"]:
            raise permission_denied()
        if doc.is_archived:
            raise conflict("Документ в архиве.")
        expected = data.get("expected_updated_at")
        if expected is not None and expected != doc.updated_at:
            raise ApiError(
                409,
                "stale_data",
                "Документ изменили. Обновите данные.",
                {"updated_at": [doc.updated_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")]},
            )
        changes = {}
        for f in ("title", "description"):
            if f in data and data[f] != getattr(doc, f):
                changes[f] = [getattr(doc, f), data[f]]
                setattr(doc, f, data[f])
        if "tags" in data:
            tags = normalize_tags(data["tags"])
            if tags != doc.tags:
                changes["tags"] = [doc.tags, tags]
                doc.tags = tags
        if "category_id" in data and data["category_id"] != doc.category_id:
            cat = DocumentCategory.objects.filter(pk=data["category_id"], is_active=True).first()
            if cat is None:
                raise validation_error({"category_id": ["Категория не найдена или неактивна."]})
            check_category_for_department(cat, doc.department)
            check_can_use_category(actor, cat, doc.department)
            if CONF_RANK[doc.confidentiality] < CONF_RANK[cat.default_confidentiality]:
                if not has_strong_access_for_category(actor, cat):
                    raise permission_denied("Новая категория требует более высокой конфиденциальности.")
            changes["category_id"] = [str(doc.category_id), str(cat.pk)]
            doc.category = cat
        if changes:
            doc.save()
            audit.log("document.updated", doc, actor, changes, is_confidential=_is_conf(doc))
    return doc


def has_strong_access_for_category(actor, category):
    ctx = get_access_context(actor)
    return ctx.role_code == DIRECTOR or category_access_rank(actor, category) >= LEVEL_RANK["manage"]


def delete_document(actor, doc_id, reason=""):
    with transaction.atomic():
        doc = Document.objects.select_for_update(of=("self",)).filter(pk=doc_id).first()
        if doc is None:
            raise not_found()
        if document_access_rank(actor, doc) < LEVEL_RANK["manage"]:
            raise permission_denied()
        doc.soft_delete(actor)
        audit.log(
            "document.deleted",
            doc,
            actor,
            {"reason": reason} if reason else {},
            is_confidential=_is_conf(doc),
        )


def set_archived(actor, doc_id, archived):
    with transaction.atomic():
        doc = Document.objects.select_for_update(of=("self",)).filter(pk=doc_id).first()
        if doc is None:
            raise not_found()
        if document_access_rank(actor, doc) < LEVEL_RANK["manage"]:
            raise permission_denied()
        if doc.is_archived == archived:
            raise conflict("Документ уже в запрошенном состоянии.")
        doc.is_archived = archived
        doc.archived_at = timezone.now() if archived else None
        doc.archived_by = actor if archived else None
        doc.save()
        audit.log(
            "document.archived" if archived else "document.unarchived",
            doc,
            actor,
            {},
            is_confidential=_is_conf(doc),
        )
    return doc


def set_access(actor, doc_id, *, confidentiality=None, grants=None):
    """PUT /documents/{id}/access/ - правила confidential §7.4."""
    with transaction.atomic():
        doc = (
            Document.objects.select_for_update(of=("self",))
            .select_related("category")
            .filter(pk=doc_id)
            .first()
        )
        if doc is None:
            raise not_found()
        my_rank = document_access_rank(actor, doc)
        if my_rank < LEVEL_RANK["manage"]:
            raise permission_denied()
        strong = has_strong_access(actor, doc)
        old_conf = doc.confidentiality
        if confidentiality is not None and confidentiality != old_conf:
            if confidentiality == Confidentiality.CONFIDENTIAL:
                if not can_set_confidential(actor, doc.department_id, doc.category):
                    raise permission_denied("Вы не можете пометить документ как конфиденциальный.")
            else:
                lowers = old_conf == Confidentiality.CONFIDENTIAL or (
                    CONF_RANK[confidentiality] < CONF_RANK[doc.category.default_confidentiality]
                )
                if lowers and not strong:
                    raise permission_denied(
                        "Понизить конфиденциальность может только директор или менеджер категории."
                    )
            doc.confidentiality = confidentiality
            doc.save(update_fields=["confidentiality", "updated_at"])
            audit.log(
                "document.confidentiality_changed",
                doc,
                actor,
                {"confidentiality": [old_conf, confidentiality]},
                is_confidential=(old_conf == "confidential" or confidentiality == "confidential"),
            )
        if grants is not None:
            if _is_conf(doc) and not strong:
                raise permission_denied(
                    "Менять доступ к конфиденциальному документу может только директор или менеджер категории."
                )
            _apply_grants(actor, doc, grants, my_rank)
    return doc


def _apply_grants(actor, doc, grants, my_rank):
    errors = {}
    seen = set()
    users = {}
    for i, g in enumerate(grants):
        uid = g["user_id"]
        if uid in seen:
            errors[f"grants.{i}"] = ["Дублирующийся пользователь."]
            continue
        seen.add(uid)
        u = User.objects.filter(pk=uid, is_active=True).first()
        if u is None:
            errors[f"grants.{i}.user_id"] = ["Пользователь не найден или неактивен."]
            continue
        users[uid] = u
        if LEVEL_RANK[g["level"]] > my_rank:
            errors[f"grants.{i}.level"] = ["Нельзя выдать уровень выше собственного."]
    if errors:
        raise validation_error(errors)
    existing = {g.user_id: g for g in DocumentAccess.objects.filter(document=doc)}
    wanted = {g["user_id"]: g["level"] for g in grants}
    for uid, g in existing.items():
        if uid not in wanted:
            g.delete()
            _audit_grant(doc, actor, uid, g.level, None)
    for uid, level in wanted.items():
        cur = existing.get(uid)
        if cur is None:
            DocumentAccess.objects.create(document=doc, user=users[uid], level=level, granted_by=actor)
            _audit_grant(doc, actor, uid, None, level)
        elif cur.level != level:
            old = cur.level
            cur.level = level
            cur.save(update_fields=["level"])
            _audit_grant(doc, actor, uid, old, level)
    for uid in set(existing) | set(wanted):
        invalidate_user(uid)


def _audit_grant(doc, actor, user_id, old, new):
    target = User.objects.filter(pk=user_id).first()
    audit.log(
        "document.access_changed",
        doc,
        actor,
        {"level": [old, new]},
        target_user=target,
        is_confidential=_is_conf(doc),
    )


# ----------------------------------------------------------------- categories
def create_category(actor, data):
    dept = None
    if data.get("department_id"):
        dept = Department.objects.filter(pk=data["department_id"]).first()
        if dept is None:
            raise validation_error({"department_id": ["Отдел не найден."]})
    try:
        with transaction.atomic():
            cat = DocumentCategory.objects.create(
                name=data["name"],
                code=data["code"],
                department=dept,
                default_confidentiality=data.get("default_confidentiality") or Confidentiality.INTERNAL,
                sort_order=data.get("sort_order") or 0,
            )
            audit.log(
                "category.created",
                cat,
                actor,
                {"code": cat.code, "name": cat.name},
                is_confidential=cat.default_confidentiality == "confidential",
            )
    except IntegrityError:
        raise conflict("Категория с таким кодом уже существует.")
    return cat


def update_category(actor, cat, data):
    changes = {}
    with transaction.atomic():
        cat = DocumentCategory.objects.select_for_update().get(pk=cat.pk)
        for f in ("name", "default_confidentiality", "is_active", "sort_order"):
            if f in data and data[f] != getattr(cat, f):
                changes[f] = [getattr(cat, f), data[f]]
                setattr(cat, f, data[f])
        if changes:
            cat.save()
            audit.log(
                "category.updated",
                cat,
                actor,
                changes,
                is_confidential=cat.default_confidentiality == "confidential",
            )
    return cat


def replace_category_grants(actor, cat, grants):
    errors = {}
    seen_u, seen_d = set(), set()
    resolved = []
    for i, g in enumerate(grants):
        uid, did = g.get("user_id"), g.get("department_id")
        if bool(uid) == bool(did):
            errors[f"grants.{i}"] = ["Укажите ровно одно из user_id или department_id."]
            continue
        if uid:
            if uid in seen_u:
                errors[f"grants.{i}"] = ["Дублирующийся пользователь."]
                continue
            seen_u.add(uid)
            if not User.objects.filter(pk=uid, is_active=True).exists():
                errors[f"grants.{i}.user_id"] = ["Пользователь не найден или неактивен."]
                continue
        else:
            if did in seen_d:
                errors[f"grants.{i}"] = ["Дублирующийся отдел."]
                continue
            seen_d.add(did)
            if not Department.objects.filter(pk=did).exists():
                errors[f"grants.{i}.department_id"] = ["Отдел не найден."]
                continue
        resolved.append((uid, did, g["level"]))
    if errors:
        raise validation_error(errors)
    conf = cat.default_confidentiality == "confidential"
    with transaction.atomic():
        existing = list(CategoryAccess.objects.filter(category=cat))
        by_key = {(g.user_id, g.department_id): g for g in existing}
        wanted = {(u, d): lvl for u, d, lvl in resolved}
        for key, g in by_key.items():
            if key not in wanted:
                g.delete()
                _audit_cat(cat, actor, key, g.level, None, conf)
        for key, lvl in wanted.items():
            cur = by_key.get(key)
            if cur is None:
                CategoryAccess.objects.create(
                    category=cat, user_id=key[0], department_id=key[1], level=lvl, granted_by=actor
                )
                _audit_cat(cat, actor, key, None, lvl, conf)
            elif cur.level != lvl:
                old = cur.level
                cur.level = lvl
                cur.save(update_fields=["level"])
                _audit_cat(cat, actor, key, old, lvl, conf)
        for key in set(by_key) | set(wanted):
            if key[0]:
                invalidate_user(key[0])
    return cat


def _audit_cat(cat, actor, key, old, new, conf):
    target = User.objects.filter(pk=key[0]).first() if key[0] else None
    changes = {"level": [old, new]}
    if key[1]:
        changes["department_id"] = str(key[1])
    audit.log("category.access_changed", cat, actor, changes, target_user=target, is_confidential=conf)


__all__ = ["AccessLevel"]
