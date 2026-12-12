import uuid

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasScopedPerm as HasPerm
from apps.common import storage
from apps.common.exceptions import not_found
from apps.common.files import validate_upload

from . import access
from . import services_materials as svc
from .models import Course
from .serializers import MaterialCreateSerializer, MaterialPatchSerializer
from .views import _paged, _perm, _uuid_filter


def material_payload(m, user):
    return {
        "id": m.pk,
        "group_id": m.group_id,
        "course_id": m.course_id,
        "title": m.title,
        "description": m.description,
        "kind": m.kind,
        "url": m.url or None if svc.shows_content(user, m) else None,
        "file": (
            {
                "filename": m.original_filename,
                "mime_type": m.mime_type,
                "size": m.size,
                "download_url": f"/api/v1/learning-materials/{m.pk}/download/",
            }
            if m.kind == "file"
            else None
        ),
        "is_visible": m.is_visible,
        "available_from": m.available_from,
        "status": "available" if svc.is_available(m) else "hidden",
        "created_at": m.created_at,
    }


def _materials(user):
    return access.materials_for(user).select_related("group__branch")


def _material(request, pk):
    return access.get_or_404(_materials(request.user), pk)


class MaterialsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.learning_materials.view", "education.learning_materials.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _uuid_filter(request, _materials(request.user), "group", "group_id")
        qs = _uuid_filter(request, qs, "course", "course_id")
        return _paged(request, qs.order_by("-created_at", "id"), lambda m: material_payload(m, request.user))

    @extend_schema(request={"multipart/form-data": dict}, responses={201: dict})
    def post(self, request):
        ser = MaterialCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        group = course = None
        if d.get("group_id"):
            group = access.get_or_404(access.groups_for(request.user), d["group_id"])
        else:
            course = access.get_or_404(Course.objects.all(), d["course_id"])
        f = request.FILES.get("file")
        info = validate_upload(f) if f is not None else None
        with storage.UploadGuard() as guard:
            upload = None
            if f is not None:
                key = f"education/materials/{uuid.uuid4()}"
                guard.put(key, f)
                upload = (key, info)
            m = svc.create_material(request.user, group, course, d, upload)
        return Response(material_payload(_materials(request.user).get(pk=m.pk), request.user), status=201)


class MaterialDetailView(APIView):
    def get_permissions(self):
        write = {
            "PATCH": "education.learning_materials.update",
            "DELETE": "education.learning_materials.archive",
        }
        return [HasPerm(write.get(self.request.method, "education.learning_materials.view"))()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(material_payload(_material(request, pk), request.user))

    @extend_schema(request=MaterialPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        m = _material(request, pk)
        ser = MaterialPatchSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        svc.update_material(request.user, m, dict(ser.validated_data))
        return Response(material_payload(_materials(request.user).get(pk=pk), request.user))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        svc.archive_material(request.user, _material(request, pk))
        return Response(status=204)


class MaterialDownloadView(APIView):
    permission_classes = [HasPerm("education.learning_materials.view")]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk):
        m = _material(request, pk)
        if m.kind != "file":
            raise not_found()
        svc.check_download(request.user, m)
        svc.log_download(request.user, m)
        return storage.stream_file(
            user_id=request.user.pk,
            key=m.storage_key,
            filename=m.original_filename,
            mime=m.mime_type,
            size=m.size,
        )
