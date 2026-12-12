import re

from django.db.models import Count, Q, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm
from apps.common.exceptions import validation_error
from apps.common.filters import apply_ordering
from apps.common.pagination import StandardPagination
from apps.directory.views import person_payload

from . import access, services
from .models import Customer, CustomerContact, Deal, Lead, Pipeline
from .serializers import (
    ContactCreateSerializer,
    ContactPatchSerializer,
    CustomerCreateSerializer,
    CustomerPatchSerializer,
    DealCreateSerializer,
    DealLoseSerializer,
    DealMoveSerializer,
    DealPatchSerializer,
    DealWinSerializer,
    LeadConvertSerializer,
    LeadCreateSerializer,
    LeadPatchSerializer,
    PipelineCreateSerializer,
    PipelinePatchSerializer,
)


def _perm(request, read, write):
    return [HasScopedPerm(read if request.method == "GET" else write)()]


def _detail_perm(request, base):
    write = {"PATCH": "update", "DELETE": "archive"}
    return [HasScopedPerm(f"{base}.{write.get(request.method, 'view')}")()]


def _paged(request, qs, build):
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response([build(x) for x in page])


def _uuid_filter(request, qs, param, field):
    value = request.query_params.get(param)
    if value:
        try:
            return qs.filter(**{field: value})
        except Exception:  # noqa: BLE001 - некорректный UUID превращается в 400
            raise validation_error({param: ["Некорректное значение."]})
    return qs


def _ids(data):
    return {k: (str(v) if k.endswith("_id") and v is not None else v) for k, v in data.items()}


def _ref(obj, name):
    return {"id": obj.pk, name: str(obj)} if obj is not None else None


def _user(u):
    return {"id": u.pk, "full_name": u.full_name or u.email} if u is not None else None


# ------------------------------------------------------------------ payloads
def stage_payload(s):
    return {
        "id": s.pk,
        "title": s.title,
        "order": s.order,
        "probability": s.probability,
        "is_won": s.is_won,
        "is_lost": s.is_lost,
    }


def pipeline_payload(p, full=False):
    data = {
        "id": p.pk,
        "title": p.title,
        "kind": p.kind,
        "is_active": p.is_active,
        "branch_id": p.branch_id,
        "stages": [stage_payload(s) for s in p.stages.all() if not s.is_deleted],
    }
    if full:
        counts = {
            s.pk: s.deal_count
            for s in p.stages.annotate(deal_count=Count("deals", filter=Q(deals__is_deleted=False)))
        }
        for stage in data["stages"]:
            stage["deals"] = counts.get(stage["id"], 0)
        won = sum(s["deals"] for s in data["stages"] if s["is_won"])
        lost = sum(s["deals"] for s in data["stages"] if s["is_lost"])
        total = sum(counts.values())
        data["stats"] = {
            "deals": total,
            "open": total - won - lost,
            "won": won,
            "lost": lost,
            "win_rate": round(won / (won + lost), 4) if won + lost else None,
        }
    return data


def lead_payload(x):
    return {
        "id": x.pk,
        "person_id": x.person_id,
        "raw_name": x.raw_name,
        "raw_phone": x.raw_phone,
        "raw_email": x.raw_email,
        "source": x.source,
        "interest": x.interest,
        "owner": _user(x.owner),
        "status": x.status,
        "disqualify_reason": x.disqualify_reason or None,
        "converted_deal_id": x.converted_deal_id,
        "branch": {"id": x.branch_id, "name": x.branch.name},
        "created_at": x.created_at,
    }


def customer_payload(c, full=False):
    cp = c.counterparty
    data = {
        "id": c.pk,
        "counterparty": {"id": cp.pk, "name": cp.name, "inn": cp.inn, "kind": cp.kind},
        "owner": _user(c.owner),
        "segment": c.segment or None,
        "since": c.since,
        "status": c.status,
        "branch": {"id": c.branch_id, "name": c.branch.name},
        "open_deals": getattr(c, "open_deals", None),
        "created_at": c.created_at,
    }
    if full:
        data["counterparty"].update(
            {
                "legal_name": cp.legal_name or None,
                "address": cp.address or None,
                "bank_details": cp.bank_details,
            }
        )
        data["contacts"] = [contact_payload(x) for x in c.contacts.all() if not x.is_deleted]
        data["deals"] = [deal_payload(d) for d in c.deals.all() if not d.is_deleted]
    return data


