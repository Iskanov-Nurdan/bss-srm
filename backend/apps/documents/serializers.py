from rest_framework import serializers

from apps.accounts.presenters import dept_short, user_short
from apps.accounts.scopes import get_access_context
from apps.common.files import can_preview

from .access import has_strong_access, rank_to_level
from .models import AccessLevel, Confidentiality, DocumentCategory


class UploadSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    category_id = serializers.UUIDField()
    department_id = serializers.UUIDField(required=False)
    confidentiality = serializers.ChoiceField(choices=Confidentiality.values, required=False)
    tags = serializers.ListField(child=serializers.CharField(max_length=50), required=False, max_length=10)
    task_id = serializers.UUIDField(required=False)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class VersionUploadSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class DocumentPatchSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    tags = serializers.ListField(child=serializers.CharField(max_length=50), required=False, max_length=10)
    category_id = serializers.UUIDField(required=False)
    expected_updated_at = serializers.DateTimeField(required=False, allow_null=True)


class DeleteSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class GrantSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    level = serializers.ChoiceField(choices=AccessLevel.values)


class DocumentAccessPutSerializer(serializers.Serializer):
    confidentiality = serializers.ChoiceField(choices=Confidentiality.values, required=False)
    grants = GrantSerializer(many=True, required=False)

    def validate(self, attrs):
        if "confidentiality" not in attrs and "grants" not in attrs:
            raise serializers.ValidationError("Передайте confidentiality и/или grants.")
        return attrs


class ArchiveSerializer(serializers.Serializer):
    archived = serializers.BooleanField()


class CategoryCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    code = serializers.SlugField(max_length=64)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    default_confidentiality = serializers.ChoiceField(choices=Confidentiality.values, required=False)
    sort_order = serializers.IntegerField(required=False)


class CategoryPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    default_confidentiality = serializers.ChoiceField(choices=Confidentiality.values, required=False)
    is_active = serializers.BooleanField(required=False)
    sort_order = serializers.IntegerField(required=False)


class CategoryGrantSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    level = serializers.ChoiceField(choices=AccessLevel.values)


class CategoryAccessPutSerializer(serializers.Serializer):
    grants = CategoryGrantSerializer(many=True)


def version_brief(v):
    if v is None:
        return None
    return {
        "id": v.pk,
        "version": v.version,
        "original_filename": v.original_filename,
        "mime_type": v.mime_type,
        "size": v.size,
        "created_at": v.created_at,
    }


def version_payload(v, current_id, with_meta=True):
    return {
        "id": v.pk,
        "version": v.version,
        "original_filename": v.original_filename,
        "mime_type": v.mime_type,
        "size": v.size,
        "sha256": v.sha256,
        "comment": v.comment,
        "uploaded_by": user_short(v.uploaded_by),
        "created_at": v.created_at,
        "is_current": v.pk == current_id,
        "can_preview": can_preview(v.mime_type, v.size),
    }


def document_list_item(d):
    return {
        "id": d.pk,
        "title": d.title,
        "category": {"id": d.category_id, "name": d.category.name, "code": d.category.code},
        "department": dept_short(d.department),
        "tags": list(d.tags),
        "confidentiality": d.confidentiality,
        "owner": user_short(d.owner),
        "current_version": version_brief(d.current_version),
        "is_archived": d.is_archived,
        "my_access": rank_to_level(d.my_access_rank),
        "created_at": d.created_at,
        "updated_at": d.updated_at,
    }


def inherited_access(doc):
    from apps.accounts.models import User

    from .models import CategoryAccess

    out = []
    owner = doc.owner
    ctx_dept = getattr(getattr(owner, "profile", None), "department_id", None)
    cat_grants = list(
        CategoryAccess.objects.filter(category_id=doc.category_id).select_related(
            "user__profile__department", "department"
        )
    )
    if owner.is_active and (
        ctx_dept == doc.department_id
        or any(
            (g.user_id == owner.pk) or (g.department_id and g.department_id == ctx_dept) for g in cat_grants
        )
    ):
        out.append({"source": "owner", "user": user_short(owner), "level": "manage"})
    for g in cat_grants:
        out.append(
            {
                "source": "category",
                "user": user_short(g.user) if g.user_id else None,
                "department": dept_short(g.department) if g.department_id else None,
                "level": g.level,
            }
        )
    out.append({"source": "role", "description": "Директор", "level": "manage"})
    if doc.confidentiality != "confidential":
        out.append({"source": "role", "description": "Super Admin", "level": "manage"})
        out.append(
            {
                "source": "role",
                "description": "Начальник отдела и заместитель директора (своя область)",
                "level": "manage",
            }
        )
        if doc.confidentiality == "department":
            out.append({"source": "role", "description": "Сотрудники отдела документа", "level": "download"})
        else:
            out.append({"source": "role", "description": "Все сотрудники организации", "level": "download"})
    _ = User
    return out


def document_detail(d, user):
    from apps.tasks.models import Task

    from .models import DocumentVersion

    ctx = get_access_context(user)
    rank = d.my_access_rank
    versions = list(
        DocumentVersion.objects.filter(document=d).select_related("uploaded_by__profile__department")
    )
    tasks = Task.objects.visible_to(user).filter(document_links__document=d)
    strong = has_strong_access(user, d) if rank >= 4 else False
    data = document_list_item(d)
    cur = d.current_version
    data.update(
        {
            "description": d.description,
            "archived_at": d.archived_at,
            "archived_by": user_short(d.archived_by) if d.archived_by_id else None,
            "linked_tasks": [
                {"id": t.pk, "number": t.number, "title": t.title, "status": t.status} for t in tasks
            ],
            "versions": [version_payload(v, d.current_version_id) for v in versions],
            "can_preview": bool(cur and can_preview(cur.mime_type, cur.size)),
            "permissions": {
                "can_download": rank >= 2,
                "can_edit": rank >= 3 and not d.is_archived,
                "can_manage": rank >= 4,
                "can_change_confidentiality": bool(
                    rank >= 4 and (strong if d.confidentiality == "confidential" else True)
                ),
                "can_view_history": rank >= 4 or ctx.has_perm("audit.view"),
            },
        }
    )
    return data


def category_payload(c, count=None):
    return {
        "id": c.pk,
        "name": c.name,
        "code": c.code,
        "department": dept_short(c.department) if c.department_id else None,
        "default_confidentiality": c.default_confidentiality,
        "is_active": c.is_active,
        "sort_order": c.sort_order,
        "documents_count": count if count is not None else getattr(c, "documents_count", 0),
    }


__all__ = ["DocumentCategory"]
