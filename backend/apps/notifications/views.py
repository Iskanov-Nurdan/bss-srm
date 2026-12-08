from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import validation_error
from apps.common.filters import parse_bool, parse_dt_param
from apps.common.pagination import StandardPagination
from apps.common.utils import parse_csv

from . import ws
from .models import Notification


def payload(n):
    return {
        "id": n.pk,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "payload": n.payload,
        "is_read": n.is_read,
        "read_at": n.read_at,
        "created_at": n.created_at,
    }


class NotificationsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        user = request.user
        qs = Notification.objects.filter(recipient=user)
        unread = qs.filter(is_read=False).count()
        is_read = parse_bool(request.query_params.get("is_read"))
        if is_read is not None:
            qs = qs.filter(is_read=is_read)
        types = parse_csv(request.query_params.get("type"))
        if types:
            qs = qs.filter(type__in=types)
        qs = qs.order_by("-created_at", "-id")
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request)
        return Response(pager.paginated_data([payload(n) for n in page], unread_count=unread))


class ReadSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=100)
    all = serializers.BooleanField(required=False)
    before = serializers.DateTimeField(required=False)


class NotificationsReadView(APIView):
    @extend_schema(request=ReadSerializer, responses={200: dict})
    def post(self, request):
        ser = ReadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if not d.get("ids") and not d.get("all"):
            raise validation_error({"ids": ["Передайте ids или all=true."]})
        user = request.user
        now = timezone.now()
        with transaction.atomic():
            qs = Notification.objects.filter(recipient=user, is_read=False)
            if d.get("all"):
                if d.get("before"):
                    qs = qs.filter(created_at__lte=d["before"])
            else:
                qs = qs.filter(pk__in=d["ids"])
            ids = list(qs.values_list("pk", flat=True))
            updated = Notification.objects.filter(pk__in=ids).update(is_read=True, read_at=now)
            unread = Notification.objects.filter(recipient=user, is_read=False).count()
            data = {"unread_count": unread}
            if d.get("all") and not d.get("before"):
                data["all"] = True
            else:
                data["ids"] = [str(i) for i in ids]
            if updated:
                transaction.on_commit(lambda: ws.send_to_user(user.pk, "notification.read", data))
        return Response({"updated": updated, "unread_count": unread})


__all__ = ["parse_dt_param"]