def contact_payload(c):
    return {
        "id": c.pk,
        "customer_id": c.customer_id,
        "person": person_payload(c.person),
        "role": c.role or None,
        "is_primary": c.is_primary,
        "created_at": c.created_at,
    }


def deal_payload(d):
    return {
        "id": d.pk,
        "number": d.number,
        "title": d.title,
        "pipeline": {"id": d.pipeline_id, "title": d.pipeline.title},
        "stage": {
            "id": d.stage_id,
            "title": d.stage.title,
            "probability": d.stage.probability,
            "is_won": d.stage.is_won,
            "is_lost": d.stage.is_lost,
        },
        "customer": {"id": d.customer_id, "name": d.customer.counterparty.name},
        "amount": d.amount,
        "currency": d.currency,
        "owner": _user(d.owner),
        "expected_close": d.expected_close,
        "closed_at": d.closed_at,
        "lost_reason": d.lost_reason or None,
        "course_id": d.course_id,
        "student_person_id": d.student_person_id,
        "student_id": d.student_id,
        "branch_id": d.branch_id,
        "version": d.lock_version,
        "created_at": d.created_at,
    }


# ------------------------------------------------------------------ querysets
def _pipelines():
    return Pipeline.objects.prefetch_related("stages")


def _leads():
    return Lead.objects.select_related("owner", "branch")


def _customers():
    return Customer.objects.select_related("counterparty", "owner", "branch")


def _customer_detail():
    return _customers().prefetch_related(
        "contacts__person__contacts",
        "deals__pipeline",
        "deals__stage",
        "deals__owner",
        "deals__customer__counterparty",
    )


def _contacts():
    return CustomerContact.objects.select_related("person").prefetch_related("person__contacts")


def _deals():
    return Deal.objects.select_related("pipeline", "stage", "customer__counterparty", "owner")


