import uuid

from django.db.models import Count, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, IsActiveAuthenticated
from apps.accounts.presenters import user_short
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common import storage
from apps.common.exceptions import ApiError, not_found, permission_denied, validation_error
from apps.common.files import can_preview, validate_upload
from apps.common.filters import apply_ordering, parse_bool, parse_dt_param
from apps.common.idempotency import run_idempotent
from apps.common.pagination import StandardPagination
from apps.common.utils import parse_csv, parse_uuid_list

from . import services
from .access import get_visible_document
from .models import LEVEL_RANK, CategoryAccess, Document, DocumentCategory, DocumentVersion
from .serializers import (
    ArchiveSerializer,
    CategoryAccessPutSerializer,
    CategoryCreateSerializer,
    CategoryPatchSerializer,
    DeleteSerializer,
    DocumentAccessPutSerializer,
    DocumentPatchSerializer,
    UploadSerializer,
    VersionUploadSerializer,
    category_payload,
    document_detail,
    document_list_item,
    inherited_access,
    version_payload,
)


def doc_or_404(user, pk):
    doc = get_visible_document(user, pk)
    if doc is None:
        raise not_found()
    return doc


def require_rank(doc, rank):
    if doc.my_access_rank < rank:
        raise permission_denied()


def detail_response(user, pk, status=200):
    doc = (
        Document.objects.visible_to(user)
        .select_related(
            "category",
            "department",
            "owner__profile__department",
            "current_version",
            "archived_by__profile__department",
        )
        .get(pk=pk)
    )
    return Response(document_detail(doc, user), status=status)


class DocumentsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        user = request.user
        p = request.query_params
        qs = Document.objects.visible_to(user).select_related(
            "category", "department", "owner__profile__department", "current_version"
        )
        if p.get("department"):
            qs = qs.filter(department_id__in=parse_uuid_list(p["department"]))
        if p.get("category"):
            qs = qs.filter(category_id__in=parse_uuid_list(p["category"]))
        if p.get("confidentiality"):
            qs = qs.filter(confidentiality__in=parse_csv(p["confidentiality"]))
        tags = [t.lower() for t in parse_csv(p.get("tag"))]
        if tags:
            qs = qs.filter(tags__contains=tags)
        if p.get("owner"):
            qs = qs.filter(
                owner_id__in=[
                    user.pk if x == "me" else x
                    for x in parse_csv(p["owner"])
                    if x == "me" or parse_uuid_list(x)
                ]
            )
        archived = p.get("archived", "false")
        if archived == "false":
            qs = qs.filter(is_archived=False)
        elif archived == "true":
            qs = qs.filter(is_archived=True)
        if p.get("task"):
            qs = qs.filter(task_links__task_id__in=parse_uuid_list(p["task"]))
        if p.get("not_linked_to_task"):
            qs = qs.exclude(task_links__task_id__in=parse_uuid_list(p["not_linked_to_task"]))
        if p.get("min_access"):
            if p["min_access"] not in LEVEL_RANK:
                raise validation_error({"min_access": ["Допустимые значения: view, download, edit, manage."]})
            qs = qs.filter(my_access_rank__gte=LEVEL_RANK[p["min_access"]])
        for name, lookup, end in (
            ("created_after", "created_at__gte", False),
            ("created_before", "created_at__lte", True),
        ):
            v = parse_dt_param(p.get(name), name, end=end)
            if v is not None:
                qs = qs.filter(**{lookup: v})
        search = (p.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(tags__overlap=[search.lower()])
            )
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "title": (["title", "id"], ["-title", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
                "updated_at": (["updated_at", "id"], ["-updated_at", "id"]),
            },
            "-updated_at",
        )
        qs = qs.distinct() if (p.get("task")) else qs
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([document_list_item(d) for d in page])


def _clean_form(request):
    data = {}
    for k in request.data.keys():
        if k == "file":
            continue
        v = request.data.get(k)
        if v in ("", None):
            continue
        data[k] = v
    if hasattr(request.data, "getlist"):
        tags = []
        for t in request.data.getlist("tags"):
            tags.extend(x for x in str(t).split(",") if x.strip())
        if tags:
            data["tags"] = tags
        else:
            data.pop("tags", None)
    return data


