from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm
from apps.common.pagination import StandardPagination

from . import access, services
from .hr_serializers import (
    ItemCompleteSerializer,
    PositionAssignSerializer,
    PositionCreateSerializer,
    PositionPatchSerializer,
    RunCreateSerializer,
    RunPatchSerializer,
    TemplateCreateSerializer,
    TemplatePatchSerializer,
)
from .models import ChecklistKind, ChecklistTemplate


def _create_perm(request):
    """Право по виду из тела; неверный вид отклонит сериализатор (400)."""
    kind = request.data.get("kind") if isinstance(request.data, dict) else None
    return HasScopedPerm(f"hr.{kind if kind in ChecklistKind.values else 'onboarding'}.create")()


def _page(request, qs, payload):
    paginator = StandardPagination()
    return paginator.get_paginated_response([payload(o) for o in paginator.paginate_queryset(qs, request)])


def position_payload(p, filled=None):
    return {
        "id": p.pk,
        "title": p.title,
        "company_id": p.company_id,
        "department_id": p.department_id,
        "headcount": p.headcount,
        "filled": filled if filled is not None else services.filled(p),
        "note": p.note or None,
        "is_active": p.is_active,
    }


def template_payload(t):
    return {
        "id": t.pk,
        "kind": t.kind,
        "title": t.title,
        "department_id": t.department_id,
        "is_active": t.is_active,
        "items": [
            {
                "order": i.order,
                "title": i.title,
                "assignee_kind": i.assignee_kind,
                "is_blocking": i.is_blocking,
                "action": i.action or None,
                "due_offset_days": i.due_offset_days,
            }
            for i in t.items.all()
        ],
    }


def run_payload(r):
    items = list(r.items.all())
    return {
        "id": r.pk,
        "kind": r.kind,
        "status": r.status,
        "user_id": r.user_id,
        "user_name": r.user.full_name,
        "starts_on": r.starts_on,
        "ends_on": r.ends_on,
        "handover_to_id": r.handover_to_id,
        "approval_status": r.approval_status or None,
        "approved_by_id": r.approved_by_id,
        "access_revoked_at": r.access_revoked_at,
        "completed_at": r.completed_at,
        "note": r.note or None,
        "progress": {"done": sum(1 for i in items if i.done_at), "total": len(items)},
        "items": [
            {
                "id": i.pk,
                "order": i.order,
                "title": i.title,
                "assignee_kind": i.assignee_kind,
                "assignee_id": i.assignee_id,
                "is_blocking": i.is_blocking,
                "action": i.action or None,
                "due_on": i.due_on,
                "done_at": i.done_at,
                "done_by_id": i.done_by_id,
                "note": i.note or None,
            }
            for i in items
        ],
    }


def _run_qs(user):
    return access.runs_for(user).select_related("user").prefetch_related("items")


class PositionsView(APIView):
    def get_permissions(self):
        return [
            HasScopedPerm("hr.positions.view" if self.request.method == "GET" else "hr.positions.create")()
        ]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = services.position_queryset_with_counts(access.positions_for(request.user))
        if request.query_params.get("department_id"):
            qs = qs.filter(department_id=request.query_params["department_id"])
        if request.query_params.get("is_active") in ("true", "false"):
            qs = qs.filter(is_active=request.query_params["is_active"] == "true")
        return _page(request, qs, lambda p: position_payload(p, p.filled_count))

    @extend_schema(request=PositionCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = PositionCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            position_payload(services.create_position(request.user, ser.validated_data)), status=201
        )