# ------------------------------------------------------------------ воронки
class PipelinesView(APIView):
    def get_permissions(self):
        return _perm(self.request, "crm.sales_pipeline.view", "crm.sales_pipeline.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _pipelines().filter(pk__in=access.pipelines_for(request.user).values("pk"))
        p = request.query_params
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("is_active") in ("true", "false"):
            qs = qs.filter(is_active=p["is_active"] == "true")
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        return _paged(request, qs, pipeline_payload)

    @extend_schema(request=PipelineCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = PipelineCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        pipeline = services.create_pipeline(request.user, _ids(ser.validated_data))
        return Response(pipeline_payload(_pipelines().get(pk=pipeline.pk), full=True), status=201)


class PipelineDetailView(APIView):
    def get_permissions(self):
        return _detail_perm(self.request, "crm.sales_pipeline")

    def _get(self, request, pk):
        return access.get_or_404(
            _pipelines().filter(pk__in=access.pipelines_for(request.user).values("pk")), pk
        )

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(pipeline_payload(self._get(request, pk), full=True))

    @extend_schema(request=PipelinePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        pipeline = self._get(request, pk)
        ser = PipelinePatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_pipeline(request.user, pipeline, _ids(ser.validated_data))
        return Response(pipeline_payload(_pipelines().get(pk=pk), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_pipeline(request.user, self._get(request, pk))
        return Response(status=204)


# ------------------------------------------------------------------ лиды
class LeadsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "crm.leads.view", "crm.leads.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _leads().filter(pk__in=access.leads_for(request.user).values("pk"))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        qs = _uuid_filter(request, qs, "owner", "owner_id")
        if p.get("source"):
            qs = qs.filter(source__iexact=p["source"])
        search = (p.get("search") or "").strip()
        if re.fullmatch(r"[\d\s+()\-]{5,}", search):  # номер целиком, в любом написании
            digits = re.sub(r"\D", "", search)
            digits = digits[3:] if digits.startswith("996") else digits.lstrip("0")
            qs = qs.filter(phone_normalized__contains=digits)
        else:
            for word in search.split():
                qs = qs.filter(
                    Q(raw_name__icontains=word) | Q(raw_email__icontains=word) | Q(interest__icontains=word)
                )
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
                "name": (["raw_name", "id"], ["-raw_name", "id"]),
            },
            "-created_at",
        )
        return _paged(request, qs, lead_payload)

    @extend_schema(request=LeadCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = LeadCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        lead = services.create_lead(request.user, _ids(ser.validated_data))
        return Response(lead_payload(_leads().get(pk=lead.pk)), status=201)


class LeadDetailView(APIView):
    def get_permissions(self):
        return _detail_perm(self.request, "crm.leads")

    def _get(self, request, pk):
        return access.get_or_404(_leads().filter(pk__in=access.leads_for(request.user).values("pk")), pk)

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(lead_payload(self._get(request, pk)))

    @extend_schema(request=LeadPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        lead = self._get(request, pk)
        ser = LeadPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_lead(request.user, lead, _ids(ser.validated_data))
        return Response(lead_payload(_leads().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_lead(request.user, self._get(request, pk))
        return Response(status=204)


class LeadConvertView(APIView):
    permission_classes = [HasScopedPerm("crm.leads.update")]

    @extend_schema(request=LeadConvertSerializer, responses={200: dict})
    def post(self, request, pk):
        lead = access.get_or_404(_leads().filter(pk__in=access.leads_for(request.user).values("pk")), pk)
        ser = LeadConvertSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        lead, deal = services.convert_lead(request.user, lead, _ids(ser.validated_data))
        return Response(
            {
                "lead": lead_payload(_leads().get(pk=lead.pk)),
                "deal": deal_payload(_deals().get(pk=deal.pk)),
                "customer_id": deal.customer_id,
            }
        )


# ------------------------------------------------------------------ клиенты
OPEN = Q(deals__is_deleted=False, deals__stage__is_won=False, deals__stage__is_lost=False)


class CustomersView(APIView):
    def get_permissions(self):
        return _perm(self.request, "crm.customers.view", "crm.customers.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _customers().filter(pk__in=access.customers_for(request.user).values("pk"))
        qs = qs.annotate(open_deals=Count("deals", filter=OPEN, distinct=True))
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("segment"):
            qs = qs.filter(segment__iexact=p["segment"])
        qs = _uuid_filter(request, qs, "branch", "branch_id")
        qs = _uuid_filter(request, qs, "owner", "owner_id")
        for word in (p.get("search") or "").split():
            qs = qs.filter(
                Q(counterparty__name__icontains=word)
                | Q(counterparty__legal_name__icontains=word)
                | Q(counterparty__inn__startswith=word)
            )
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "name": (["counterparty__name", "id"], ["-counterparty__name", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "-created_at",
        )
        return _paged(request, qs, customer_payload)

    @extend_schema(request=CustomerCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = CustomerCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        customer = services.create_customer(request.user, _ids(ser.validated_data))
        return Response(customer_payload(_customer_detail().get(pk=customer.pk), full=True), status=201)


class CustomerDetailView(APIView):
    def get_permissions(self):
        return _detail_perm(self.request, "crm.customers")

    def _get(self, request, pk):
        return access.get_or_404(
            _customer_detail().filter(pk__in=access.customers_for(request.user).values("pk")), pk
        )

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(customer_payload(self._get(request, pk), full=True))

    @extend_schema(request=CustomerPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        customer = self._get(request, pk)
        ser = CustomerPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_customer(request.user, customer, _ids(ser.validated_data))
        return Response(customer_payload(_customer_detail().get(pk=pk), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_customer(request.user, self._get(request, pk))
        return Response(status=204)


# ------------------------------------------------------------------ контакты клиентов
class ContactsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "crm.contacts.view", "crm.contacts.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _contacts().filter(pk__in=access.contacts_for(request.user).values("pk"))
        qs = _uuid_filter(request, qs, "customer", "customer_id")
        return _paged(request, qs, contact_payload)

    @extend_schema(request=ContactCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = ContactCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        contact = services.create_contact(request.user, _ids(ser.validated_data))
        return Response(contact_payload(_contacts().get(pk=contact.pk)), status=201)


class ContactDetailView(APIView):
    def get_permissions(self):
        return _detail_perm(self.request, "crm.contacts")

    def _get(self, request, pk):
        return access.get_or_404(
            _contacts().filter(pk__in=access.contacts_for(request.user).values("pk")), pk
        )

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(contact_payload(self._get(request, pk)))

    @extend_schema(request=ContactPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        contact = self._get(request, pk)
        ser = ContactPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_contact(request.user, contact, _ids(ser.validated_data))
        return Response(contact_payload(_contacts().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_contact(request.user, self._get(request, pk))
        return Response(status=204)


# ------------------------------------------------------------------ сделки
class DealsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "crm.deals.view", "crm.deals.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _deals().filter(pk__in=access.deals_for(request.user).values("pk"))
        p = request.query_params
        for param, field in (
            ("pipeline", "pipeline_id"),
            ("stage", "stage_id"),
            ("customer", "customer_id"),
            ("owner", "owner_id"),
            ("branch", "branch_id"),
        ):
            qs = _uuid_filter(request, qs, param, field)
        state = p.get("state")
        if state == "open":
            qs = qs.filter(stage__is_won=False, stage__is_lost=False)
        elif state == "won":
            qs = qs.filter(stage__is_won=True)
        elif state == "lost":
            qs = qs.filter(stage__is_lost=True)
        for word in (p.get("search") or "").split():
            qs = qs.filter(
                Q(title__icontains=word)
                | Q(number__icontains=word)
                | Q(customer__counterparty__name__icontains=word)
            )
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
                "amount": (["amount", "id"], ["-amount", "id"]),
                "expected_close": (["expected_close", "id"], ["-expected_close", "id"]),
            },
            "-created_at",
        )
        response = _paged(request, qs, deal_payload)
        total = qs.aggregate(total=Sum("amount"))["total"] or 0
        response.data["total_amount"] = total
        return response

    @extend_schema(request=DealCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = DealCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        deal = services.create_deal(request.user, _ids(ser.validated_data))
        return Response(deal_payload(_deals().get(pk=deal.pk)), status=201)


def _deal(request, pk):
    return access.get_or_404(_deals().filter(pk__in=access.deals_for(request.user).values("pk")), pk)


class DealDetailView(APIView):
    def get_permissions(self):
        return _detail_perm(self.request, "crm.deals")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(deal_payload(_deal(request, pk)))

    @extend_schema(request=DealPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        deal = _deal(request, pk)
        ser = DealPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.update_deal(request.user, deal, _ids(ser.validated_data))
        return Response(deal_payload(_deals().get(pk=pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_deal(request.user, _deal(request, pk))
        return Response(status=204)


class DealMoveView(APIView):
    permission_classes = [HasScopedPerm("crm.deals.update")]

    @extend_schema(request=DealMoveSerializer, responses={200: dict})
    def post(self, request, pk):
        deal = _deal(request, pk)
        ser = DealMoveSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        services.move_deal(request.user, deal, str(d["stage_id"]), {"version": d["version"]})
        return Response(deal_payload(_deals().get(pk=pk)))


class DealWinView(APIView):
    permission_classes = [HasScopedPerm("crm.deals.update")]

    @extend_schema(request=DealWinSerializer, responses={200: dict})
    def post(self, request, pk):
        deal = _deal(request, pk)
        ser = DealWinSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.win_deal(request.user, deal, _ids(ser.validated_data))
        return Response(deal_payload(_deals().get(pk=pk)))


class DealLoseView(APIView):
    permission_classes = [HasScopedPerm("crm.deals.update")]

    @extend_schema(request=DealLoseSerializer, responses={200: dict})
    def post(self, request, pk):
        deal = _deal(request, pk)
        ser = DealLoseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.lose_deal(request.user, deal, _ids(ser.validated_data))
        return Response(deal_payload(_deals().get(pk=pk)))
