from rest_framework import serializers

from apps.accounts.presenters import dept_short, user_short
from apps.accounts.scopes import get_access_context
from apps.common.files import can_preview

from .models import TaskPriority, TaskStatus
from .permissions import task_permissions
from .state_machine import allowed_transitions, build_relation


class TaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255)
    description = serializers.CharField(max_length=20000, required=False, allow_blank=True, allow_null=True)
    department_id = serializers.UUIDField()
    assignee_id = serializers.UUIDField(required=False, allow_null=True)
    co_assignee_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    watcher_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    reviewer_id = serializers.UUIDField(required=False, allow_null=True)
    requires_review = serializers.BooleanField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=TaskPriority.values, required=False)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    complexity = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class TaskPatchSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255, required=False)
    description = serializers.CharField(max_length=20000, required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=TaskPriority.values, required=False)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    deadline_change_reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    complexity = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)
    requires_review = serializers.BooleanField(required=False)
    reviewer_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False)
    expected_updated_at = serializers.DateTimeField(required=False, allow_null=True)


class TaskAssignSerializer(serializers.Serializer):
    assignee_id = serializers.UUIDField()
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    deadline_change_reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    co_assignee_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    expected_status = serializers.ChoiceField(choices=TaskStatus.values, required=False, allow_null=True)


class TaskTransitionSerializer(serializers.Serializer):
    action = serializers.CharField()
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    quality_score = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)
    expected_status = serializers.ChoiceField(choices=TaskStatus.values, required=False, allow_null=True)


class CommentCreateSerializer(serializers.Serializer):
    body = serializers.CharField(min_length=1, max_length=10000)


class WatchersSerializer(serializers.Serializer):
    user_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)


class LinkDocumentSerializer(serializers.Serializer):
    document_id = serializers.UUIDField()


def task_list_item(t):
    return {
        "id": t.pk,
        "number": t.number,
        "title": t.title,
        "status": t.status,
        "priority": t.priority,
        "department": dept_short(t.department),
        "assignee": user_short(t.assignee) if t.assignee_id else None,
        "creator": user_short(t.creator),
        "deadline": t.deadline,
        "is_overdue": t.is_overdue_flag,
        "deadline_bucket": t.bucket,
        "is_request": t.is_request,
        "comments_count": t.comments_count,
        "attachments_count": t.attachments_count,
        "co_assignees_count": t.co_assignees_count,
        "complexity": t.complexity,
        "completed_at": t.completed_at,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    }


def board_card(t, user, ctx):
    data = task_list_item(t)
    data["allowed_transitions"] = allowed_transitions(t, build_relation(t, user, ctx))
    return data


def attachment_payload(a, user, rel):
    return {
        "id": a.pk,
        "original_filename": a.original_filename,
        "mime_type": a.mime_type,
        "size": a.size,
        "can_preview": can_preview(a.mime_type, a.size),
        "uploaded_by": user_short(a.uploaded_by),
        "created_at": a.created_at,
        "can_delete": bool(a.uploaded_by_id == user.pk or rel.manager),
    }


def linked_documents_payload(task, user):
    from apps.documents.models import Document

    docs = Document.objects.visible_to(user).filter(task_links__task=task).select_related("category")
    return [
        {
            "id": d.pk,
            "title": d.title,
            "category": {"id": d.category_id, "name": d.category.name},
            "confidentiality": d.confidentiality,
        }
        for d in docs
    ]


def task_detail(t, user):
    """t - объект из annotate_list() + prefetch members__user."""
    ctx = get_access_context(user)
    rel = build_relation(t, user, ctx)
    data = task_list_item(t)
    members = list(t.members.all())
    attachments = t.attachments.select_related("uploaded_by__profile__department").order_by("created_at")
    data.update(
        {
            "description": t.description,
            "source_department": dept_short(t.source_department) if t.source_department_id else None,
            "reviewer": user_short(t.reviewer) if t.reviewer_id else None,
            "requires_review": t.requires_review,
            "co_assignees": [user_short(m.user) for m in members if m.role == "co_assignee"],
            "watchers": [user_short(m.user) for m in members if m.role == "watcher"],
            "quality_score": t.quality_score,
            "started_at": t.started_at,
            "submitted_at": t.submitted_at,
            "first_overdue_at": t.first_overdue_at,
            "status_before_pause": t.status_before_pause,
            "linked_documents": linked_documents_payload(t, user),
            "attachments": [attachment_payload(a, user, rel) for a in attachments],
            "allowed_transitions": allowed_transitions(t, rel),
            "permissions": task_permissions(t, user, ctx, rel),
        }
    )
    return data
