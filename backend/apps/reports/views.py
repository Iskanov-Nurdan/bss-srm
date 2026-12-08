import datetime as dt
import hashlib

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm
from apps.accounts.presenters import dept_short, user_short
from apps.accounts.scopes import get_access_context
from apps.common.exceptions import ApiError, validation_error
from apps.common.utils import parse_uuid_list
from apps.organizations.models import Organization
from apps.tasks.models import Task, TaskHistory

from . import dashboard_cache, metrics


def _ctx(request, dashboard=False):
    org = Organization.objects.get_solo()
    period = metrics.parse_period(request.query_params, org)
    depts = metrics.resolve_departments(
        request.user, request.query_params.get("department"), dashboard=dashboard
    )
    return org, period, depts


# ------------------------------------------------------------------ данные отчётов
def employees_rows(request, period, depts):
    p = request.query_params
    user_ids = parse_uuid_list(p.get("user")) or None
    rows = metrics.employees_metrics(depts, period, user_ids=user_ids)
    search = (p.get("search") or "").strip().lower()
    if search:
        rows = [
            (u, m)
            for u, m in rows
            if all(w in f"{u.last_name} {u.first_name} {u.middle_name}".lower() for w in search.split())
        ]
    ordering = p.get("ordering") or "full_name"
    desc = ordering.startswith("-")
    key = ordering.lstrip("-")
    keys = {
        "full_name": lambda r: (r[0].last_name.lower(), r[0].first_name.lower()),
        "completed_count": lambda r: r[1]["completed_count"],
        "completed_weighted": lambda r: r[1]["completed_weighted"],
        "on_time_rate": lambda r: (r[1]["on_time_rate"] is None, r[1]["on_time_rate"] or 0),
        "avg_quality": lambda r: (r[1]["avg_quality"] is None, r[1]["avg_quality"] or 0),
        "overdue_now": lambda r: r[1]["overdue_now"],
    }
    rows.sort(key=keys.get(key, keys["full_name"]), reverse=desc)
    return rows


def employees_payload(rows):
    return [{"user": user_short(u), **m} for u, m in rows]


def departments_payload(rows):
    return [
        {
            **{k: v for k, v in r.items() if k not in ("department", "on_review_now")},
            "department": dept_short(r["department"]),
        }
        for r in rows
    ]


class OverviewView(APIView):
    permission_classes = [HasPerm("reports.view")]

    @extend_schema(responses={200: dict})
    def get(self, request):
        _, period, depts = _ctx(request)
        data = metrics.overview(depts, period)
        data["departments"] = [dept_short(d) for d in data["departments"]]
        return Response(data)


class DepartmentsReportView(APIView):
    permission_classes = [HasPerm("reports.view")]

    @extend_schema(responses={200: dict})
    def get(self, request):
        _, period, depts = _ctx(request)
        return Response(
            {
                "period": period.payload(),
                "results": departments_payload(metrics.departments_metrics(depts, period)),
            }
        )


class EmployeesReportView(APIView):
    permission_classes = [HasPerm("reports.view")]

    @extend_schema(responses={200: dict})
    def get(self, request):
        _, period, depts = _ctx(request)
        return Response(
            {"period": period.payload(), "results": employees_payload(employees_rows(request, period, depts))}
        )


# ------------------------------------------------------------------ dashboard
def _activity(user, limit=20):
    from apps.documents.models import Document, DocumentVersion

    visible_tasks = Task.objects.visible_to(user).values("pk")
    th = (
        TaskHistory.objects.filter(
            event__in=["created", "assigned", "status_changed", "deadline_changed"], task_id__in=visible_tasks
        )
        .select_related("actor__profile__department", "task")
        .order_by("-created_at")[:limit]
    )
    items = [
        {
            "id": h.pk,
            "event": h.event,
            "actor": user_short(h.actor) if h.actor_id else None,
            "task": {"id": h.task_id, "number": h.task.number, "title": h.task.title},
            "document": None,
            "old_value": h.old_value,
            "new_value": h.new_value,
            "created_at": h.created_at,
        }
        for h in th
    ]
    docs = Document.objects.visible_to(user).values("pk")
    dv = (
        DocumentVersion.objects.filter(document_id__in=docs)
        .select_related("uploaded_by__profile__department", "document")
        .order_by("-created_at")[:limit]
    )
    items += [
        {
            "id": v.pk,
            "event": "document_uploaded",
            "actor": user_short(v.uploaded_by),
            "task": None,
            "document": {"id": v.document_id, "title": v.document.title},
            "old_value": None,
            "new_value": None,
            "created_at": v.created_at,
        }
        for v in dv
    ]
    items.sort(key=lambda i: i["created_at"], reverse=True)
    return items[:limit]


