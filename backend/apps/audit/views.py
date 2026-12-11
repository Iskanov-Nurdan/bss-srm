import ipaddress
import uuid

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.presenters import user_short
from apps.accounts.scopes import can_act_on_user, get_access_context
from apps.common.exceptions import ApiError, not_found, permission_denied, validation_error
from apps.common.filters import parse_dt_param
from apps.common.pagination import StandardPagination
from apps.common.utils import parse_csv

from .models import AuditLog


def masked_view(row, visible_doc_ids, is_director):
    if row.is_confidential and not is_director and row.object_type in ("document", "category"):
        if row.object_type == "document" and row.object_id in visible_doc_ids:
            return False
        return True
    return False


def audit_item(row, masked):
    return {
        "id": row.pk,
        "actor": user_short(row.actor) if row.actor_id else None,
        "actor_email": row.actor_email,
        "action": row.action,
        "object_type": row.object_type,
        "object_id": row.object_id,
        "object_repr": "Конфиденциальный документ" if masked else row.object_repr,
        "target_user": user_short(row.target_user) if row.target_user_id else None,
        "is_masked": masked,
        "changes": {} if masked else row.changes,
        "ip": row.ip,
        "user_agent": row.user_agent,
        "created_at": row.created_at,
    }


class AuditView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        from apps.documents.access import document_access_rank
        from apps.documents.models import Document

        user = request.user
        ctx = get_access_context(user)
        p = request.query_params
        has_audit = ctx.has_perm("audit.view")
        qs = AuditLog.objects.select_related("actor__profile__department", "target_user__profile__department")

        object_type, object_id, target = p.get("object_type"), p.get("object_id"), p.get("target_user")
        if not has_audit:
            # допустимые «срезы»
            if object_type == "document" and object_id:
                try:
                    doc = Document.objects.filter(pk=uuid.UUID(str(object_id))).first()
                except ValueError:
                    doc = None
                visible = doc is not None and Document.objects.visible_to(user).filter(pk=object_id).exists()
                if not visible:
                    raise not_found()
                if document_access_rank(user, doc) < 4:
                    raise permission_denied()
            elif target:
                t = User.objects.select_related("role", "profile").filter(pk=target).first()
                if t is None:
                    raise not_found()
                if ctx.has_perm("roles.manage"):
                    pass
                elif ctx.has_perm("users.manage") and can_act_on_user(user, t):
                    pass
                else:
                    raise permission_denied()
            else:
                raise permission_denied()
        if p.get("actor"):
            qs = qs.filter(actor_id=p["actor"])
        if target:
            qs = qs.filter(target_user_id=target)
        if p.get("action"):
            q = Q()
            for a in parse_csv(p["action"]):
                q |= Q(action__startswith=a[:-1]) if a.endswith("*") else Q(action=a)
            qs = qs.filter(q)
        if object_type:
            qs = qs.filter(object_type=object_type)
        if object_id:
            qs = qs.filter(object_id=object_id)
        for name, lookup, end in (
            ("created_after", "created_at__gte", False),
            ("created_before", "created_at__lte", True),
        ):
            v = parse_dt_param(p.get(name), name, end=end)
            if v is not None:
                qs = qs.filter(**{lookup: v})
        if p.get("ip"):
            try:
                ipaddress.ip_address(p["ip"])
            except ValueError:
                raise validation_error({"ip": ["Некорректный IP-адрес."]})
            qs = qs.filter(ip=p["ip"])
        s = (p.get("search") or "").strip()
        if s:
            qs = qs.filter(Q(object_repr__icontains=s) | Q(actor_email__icontains=s))
        qs = qs.order_by("created_at" if p.get("ordering") == "created_at" else "-created_at", "id")
        pager = StandardPagination()
        try:
            page = pager.paginate_queryset(qs, request)
        except ApiError:
            raise
        is_director = ctx.role_code == "director"
        conf_doc_ids = {r.object_id for r in page if r.is_confidential and r.object_type == "document"}
        visible = set()
        if conf_doc_ids and not is_director:
            visible = {
                str(i)
                for i in Document.objects.visible_to(user)
                .filter(pk__in=list(conf_doc_ids))
                .values_list("pk", flat=True)
            }
        return pager.get_paginated_response(
            [audit_item(r, masked_view(r, visible, is_director)) for r in page]
        )
