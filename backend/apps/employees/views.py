"""Аватары, статистика и активность сотрудника."""

import io
import uuid

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from PIL import Image, ImageOps
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsActiveAuthenticated
from apps.accounts.presenters import user_short
from apps.accounts.scopes import can_act_on_user, get_access_context
from apps.common import storage
from apps.common.exceptions import ApiError, not_found, permission_denied, validation_error
from apps.common.files import validate_upload
from apps.common.pagination import StandardPagination
from apps.common.throttles import AvatarThrottle
from apps.reports import metrics


def _target(pk):
    u = User.objects.select_related("role", "profile__department").filter(pk=pk).first()
    if u is None:
        raise not_found()
    return u


def _can_manage_avatar(actor, target):
    if actor.pk == target.pk:
        return True
    ctx = get_access_context(actor)
    return ctx.has_perm("users.manage") and can_act_on_user(actor, target)


class AvatarView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsActiveAuthenticated()]

    def get_throttles(self):
        return [AvatarThrottle()] if self.request.method == "GET" else super().get_throttles()

    @extend_schema(responses={200: bytes}, auth=[])
    def get(self, request, pk):
        u = User.objects.select_related("profile").filter(pk=pk).first()
        key = getattr(getattr(u, "profile", None), "avatar_key", None) if u else None
        if not key:
            raise not_found()
        try:
            fh = storage.open_stream(key)
            data = fh.read()
            fh.close()
        except Exception:  # noqa: BLE001
            raise not_found()
        resp = HttpResponse(data, content_type="image/webp")
        resp["X-Content-Type-Options"] = "nosniff"
        resp["Cache-Control"] = "private, max-age=86400"
        return resp

    @extend_schema(request={"multipart/form-data": {"type": "object"}}, responses={200: dict})
    def post(self, request, pk):
        target = _target(pk)
        if not _can_manage_avatar(request.user, target):
            raise permission_denied()
        f = request.FILES.get("file")
        if f is None:
            raise validation_error({"file": ["Файл не передан."]})
        validate_upload(f, max_size_mb=settings.AVATAR_MAX_SIZE_MB, images_only=True)
        f.seek(0)
        img = Image.open(f)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (512, 512))
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=85)  # исходные байты и EXIF не сохраняются
        buf.seek(0)
        key = f"avatars/{target.pk}/{uuid.uuid4()}"
        old = target.profile.avatar_key
        with storage.UploadGuard() as guard:
            guard.put(key, buf)
            now = timezone.now()
            target.profile.avatar_key = key
            target.profile.avatar_updated_at = now
            target.profile.save(update_fields=["avatar_key", "avatar_updated_at"])
        if old:
            storage.delete(old)
        return Response({"avatar_url": f"/api/v1/users/{target.pk}/avatar/?v={int(now.timestamp())}"})

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        target = _target(pk)
        if not _can_manage_avatar(request.user, target):
            raise permission_denied()
        old = target.profile.avatar_key
        target.profile.avatar_key = None
        target.profile.avatar_updated_at = None
        target.profile.save(update_fields=["avatar_key", "avatar_updated_at"])
        if old:
            storage.delete(old)
        return Response(status=204)


def _check_stats_access(actor, target):
    """Сам пользователь, менеджер его отдела, users.manage, либо reports.view с сотрудником в области отчётов."""
    if actor.pk == target.pk:
        return
    ctx = get_access_context(actor)
    dept = getattr(getattr(target, "profile", None), "department_id", None)
    if dept is not None and dept in ctx.managed:
        return
    if ctx.has_perm("users.manage") and can_act_on_user(actor, target):
        return
    raise permission_denied()


class UserStatsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        target = _target(pk)
        _check_stats_access(request.user, target)
        from apps.organizations.models import Organization

        period = metrics.parse_period(request.query_params, Organization.objects.get_solo())
        data = metrics.user_stats(target, period)
        data["user"] = user_short(target)
        return Response(data)


class UserActivityView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        from apps.tasks.models import Task, TaskHistory
        from apps.tasks.views import history_payload  # noqa: F401

        target = _target(pk)
        _check_stats_access(request.user, target)
        visible = Task.objects.visible_to(request.user).values("pk")
        qs = (
            TaskHistory.objects.filter(actor=target, task_id__in=visible)
            .select_related("task")
            .order_by("-created_at")
        )
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response(
            [
                {
                    "id": h.pk,
                    "event": h.event,
                    "task": {"id": h.task_id, "number": h.task.number, "title": h.task.title},
                    "old_value": h.old_value,
                    "new_value": h.new_value,
                    "reason": h.reason,
                    "created_at": h.created_at,
                }
                for h in page
            ]
        )


__all__ = ["ApiError"]