def _personal(user, period, now):
    from apps.tasks.selectors import overdue_q

    mine = Task.objects.filter(
        Q(assignee=user) | Q(pk__in=user.task_memberships.filter(role="co_assignee").values("task_id"))
    )
    active = mine.filter(status__in=metrics.ACTIVE)
    done = metrics.done_events(list(_all_depts()), period, assignee_id=user.pk).count()
    return {
        "totals": {
            "employees": 1,
            "active_tasks": active.count(),
            "overdue_tasks": active.filter(overdue_q(now)).count(),
            "on_review_tasks": active.filter(status="on_review").count(),
            "completed_tasks": done,
            "created_tasks": Task.objects.filter(
                creator=user, created_at__gte=period.start, created_at__lt=period.end
            ).count(),
        },
        "workload": _own_workload(user, now),
    }


def _all_depts():
    from apps.organizations.models import Department

    return Department.objects.values_list("pk", flat=True)


def _own_workload(user, now):
    return metrics.workload(list(_all_depts()), 1, now, user_id=user.pk)


def _workload_payload(rows):
    return [{**{k: v for k, v in r.items() if k != "user"}, "user": user_short(r["user"])} for r in rows]


class DashboardView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        user = request.user
        ctx = get_access_context(user)
        org = Organization.objects.get_solo()
        period = metrics.parse_period(request.query_params, org)
        now = timezone.now()
        try:
            wl = min(max(int(request.query_params.get("workload_limit", 20)), 1), 100)
        except ValueError:
            wl = 20
        if not ctx.has_perm("dashboard.org"):
            key = f"dash:personal:{user.pk}:{period.date_from}:{period.date_to}:{wl}"
            data = cache.get(key)
            if data is None:
                p = _personal(user, period, now)
                data = {
                    "scope": "personal",
                    "period": period.payload(),
                    "totals": p["totals"],
                    "departments": [],
                    "workload": _workload_payload(p["workload"]),
                }
                cache.set(key, data, 60)
            return Response({**data, "recent_activity": _activity(user)})
        depts = metrics.resolve_departments(user, request.query_params.get("department"), dashboard=True)
        sig = hashlib.sha1(",".join(sorted(str(i) for i in ctx.visible)).encode()).hexdigest()
        flt = ",".join(sorted(str(i) for i in depts))
        key = f"dash:{sig}:{period.date_from}:{period.date_to}:{flt}:{wl}:{dashboard_cache.dept_versions(depts)}"
        data = cache.get(key)
        if data is None:
            drows = metrics.departments_metrics(depts, period, now)
            totals = {
                "employees": sum(r["employees"] for r in drows),
                "active_tasks": sum(r["active_now"] for r in drows),
                "overdue_tasks": sum(r["overdue_now"] for r in drows),
                "on_review_tasks": sum(r["on_review_now"] for r in drows),
                "completed_tasks": sum(r["completed"] for r in drows),
                "created_tasks": sum(r["created"] for r in drows),
            }
            data = {
                "scope": "organization",
                "period": period.payload(),
                "totals": totals,
                "departments": [
                    {
                        "department": dept_short(r["department"]),
                        "active_tasks": r["active_now"],
                        "overdue_tasks": r["overdue_now"],
                        "completed_tasks": r["completed"],
                        "employees": r["employees"],
                    }
                    for r in drows
                ],
                "workload": _workload_payload(metrics.workload(depts, wl, now)),
            }
            cache.set(key, data, 60)
        return Response({**data, "recent_activity": _activity(user)})


# ------------------------------------------------------------------ экспорт
class ExportView(APIView):
    permission_classes = [HasPerm("reports.export")]

    @extend_schema(responses={200: bytes})
    def get(self, request, report):
        from . import export

        fmt = request.query_params.get("format")
        if report not in ("overview", "departments", "employees"):
            raise validation_error({"report": ["Допустимые значения: overview, departments, employees."]})
        if fmt not in ("xlsx", "pdf", "csv"):
            raise validation_error({"format": ["Допустимые значения: xlsx, pdf, csv."]})
        org, period, depts = _ctx(request)
        table = export.build_table(report, request, period, depts, org)
        return export.render(request, table, fmt, report, period, org)


__all__ = ["ApiError", "dt"]
