import re

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm
from apps.common.exceptions import not_found, validation_error
from apps.common.filters import apply_ordering
from apps.common.pagination import StandardPagination

from . import services
from .models import Person
from .normalize import normalize
from .serializers import MergeSerializer, PersonPatchSerializer, PersonWriteSerializer

VIEW = "platform.identity.view"


def person_payload(p):
    return {
        "id": p.pk,
        "last_name": p.last_name,
        "first_name": p.first_name,
        "middle_name": p.middle_name or None,
        "full_name": str(p),
        "birth_date": p.birth_date,
        "contacts": [
            {"kind": c.kind, "value": c.value, "is_primary": c.is_primary}
            for c in p.contacts.all()
            if not c.is_deleted
        ],
        "merged_into_id": p.merged_into_id,
        "created_at": p.created_at,
    }


def _qs():
    return Person.objects.filter(merged_into__isnull=True).prefetch_related("contacts")


def _get(pk, *, allow_merged=False):
    qs = Person.all_objects.prefetch_related("contacts")
    p = qs.filter(pk=pk).first()
    if p is None or (p.is_deleted and not (allow_merged and p.merged_into_id)):
        raise not_found()
    return p


class PersonsView(APIView):
    def get_permissions(self):
        code = VIEW if self.request.method == "GET" else "platform.identity.create"
        return [HasScopedPerm(code)()]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _qs()
        search = (request.query_params.get("search") or "").strip()
        if re.fullmatch(r"[\d\s+()\-]{5,}", search):
            # телефон целиком, в любом написании: +996 555 12-34-56, 0555123456
            qs = qs.filter(
                contacts__value_normalized__contains=normalize("phone", search), contacts__is_deleted=False
            )
        else:
            for word in search.split():
                q = (
                    Q(last_name__icontains=word)
                    | Q(first_name__icontains=word)
                    | Q(middle_name__icontains=word)
                )
                q |= Q(
                    contacts__value_normalized__icontains=word.lower().lstrip("@"), contacts__is_deleted=False
                )
                qs = qs.filter(q)
        qs = apply_ordering(
            qs.distinct(),
            request.query_params.get("ordering"),
            {
                "last_name": (["last_name", "first_name", "id"], ["-last_name", "-first_name", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "last_name",
        )
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([person_payload(p) for p in page])

    @extend_schema(request=PersonWriteSerializer, responses={201: dict})
    def post(self, request):
        ser = PersonWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        person = services.create_person(request.user, data, force=data.pop("force", False))
        return Response(person_payload(_get(person.pk)), status=201)


class PersonLookupView(APIView):
    permission_classes = [HasScopedPerm(VIEW)]

    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        contacts = [
            {"kind": kind, "value": p[kind]} for kind in ("phone", "email", "telegram") if p.get(kind)
        ]
        birth = p.get("birth_date") or None
        if birth:
            import datetime as dt

            try:
                birth = dt.date.fromisoformat(birth)
            except ValueError:
                raise validation_error({"birth_date": ["Дата в формате ГГГГ-ММ-ДД."]})
        if not contacts and not (p.get("last_name") and p.get("first_name") and birth):
            raise validation_error({"phone": ["Укажите телефон, email, Telegram либо ФИО с датой рождения."]})
        found = services.find_duplicates(
            last_name=p.get("last_name", ""),
            first_name=p.get("first_name", ""),
            birth_date=birth,
            contacts=contacts,
        )[:20]
        return Response([person_payload(x) for x in found])


class PersonDetailView(APIView):
    def get_permissions(self):
        code = {"GET": VIEW, "PATCH": "platform.identity.update", "DELETE": "platform.identity.archive"}
        return [HasScopedPerm(code.get(self.request.method, VIEW))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(person_payload(_get(pk, allow_merged=True)))

    @extend_schema(request=PersonPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        person = _get(pk)
        ser = PersonPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = {k: v for k, v in ser.validated_data.items() if k != "force"}
        services.update_person(request.user, person, data)
        return Response(person_payload(_get(pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_person(request.user, _get(pk))
        return Response(status=204)


class PersonMergeView(APIView):
    permission_classes = [HasScopedPerm("platform.identity.update")]

    @extend_schema(request=MergeSerializer, responses={200: dict})
    def post(self, request, pk):
        ser = MergeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        source = _get(pk)
        target = _get(ser.validated_data["target_id"])
        merged = services.merge_persons(request.user, source, target)
        return Response(person_payload(_get(merged.pk)))
