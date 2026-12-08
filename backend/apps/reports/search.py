from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.presenters import dept_short, user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import validation_error
from apps.documents.models import Document
from apps.tasks import selectors
from apps.tasks.models import Task


class SearchView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            raise validation_error({"q": ["Минимум 2 символа."]})
        try:
            limit = min(max(int(request.query_params.get("limit", 5)), 1), 20)
        except ValueError:
            limit = 5
        user = request.user
        tasks = selectors.apply_filters(
            Task.objects.visible_to(user).select_related("department"), {"search": q}, user
        ).order_by("-created_at")
        docs = (
            Document.objects.visible_to(user)
            .select_related("category")
            .filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(tags__overlap=[q.lower()]))
            .order_by("-updated_at")
        )
        result = {
            "tasks": {
                "total": tasks.count(),
                "items": [
                    {
                        "id": t.pk,
                        "number": t.number,
                        "title": t.title,
                        "status": t.status,
                        "department": dept_short(t.department),
                    }
                    for t in tasks[:limit]
                ],
            },
            "documents": {
                "total": docs.count(),
                "items": [
                    {"id": d.pk, "title": d.title, "category": {"id": d.category_id, "name": d.category.name}}
                    for d in docs[:limit]
                ],
            },
            "users": None,
        }
        if get_access_context(user).has_perm("users.view"):
            uq = User.objects.filter(is_active=True).select_related("profile__department")
            for w in q.split():
                uq = uq.filter(
                    Q(first_name__icontains=w)
                    | Q(last_name__icontains=w)
                    | Q(email__icontains=w)
                    | Q(profile__position__icontains=w)
                )
            uq = uq.order_by("last_name", "first_name")
            result["users"] = {"total": uq.count(), "items": [user_short(u) for u in uq[:limit]]}
        return Response(result)
