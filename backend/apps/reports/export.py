"""Экспорт отчётов: XLSX (openpyxl), CSV (BOM, разделитель ';'), PDF (WeasyPrint + DejaVu Sans)."""

import csv
import io

from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone

from apps.audit import services as audit
from apps.common.storage import content_disposition

from . import metrics
from .views import departments_payload, employees_payload, employees_rows  # noqa: F401

TITLES = {"overview": "Сводный отчёт", "departments": "Отчёт по отделам", "employees": "Отчёт по сотрудникам"}
CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "csv": "text/csv; charset=utf-8",
}


def _fmt(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    return v


def build_table(report, request, period, depts, org):
    from apps.organizations.models import Department

    names = list(Department.objects.filter(pk__in=depts).order_by("name").values_list("name", flat=True))
    if report == "employees":
        rows = employees_rows(request, period, depts)
        columns = [
            "Сотрудник",
            "Отдел",
            "Завершено",
            "Завершено (взвеш.)",
            "На проверке",
            "В работе",
            "Просрочено сейчас",
            "Стало просроченными",
            "Среднее время (ч)",
            "Доля в срок",
            "Среднее качество",
        ]
        body = [
            [
                u.full_name,
                (u.profile.department.name if u.profile.department_id else "—"),
                m["completed_count"],
                m["completed_weighted"],
                m["on_review_now"],
                m["active_now"],
                m["overdue_now"],
                m["became_overdue"],
                m["avg_completion_hours"],
                m["on_time_rate"],
                m["avg_quality"],
            ]
            for u, m in rows
        ]
    elif report == "departments":
        rows = metrics.departments_metrics(depts, period)
        columns = [
            "Отдел",
            "Сотрудников",
            "Создано",
            "Завершено",
            "Доля завершённых",
            "Стало просроченными",
            "Просрочено сейчас",
            "В работе сейчас",
            "Нагрузка на сотрудника",
            "Среднее время (ч)",
        ]
        body = [
            [
                r["department"].name,
                r["employees"],
                r["created"],
                r["completed"],
                r["completion_rate"],
                r["became_overdue"],
                r["overdue_now"],
                r["active_now"],
                r["load_per_employee"],
                r["avg_completion_hours"],
            ]
            for r in rows
        ]
    else:
        data = metrics.overview(depts, period)
        t = data["totals"]
        columns = ["Показатель", "Значение"]
        body = [
            ["Создано", t["created"]],
            ["Завершено", t["completed"]],
            ["Открыто сейчас", t["open_now"]],
            ["Просрочено сейчас", t["overdue_now"]],
            ["Стало просроченными", t["became_overdue"]],
            ["Среднее время выполнения (ч)", t["avg_completion_hours"]],
            ["Доля в срок", t["on_time_rate"]],
        ]
        body += [[f"Статус: {k}", v] for k, v in data["by_status"].items()]
        body += [[f"Приоритет: {k}", v] for k, v in data["by_priority"].items()]
    return {"title": TITLES[report], "columns": columns, "rows": body, "departments": names}


def _header(table, period, org, user):
    generated = timezone.now().astimezone(org.tz).strftime("%d.%m.%Y %H:%M")
    return [
        table["title"],
        f"Период: {period.date_from.strftime('%d.%m.%Y')} - {period.date_to.strftime('%d.%m.%Y')}",
        f"Отделы: {', '.join(table['departments']) or '—'}",
        f"Сформировано: {generated}, {user.full_name}",
    ]


def render(request, table, fmt, report, period, org):
    user = request.user
    header = _header(table, period, org, user)
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        for line in header:
            w.writerow([line])
        w.writerow([])
        w.writerow(table["columns"])
        for r in table["rows"]:
            w.writerow(
                ["" if v is None else str(v).replace(".", ",") if isinstance(v, float) else v for v in r]
            )
        content = ("\ufeff" + buf.getvalue()).encode("utf-8")
    elif fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font

        wb = Workbook()
        ws = wb.active
        ws.title = table["title"][:31]
        for i, line in enumerate(header, start=1):
            ws.cell(row=i, column=1, value=line).font = Font(bold=(i == 1), size=14 if i == 1 else 11)
        start = len(header) + 2
        for c, name in enumerate(table["columns"], start=1):
            ws.cell(row=start, column=c, value=name).font = Font(bold=True)
        for ri, r in enumerate(table["rows"], start=start + 1):
            for c, v in enumerate(r, start=1):
                ws.cell(row=ri, column=c, value=v)
        for c in range(1, len(table["columns"]) + 1):
            ws.column_dimensions[ws.cell(row=start, column=c).column_letter].width = 22
        out = io.BytesIO()
        wb.save(out)
        content = out.getvalue()
    else:
        html = render_to_string(
            "reports/report.html",
            {
                "header": header,
                "columns": table["columns"],
                "rows": [[_fmt(v) for v in r] for r in table["rows"]],
            },
        )
        from weasyprint import HTML

        content = HTML(string=html).write_pdf()
    audit.log(
        "report.exported",
        None,
        user,
        {
            "report": report,
            "format": fmt,
            "date_from": period.date_from,
            "date_to": period.date_to,
            "departments": table["departments"],
        },
        object_type="report",
        object_id=report,
        object_repr=table["title"],
    )
    filename = f"report-{report}-{period.date_from.isoformat()}_{period.date_to.isoformat()}.{fmt}"
    resp = HttpResponse(content, content_type=CONTENT_TYPES[fmt])
    resp["Content-Disposition"] = content_disposition("attachment", filename)
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
