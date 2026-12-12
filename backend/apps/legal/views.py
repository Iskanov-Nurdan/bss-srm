from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, HasScopedPerm
from apps.common.exceptions import not_found
from apps.common.filters import apply_ordering
from apps.common.pagination import StandardPagination

from . import services
from .models import Counterparty
from .serializers import (
    CounterpartyCreateSerializer,
    CounterpartyMergeSerializer,
    CounterpartyPatchSerializer,
)


def counterparty_payload(c):
    return {
        "id": c.pk,
        "kind": c.kind,
        "person_id": c.person_id,
        "name": c.name,
        "legal_name": c.legal_name or None,
        "inn": c.inn,
        "address": c.address or None,
        "bank_details": c.bank_details or {},
        "is_supplier": c.is_supplier,
        "is_customer": c.is_customer,
        "is_active": c.is_active,
        "created_at": c.created_at,
    }


def _qs():
    return Counterparty.objects.all()


def _get(pk):
    obj = _qs().filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj


def _flag(value):
    return {"true": True, "1": True, "false": False, "0": False}.get((value or "").lower())


class CounterpartiesView(APIView):
    def get_permissions(self):
        code = "legal.counterparties.view" if self.request.method == "GET" else "legal.counterparties.create"
        return [
            (HasScopedPerm if self.request.method == "GET" or code.endswith(".create") else HasPerm)(code)()
        ]

    @extend_schema(responses={200: dict})
    def get(self, request):
        p = request.query_params
        qs = _qs()
        for word in (p.get("search") or "").split():
            qs = qs.filter(Q(name__icontains=word) | Q(legal_name__icontains=word) | Q(inn__startswith=word))
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        for param in ("is_supplier", "is_customer", "is_active"):
            flag = _flag(p.get(param))
            if flag is not None:
                qs = qs.filter(**{param: flag})
        if p.get("inn"):
            qs = qs.filter(inn=p["inn"])
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "name": (["name", "id"], ["-name", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "name",
        )
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([counterparty_payload(c) for c in page])

    @extend_schema(request=CounterpartyCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = CounterpartyCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {k: (str(v) if k == "person_id" else v) for k, v in ser.validated_data.items()}
        cp = services.create_counterparty(request.user, data)
        return Response(counterparty_payload(cp), status=201)


class CounterpartyDetailView(APIView):
    def get_permissions(self):
        write = {"PATCH": "legal.counterparties.update", "DELETE": "legal.counterparties.archive"}
        method = self.request.method
        if method == "GET":
            return [HasScopedPerm("legal.counterparties.view")()]
        return [HasPerm(write[method])()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(counterparty_payload(_get(pk)))

    @extend_schema(request=CounterpartyPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        cp = _get(pk)
        ser = CounterpartyPatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(
            counterparty_payload(services.update_counterparty(request.user, cp, ser.validated_data))
        )

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_counterparty(request.user, _get(pk))
        return Response(status=204)


class CounterpartyMergeView(APIView):
    def get_permissions(self):
        return [HasPerm("legal.counterparties.archive")()]

    @extend_schema(request=CounterpartyMergeSerializer, responses={200: dict})
    def post(self, request, pk):
        source = _get(pk)
        ser = CounterpartyMergeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        target = _get(ser.validated_data["target_id"])
        return Response(
            counterparty_payload(
                services.merge_counterparties(request.user, source, target, force=ser.validated_data["force"])
            )
        )
