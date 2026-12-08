import datetime as dt
import uuid

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm
from apps.accounts.presenters import user_short
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common import storage
from apps.common.exceptions import ApiError, not_found, permission_denied, validation_error
from apps.common.files import can_preview, validate_upload
from apps.common.filters import parse_bool
from apps.common.idempotency import run_idempotent
from apps.common.pagination import StandardPagination
from apps.common.utils import parse_csv

from . import selectors, services
from .models import HistoryEvent, Task, TaskAttachment, TaskComment, TaskHistory, TaskStatus
from .serializers import (
    CommentCreateSerializer,
    LinkDocumentSerializer,
    TaskAssignSerializer,
    TaskCreateSerializer,
    TaskPatchSerializer,
    TaskTransitionSerializer,
    WatchersSerializer,
    attachment_payload,
    board_card,
    task_detail,
    task_list_item,
)
from .state_machine import build_relation


def get_task_or_404(user, pk):
    """Невидимая задача -> 404."""
    if not Task.objects.visible_to(user).filter(pk=pk).exists():
        raise not_found()


def load_detail(user, pk):
    qs = (
        selectors.annotate_list(Task.objects.filter(pk=pk))
        .select_related("reviewer__profile__department", "source_department")
        .prefetch_related("members__user__profile__department")
    )
    t = qs.first()
    if t is None:
        raise not_found()
    return task_detail(t, user)


class TasksView(APIView):
    def get_permissions(self):
        return [HasPerm("tasks.create")()] if self.request.method == "POST" else super().get_permissions()

    @extend_schema(responses={200: dict})
    def get(self, request):
        user = request.user
        now = timezone.now()
        qs = selectors.annotate_list(Task.objects.visible_to(user), now)
        qs = selectors.apply_filters(qs, request.query_params, user, now)
        qs = selectors.order_tasks(qs, request.query_params.get("ordering"))
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([task_list_item(t) for t in page])

    @extend_schema(request=TaskCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = TaskCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        def handler():
            task = services.create_task(request.user, ser.validated_data)
            return Response(load_detail(request.user, task.pk), status=201)

        return run_idempotent(request, "tasks-list", handler, required=True)


class TaskBoardView(APIView):
    DEFAULT = ["new", "assigned", "in_progress", "on_review", "done"]

    @extend_schema(responses={200: dict})
    def get(self, request):
        user = request.user
        ctx = get_access_context(user)
        p = request.query_params
        statuses = parse_csv(p.get("statuses")) or self.DEFAULT
        statuses = [s for s in statuses if s in TaskStatus.values]
        try:
            limit = min(max(int(p.get("limit", 50)), 1), 200)
        except ValueError:
            limit = 50
        now = timezone.now()
        done_since = now - dt.timedelta(days=14)
        params = p.copy()
        for k in ("status", "ordering", "page", "page_size"):
            params.pop(k, None)
        base = selectors.annotate_list(Task.objects.visible_to(user), now)
        base = selectors.apply_filters(base, params, user, now)
        columns = []
        for st in statuses:
            qs = base.filter(status=st)
            if st == "done":
                qs = qs.filter(completed_at__gte=done_since)
            count = qs.count()
            cards = selectors.order_tasks(qs, "board").prefetch_related("members")[:limit]
            columns.append(
                {"status": st, "count": count, "results": [board_card(t, user, ctx) for t in cards]}
            )
        return Response({"columns": columns, "done_since": done_since})


class TaskDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        get_task_or_404(request.user, pk)
        return Response(load_detail(request.user, pk))

    @extend_schema(request=TaskPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = TaskPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_task(request.user, pk, ser.validated_data)
        return Response(load_detail(request.user, pk))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        get_task_or_404(request.user, pk)
        services.delete_task(request.user, pk)
        return Response(status=204)


class TaskAssignView(APIView):
    @extend_schema(request=TaskAssignSerializer, responses={200: dict})
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = TaskAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.assign_task(request.user, pk, ser.validated_data)
        return Response(load_detail(request.user, pk))


class TaskTransitionView(APIView):
    @extend_schema(request=TaskTransitionSerializer, responses={200: dict})
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = TaskTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        services.transition(
            pk,
            d["action"],
            request.user,
            reason=d.get("reason", ""),
            comment=d.get("comment", ""),
            quality_score=d.get("quality_score"),
            expected_status=d.get("expected_status"),
        )
        return Response(load_detail(request.user, pk))


def comment_payload(c, user, rel):
    deleted = c.is_deleted
    return {
        "id": c.pk,
        "author": user_short(c.author),
        "body": "" if deleted else c.body,
        "created_at": c.created_at,
        "is_deleted": deleted,
        "can_delete": bool(not deleted and (c.author_id == user.pk or rel.manager)),
    }


class TaskCommentsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        get_task_or_404(request.user, pk)
        task = Task.objects.prefetch_related("members").get(pk=pk)
        ctx = get_access_context(request.user)
        rel = build_relation(task, request.user, ctx)
        qs = TaskComment.all_objects.filter(task_id=pk).select_related("author__profile__department")
        qs = qs.order_by(
            "-created_at" if request.query_params.get("ordering") == "-created_at" else "created_at", "id"
        )
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([comment_payload(c, request.user, rel) for c in page])

    @extend_schema(request=CommentCreateSerializer, responses={201: dict})
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = CommentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        def handler():
            c = services.add_comment(request.user, pk, ser.validated_data["body"])
            task = Task.objects.prefetch_related("members").get(pk=pk)
            rel = build_relation(task, request.user, get_access_context(request.user))
            c = TaskComment.objects.select_related("author__profile__department").get(pk=c.pk)
            return Response(comment_payload(c, request.user, rel), status=201)

        return run_idempotent(request, "task-comments", handler)


class TaskCommentDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk, comment_id):
        get_task_or_404(request.user, pk)
        services.delete_comment(request.user, pk, comment_id)
        return Response(status=204)


class TaskHistoryView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        get_task_or_404(request.user, pk)
        qs = TaskHistory.objects.filter(task_id=pk).select_related("actor__profile__department")
        events = [e for e in parse_csv(request.query_params.get("event")) if e in HistoryEvent.values]
        if request.query_params.get("event"):
            qs = qs.filter(event__in=events)
        qs = qs.order_by("-created_at", "-occurred_at")
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([history_payload(h) for h in page])


def history_payload(h):
    return {
        "id": h.pk,
        "event": h.event,
        "actor": user_short(h.actor) if h.actor_id else None,
        "field": h.field,
        "old_value": h.old_value,
        "new_value": h.new_value,
        "reason": h.reason,
        "occurred_at": h.occurred_at,
        "created_at": h.created_at,
    }


class TaskAttachmentsView(APIView):
    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
            }
        },
        responses={201: dict},
    )
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        f = request.FILES.get("file")
        if f is None:
            raise validation_error({"file": ["Файл не передан."]})
        services.check_can_attach(request.user, pk)
        info = validate_upload(f)
        att_id = uuid.uuid4()
        key = f"tasks/{pk}/attachments/{att_id}"
        with storage.UploadGuard() as guard:
            guard.put(key, f)

            def handler():
                att = services.add_attachment(
                    request.user, pk, attachment_id=att_id, storage_key=key, info=info
                )
                task = Task.objects.prefetch_related("members").get(pk=pk)
                rel = build_relation(task, request.user, get_access_context(request.user))
                att = TaskAttachment.objects.select_related("uploaded_by__profile__department").get(pk=att.pk)
                return Response(attachment_payload(att, request.user, rel), status=201)

            resp = run_idempotent(request, "task-attachments", handler)
            if resp.status_code >= 300 or resp.get("Idempotent-Replayed"):
                guard.discard()
        return resp


class TaskAttachmentDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk, attachment_id):
        get_task_or_404(request.user, pk)
        services.delete_attachment(request.user, pk, attachment_id)
        return Response(status=204)


class TaskAttachmentDownloadView(APIView):
    def get(self, request, pk, attachment_id):
        get_task_or_404(request.user, pk)
        att = TaskAttachment.objects.filter(pk=attachment_id, task_id=pk).first()
        if att is None:
            raise not_found()
        inline = parse_bool(request.query_params.get("inline")) is True
        if inline and not can_preview(att.mime_type, att.size):
            raise ApiError(415, "unsupported_file_type", "Предпросмотр этого файла недоступен.")
        audit.log(
            "task.attachment_downloaded",
            att.task,
            request.user,
            {"attachment_id": str(att.pk), "filename": att.original_filename, "inline": inline},
            object_type="task",
            object_id=pk,
            object_repr=f"T-{att.task.number}",
        )
        return storage.stream_file(
            user_id=request.user.pk,
            key=att.storage_key,
            filename=att.original_filename,
            mime=att.mime_type,
            size=att.size,
            inline=inline,
        )


class TaskWatchersView(APIView):
    @extend_schema(request=WatchersSerializer, responses={200: dict})
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = WatchersSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        watchers = services.add_watchers(request.user, pk, ser.validated_data["user_ids"])
        return Response({"watchers": [user_short(u) for u in watchers]})


class TaskWatcherDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk, user_id):
        get_task_or_404(request.user, pk)
        services.remove_watcher(request.user, pk, user_id)
        return Response(status=204)


class TaskDocumentsView(APIView):
    @extend_schema(request=LinkDocumentSerializer, responses={200: dict})
    def post(self, request, pk):
        get_task_or_404(request.user, pk)
        ser = LinkDocumentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        task = services.link_document(request.user, pk, ser.validated_data["document_id"])
        from .serializers import linked_documents_payload

        return Response({"linked_documents": linked_documents_payload(task, request.user)})


class TaskDocumentDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk, document_id):
        get_task_or_404(request.user, pk)
        services.unlink_document(request.user, pk, document_id)
        return Response(status=204)


__all__ = ["permission_denied"]
