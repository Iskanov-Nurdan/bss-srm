from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm
from apps.accounts.presenters import user_short
from apps.common.idempotency import run_idempotent
from apps.common.pagination import StandardPagination

from . import services
from .models import InstanceStatus, StepStatus, WorkflowAssignee, WorkflowStep

VIEW = "management.approvals.view"


class DecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "reject", "return"])
    comment = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")


def _step_item(step, *, decided=None):
    instance = step.instance
    now = timezone.now()
    return {
        "id": step.pk,
        "instance_id": instance.pk,
        "code": instance.code,
        "title": instance.title,
        "object_type": instance.object_type,
        "object_id": instance.object_id,
        "department_id": instance.department_id,
        "step_key": step.key,
        "step_status": step.status,
        "instance_status": instance.status,
        "initiator": user_short(instance.initiator),
        "due_at": step.due_at,
        "is_overdue": bool(step.due_at and step.status == StepStatus.PENDING and step.due_at < now),
        "created_at": instance.created_at,
        "my_decision": decided.decision if decided else None,
        "my_decided_at": decided.decided_at if decided else None,
    }


class ApprovalsView(APIView):
    """«Мои согласования»: tab=pending (ждут меня, по умолчанию) | decided (мои решения)."""

    permission_classes = [HasScopedPerm(VIEW)]

    @extend_schema(responses={200: dict})
    def get(self, request):
        tab = request.query_params.get("tab", "pending")
        if tab not in ("pending", "decided"):
            from apps.common.exceptions import validation_error

            raise validation_error({"tab": ["Допустимо: pending, decided."]})
        rows = WorkflowAssignee.objects.filter(user=request.user).select_related(
            "step__instance__initiator__profile__department", "step__instance__initiator__person"
        )
        if tab == "pending":
            rows = rows.filter(
                decision__isnull=True,
                step__status=StepStatus.PENDING,
                step__instance__status=InstanceStatus.RUNNING,
            ).order_by("step__due_at", "created_at")
        else:
            rows = rows.filter(decision__isnull=False).order_by("-decided_at")
        pager = StandardPagination()
        page = pager.paginate_queryset(rows, request)
        return pager.get_paginated_response(
            [_step_item(a.step, decided=a if tab == "decided" else None) for a in page]
        )


def _card(user, step):
    instance = step.instance
    steps = list(
        instance.steps.prefetch_related("assignees__user__profile__department", "assignees__user__person")
    )
    events = list(instance.events.select_related("actor__profile__department", "actor__person"))
    mine = next((a for a in step.assignees.all() if a.user_id == user.pk), None)
    can_decide = bool(
        mine
        and mine.decision is None
        and step.status == StepStatus.PENDING
        and instance.status == InstanceStatus.RUNNING
        and instance.initiator_id != user.pk
    )
    return {
        **_step_item(step, decided=mine if mine and mine.decision else None),
        "context": instance.context,
        "failure_reason": instance.failure_reason or None,
        "finished_at": instance.finished_at,
        "permissions": {"can_decide": can_decide},
        "steps": [
            {
                "id": s.pk,
                "key": s.key,
                "status": s.status,
                "mode": s.mode,
                "due_at": s.due_at,
                "escalated_at": s.escalated_at,
                "decided_at": s.decided_at,
                "assignees": [
                    {
                        "user": user_short(a.user),
                        "decision": a.decision,
                        "comment": a.comment or None,
                        "decided_at": a.decided_at,
                        "is_escalation": a.is_escalation,
                    }
                    for a in s.assignees.all()
                ],
            }
            for s in steps
        ],
        "history": [
            {
                "id": e.pk,
                "event": e.event,
                "step_id": e.step_id,
                "actor": user_short(e.actor),
                "data": e.data,
                "created_at": e.created_at,
            }
            for e in events
        ],
    }


class ApprovalDetailView(APIView):
    permission_classes = [HasScopedPerm(VIEW)]

    @extend_schema(responses={200: dict})
    def get(self, request, step_id):
        step = services.visible_step_or_404(request.user, step_id)
        return Response(_card(request.user, step))


class ApprovalDecideView(APIView):
    permission_classes = [HasScopedPerm(VIEW)]

    @extend_schema(request=DecisionSerializer, responses={200: dict})
    def post(self, request, step_id):
        ser = DecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        def handler():
            services.decide(request.user, step_id, d["decision"], d["comment"])
            step = WorkflowStep.objects.select_related(
                "instance__initiator__profile__department",
                "instance__initiator__person",
                "instance__department",
            ).get(pk=step_id)
            return Response(_card(request.user, step))

        return run_idempotent(request, "workflow-decide", handler)