class DocumentUploadView(APIView):
    permission_classes = [HasPerm("documents.upload")]

    @extend_schema(request={"multipart/form-data": {"type": "object"}}, responses={201: dict})
    def post(self, request):
        f = request.FILES.get("file")
        if f is None:
            raise validation_error({"file": ["Файл не передан."]})
        ser = UploadSerializer(data=_clean_form(request))
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        prepared = services.prepare_upload(request.user, data)
        info = validate_upload(f)
        doc_id, version_id = uuid.uuid4(), uuid.uuid4()
        key = f"documents/{doc_id}/{version_id}"
        with storage.UploadGuard() as guard:
            guard.put(key, f)

            def handler():
                doc = services.create_document(
                    request.user,
                    doc_id=doc_id,
                    version_id=version_id,
                    prepared=prepared,
                    info=info,
                    key=key,
                    data=data,
                )
                return detail_response(request.user, doc.pk, 201)

            resp = run_idempotent(request, "documents-upload", handler)
            if resp.status_code >= 300 or resp.get("Idempotent-Replayed"):
                guard.discard()
        return resp


class DocumentDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        doc_or_404(request.user, pk)
        return detail_response(request.user, pk)

    @extend_schema(request=DocumentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["edit"])
        ser = DocumentPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_document(request.user, pk, ser.validated_data)
        return detail_response(request.user, pk)

    @extend_schema(request=DeleteSerializer, responses={204: None})
    def delete(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["manage"])
        ser = DeleteSerializer(data=request.data if isinstance(request.data, dict) else {})
        ser.is_valid(raise_exception=True)
        services.delete_document(request.user, pk, ser.validated_data.get("reason", ""))
        return Response(status=204)


class DocumentVersionsView(APIView):
    @extend_schema(request={"multipart/form-data": {"type": "object"}}, responses={201: dict})
    def post(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["edit"])
        if doc.is_archived:
            raise ApiError(409, "conflict", "Документ в архиве.")
        f = request.FILES.get("file")
        if f is None:
            raise validation_error({"file": ["Файл не передан."]})
        ser = VersionUploadSerializer(data=_clean_form(request))
        ser.is_valid(raise_exception=True)
        info = validate_upload(f)
        version_id = uuid.uuid4()
        key = f"documents/{pk}/{version_id}"
        with storage.UploadGuard() as guard:
            guard.put(key, f)

            def handler():
                v = services.add_version(
                    request.user,
                    pk,
                    version_id=version_id,
                    info=info,
                    key=key,
                    comment=ser.validated_data.get("comment", ""),
                )
                v = DocumentVersion.objects.select_related("uploaded_by__profile__department").get(pk=v.pk)
                return Response(version_payload(v, v.pk), status=201)

            resp = run_idempotent(request, "documents-versions", handler)
            if resp.status_code >= 300 or resp.get("Idempotent-Replayed"):
                guard.discard()
        return resp


class DocumentDownloadView(APIView):
    def get(self, request, pk):
        doc = doc_or_404(request.user, pk)
        inline = parse_bool(request.query_params.get("inline")) is True
        version = doc.current_version
        vid = request.query_params.get("version")
        if vid:
            try:
                version = DocumentVersion.objects.filter(document=doc, pk=vid).first()
            except Exception:  # noqa: BLE001
                version = None
            if version is None:
                raise not_found()
        if version is None:
            raise not_found()
        if inline:
            if not can_preview(version.mime_type, version.size):
                raise ApiError(415, "unsupported_file_type", "Предпросмотр этого файла недоступен.")
        elif doc.my_access_rank < LEVEL_RANK["download"]:
            raise permission_denied("Скачивание недоступно: у вас доступ только на просмотр.")
        audit.log(
            "document.viewed" if inline else "document.downloaded",
            doc,
            request.user,
            {"version": version.version, "filename": version.original_filename},
            is_confidential=doc.confidentiality == "confidential",
        )
        return storage.stream_file(
            user_id=request.user.pk,
            key=version.storage_key,
            filename=version.original_filename,
            mime=version.mime_type,
            size=version.size,
            inline=inline,
        )


def access_payload(doc):
    grants = doc.grants.select_related(
        "user__profile__department", "granted_by__profile__department"
    ).order_by("created_at")
    return {
        "document_id": doc.pk,
        "confidentiality": doc.confidentiality,
        "grants": [
            {
                "id": g.pk,
                "user": user_short(g.user),
                "level": g.level,
                "granted_by": user_short(g.granted_by) if g.granted_by_id else None,
                "created_at": g.created_at,
            }
            for g in grants
        ],
        "inherited": inherited_access(doc),
    }