class PositionDetailView(APIView):
    def get_permissions(self):
        code = {"PATCH": "update", "DELETE": "archive"}.get(self.request.method, "view")
        return [HasScopedPerm(f"hr.positions.{code}")()]

    def _obj(self, request, pk):
        return access.get_or_404(access.positions_for(request.user), pk)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(position_payload(self._obj(request, pk)))

    @extend_schema(request=PositionPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        obj = self._obj(request, pk)
        ser = PositionPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(position_payload(services.update_position(request.user, obj, ser.validated_data)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_position(request.user, self._obj(request, pk))
        return Response(status=204)


class PositionAssignView(APIView):
    permission_classes = [HasScopedPerm("hr.positions.update")]

    @extend_schema(request=PositionAssignSerializer, responses={200: dict})
    def post(self, request, pk):
        obj = access.get_or_404(access.positions_for(request.user), pk)
        ser = PositionAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj, warnings = services.assign_position(request.user, obj, ser.validated_data["user_id"])
        return Response({**position_payload(obj), "warnings": warnings})


class PositionUnassignView(APIView):
    permission_classes = [HasScopedPerm("hr.positions.update")]

    @extend_schema(request=PositionAssignSerializer, responses={200: dict})
    def post(self, request, pk):
        obj = access.get_or_404(access.positions_for(request.user), pk)
        ser = PositionAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            position_payload(services.unassign_position(request.user, obj, ser.validated_data["user_id"]))
        )


class TemplatesView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [HasScopedPerm("hr.onboarding.view")()]
        return [_create_perm(self.request)]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = access.templates_for(request.user).prefetch_related("items")
        if request.query_params.get("kind"):
            qs = qs.filter(kind=request.query_params["kind"])
        return _page(request, qs, template_payload)

    @extend_schema(request=TemplateCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = TemplateCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            template_payload(services.create_template(request.user, ser.validated_data)), status=201
        )


class TemplateDetailView(APIView):
    def get_permissions(self):
        return (
            [HasScopedPerm("hr.onboarding.view")()]
            if self.request.method == "GET"
            else [HasScopedPerm("hr.onboarding.update")()]
        )

    def _obj(self, request, pk):
        return access.get_or_404(access.templates_for(request.user).prefetch_related("items"), pk)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(template_payload(self._obj(request, pk)))

    @extend_schema(request=TemplatePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        obj = self._obj(request, pk)
        ser = TemplatePatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = services.update_template(request.user, obj, ser.validated_data)
        return Response(template_payload(ChecklistTemplate.objects.prefetch_related("items").get(pk=obj.pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_template(request.user, self._obj(request, pk))
        return Response(status=204)


class RunsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [HasScopedPerm("hr.onboarding.view")()]
        return [_create_perm(self.request)]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _run_qs(request.user)
        for f in ("kind", "status", "user_id"):
            if request.query_params.get(f):
                qs = qs.filter(**{f: request.query_params[f]})
        return _page(request, qs, run_payload)

    @extend_schema(request=RunCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = RunCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        run = services.start_run(request.user, ser.validated_data)
        return Response(run_payload(_run_qs_get(request.user, run.pk)), status=201)


def _run_qs_get(user, pk):
    return access.get_or_404(_run_qs(user), pk)


class RunDetailView(APIView):
    permission_classes = [HasScopedPerm("hr.onboarding.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(run_payload(_run_qs_get(request.user, pk)))

    @extend_schema(request=RunPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        run = _run_qs_get(request.user, pk)
        ser = RunPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_run(request.user, run, ser.validated_data)
        return Response(run_payload(_run_qs_get(request.user, pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_run(request.user, _run_qs_get(request.user, pk))
        return Response(status=204)


class _RunAction(APIView):
    permission_classes = [HasScopedPerm("hr.onboarding.view")]
    action = None

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        run = _run_qs_get(request.user, pk)
        getattr(services, self.action)(request.user, run)
        return Response(run_payload(_run_qs_get(request.user, pk)))


class RunCompleteView(_RunAction):
    action = "complete_run"


class RunCancelView(_RunAction):
    action = "cancel_run"


class RunRevokeAccessView(_RunAction):
    action = "revoke_access"


class RunItemCompleteView(APIView):
    permission_classes = [HasScopedPerm("hr.onboarding.view")]

    @extend_schema(request=ItemCompleteSerializer, responses={200: dict})
    def post(self, request, pk, item_id):
        run = _run_qs_get(request.user, pk)
        ser = ItemCompleteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.complete_item(request.user, run, item_id, ser.validated_data.get("note", ""))
        return Response(run_payload(_run_qs_get(request.user, pk)))