class DocumentAccessView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["manage"])
        return Response(access_payload(doc))

    @extend_schema(request=DocumentAccessPutSerializer, responses={200: dict})
    def put(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["manage"])
        ser = DocumentAccessPutSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        doc = services.set_access(
            request.user, pk, confidentiality=d.get("confidentiality"), grants=d.get("grants")
        )
        return Response(access_payload(Document.objects.get(pk=pk)))


class DocumentArchiveView(APIView):
    @extend_schema(request=ArchiveSerializer, responses={200: dict})
    def post(self, request, pk):
        doc = doc_or_404(request.user, pk)
        require_rank(doc, LEVEL_RANK["manage"])
        ser = ArchiveSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.set_archived(request.user, pk, ser.validated_data["archived"])
        return detail_response(request.user, pk)


# ------------------------------------------------------------------ categories
class CategoriesView(APIView):
    def get_permissions(self):
        return (
            [HasPerm("documents.manage_categories")()]
            if self.request.method == "POST"
            else [IsActiveAuthenticated()]
        )

    @extend_schema(responses={200: list})
    def get(self, request):
        p = request.query_params
        visible_docs = (
            Document.objects.visible_to(request.user)
            .filter(category=OuterRef("pk"))
            .order_by()
            .values("category")
            .annotate(c=Count("pk"))
            .values("c")
        )
        qs = DocumentCategory.objects.select_related("department").annotate(
            documents_count=Coalesce(Subquery(visible_docs, output_field=IntegerField()), 0)
        )
        dept = p.get("department")
        if dept == "none":
            qs = qs.filter(department__isnull=True)
        elif dept:
            qs = qs.filter(department_id__in=parse_uuid_list(dept))
        active = parse_bool(p.get("is_active", "true")) if p.get("is_active") != "all" else None
        if active is not None:
            qs = qs.filter(is_active=active)
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "department": (
                    ["department__name", "sort_order", "name"],
                    ["-department__name", "sort_order", "name"],
                ),
                "sort_order": (["sort_order", "name"], ["-sort_order", "name"]),
                "name": (["name"], ["-name"]),
            },
            "sort_order",
        )
        return Response([category_payload(c) for c in qs])

    @extend_schema(request=CategoryCreateSerializer, responses={201: dict})
    def post(self, request):
        ser = CategoryCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        cat = services.create_category(request.user, ser.validated_data)
        cat = DocumentCategory.objects.select_related("department").get(pk=cat.pk)
        return Response(category_payload(cat, 0), status=201)


def _cat_or_404(pk):
    cat = DocumentCategory.objects.select_related("department").filter(pk=pk).first()
    if cat is None:
        raise not_found()
    return cat


class CategoryDetailView(APIView):
    permission_classes = [HasPerm("documents.manage_categories")]

    @extend_schema(request=CategoryPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        cat = _cat_or_404(pk)
        ser = CategoryPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        services.update_category(request.user, cat, ser.validated_data)
        cat = _cat_or_404(pk)
        count = Document.objects.visible_to(request.user).filter(category=cat).count()
        return Response(category_payload(cat, count))


class CategoryAccessPermission(IsActiveAuthenticated):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        ctx = get_access_context(request.user)
        if not (ctx.has_perm("documents.manage_categories") or ctx.has_perm("roles.manage")):
            raise permission_denied()
        return True


def category_access_payload(cat):
    grants = (
        CategoryAccess.objects.filter(category=cat)
        .select_related("user__profile__department", "department", "granted_by__profile__department")
        .order_by("created_at")
    )
    from apps.accounts.presenters import dept_short

    return {
        "category_id": cat.pk,
        "grants": [
            {
                "id": g.pk,
                "user": user_short(g.user) if g.user_id else None,
                "department": dept_short(g.department) if g.department_id else None,
                "level": g.level,
                "granted_by": user_short(g.granted_by) if g.granted_by_id else None,
                "created_at": g.created_at,
            }
            for g in grants
        ],
    }


class CategoryAccessView(APIView):
    permission_classes = [CategoryAccessPermission]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(category_access_payload(_cat_or_404(pk)))

    @extend_schema(request=CategoryAccessPutSerializer, responses={200: dict})
    def put(self, request, pk):
        cat = _cat_or_404(pk)
        ser = CategoryAccessPutSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.replace_category_grants(request.user, cat, ser.validated_data["grants"])
        return Response(category_access_payload(cat))
