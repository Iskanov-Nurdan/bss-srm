"""Excel: экспорт смен и табеля, импорт смен (контракт §16.9).

Импорт идёт «всё или ничего»: строки применяются через services (те же права, проверки, закрытый период),
при любой ошибке транзакция откатывается. dry_run проходит тот же путь и всегда откатывается -
предпросмотр показывает ровно те ошибки, что будут при применении.
"""

import datetime as dt
import io
import re
from collections import defaultdict

from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.http import HttpResponse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit import services as audit
from apps.common.exceptions import ApiError, validation_error
from apps.common.storage import content_disposition
from apps.notifications.services import notify
from apps.organizations.models import Branch

from . import services
from .access import can_manage_user
from .models import Shift, ShiftStatus

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 3000
MAX_ERRORS = 200

SHIFT_COLUMNS = [
    "Email",
    "Сотрудник",
    "Отдел",
    "Дата",
    "Начало",
    "Конец",
    "Перерыв, мин",
    "Филиал",
    "Примечание",
]
SOURCE_LABELS = {"schedule": "По графику", "manual": "Вручную", "swap": "Обмен"}

DAY_CODES = {
    "scheduled": "·",
    "present": "Я",
    "late": "ОП",
    "absent": "ПР",
    "day_off": "В",
    "holiday": "П",
    "incomplete": "НУ",
    "sick": "Б",
    "vacation": "ОТ",
    "excused": "УП",
    "unpaid": "ДО",
    "trip": "К",
}
DAY_LABELS = {
    "present": "Явка",
    "late": "Опоздание",
    "absent": "Прогул/неявка",
    "incomplete": "Нет отметки ухода",
    "day_off": "Выходной",
    "holiday": "Праздник",
    "sick": "Больничный",
    "vacation": "Отпуск",
    "excused": "Уважительная причина",
    "unpaid": "Отпуск без содержания",
    "trip": "Командировка",
    "scheduled": "Смена впереди",
}
DAY_FILLS = {
    "present": "DCFCE7",
    "late": "FEF3C7",
    "absent": "FEE2E2",
    "incomplete": "FFEDD5",
    "holiday": "DBEAFE",
    "sick": "EDE9FE",
    "vacation": "E0F2FE",
    "excused": "F1F5F9",
    "unpaid": "F1F5F9",
    "trip": "CCFBF1",
}


# ---------------------------------------------------------------- общее
def _wb():
    from openpyxl import Workbook

    return Workbook()


def _header(ws, row, values):
    from openpyxl.styles import Alignment, Font, PatternFill

    for c, v in enumerate(values, start=1):
        cell = ws.cell(row=row, column=c, value=v)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E2E8F0")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _response(wb, filename):
    out = io.BytesIO()
    wb.save(out)
    resp = HttpResponse(out.getvalue(), content_type=XLSX)
    resp["Content-Disposition"] = content_disposition("attachment", filename)
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def _hm(value, tz):
    return value.astimezone(tz).strftime("%H:%M")


def _hours(minutes):
    return round((minutes or 0) / 60, 2)


# ---------------------------------------------------------------- экспорт смен
def export_shifts(actor, shifts, start, end):
    """shifts - уже отфильтрованный по видимости queryset (select_related user/profile/branch)."""
    from openpyxl.utils import get_column_letter

    org_tz = services.org_tz()
    shifts = list(shifts)
    wb = _wb()
    ws = wb.active
    ws.title = "Смены"
    _header(ws, 1, [*SHIFT_COLUMNS, "Источник"])
    for r, s in enumerate(shifts, start=2):
        tz = s.branch.tz if s.branch_id else org_tz
        dept = getattr(getattr(s.user, "profile", None), "department", None)
        values = [
            s.user.email,
            s.user.full_name,
            dept.name if dept else "",
            s.date,
            _hm(s.start_at, tz),
            _hm(s.end_at, tz),
            s.break_minutes,
            s.branch.name if s.branch_id else "",
            s.note,
            SOURCE_LABELS.get(s.source, s.source),
        ]
        for c, v in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            if c == 4:
                cell.number_format = "DD.MM.YYYY"
    for c, w in enumerate([30, 28, 18, 12, 9, 9, 13, 18, 30, 13], start=1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(SHIFT_COLUMNS) + 1)}{max(len(shifts) + 1, 1)}"

    # сетка «сотрудники × дни» для чтения/печати
    grid = wb.create_sheet("Сетка")
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    _header(grid, 1, ["Сотрудник", *[d.strftime("%d.%m") for d in days]])
    by_user = defaultdict(dict)
    names = {}
    for s in shifts:
        tz = s.branch.tz if s.branch_id else org_tz
        by_user[s.user_id][s.date] = f"{_hm(s.start_at, tz)}–{_hm(s.end_at, tz)}"
        names[s.user_id] = s.user.full_name
    for r, uid in enumerate(sorted(by_user, key=lambda u: names[u]), start=2):
        grid.cell(row=r, column=1, value=names[uid])
        for c, d in enumerate(days, start=2):
            grid.cell(row=r, column=c, value=by_user[uid].get(d, ""))
    grid.column_dimensions["A"].width = 28
    for c in range(2, len(days) + 2):
        grid.column_dimensions[get_column_letter(c)].width = 12
    grid.freeze_panes = "B2"

    audit.log(
        "shift.exported",
        None,
        actor,
        {"start": start, "end": end, "count": len(shifts)},
        object_type="shift",
        object_id="export",
        object_repr=f"Смены {start:%d.%m.%Y}–{end:%d.%m.%Y}",
    )
    return _response(wb, f"shifts-{start.isoformat()}_{end.isoformat()}.xlsx")


def shift_template():
    from openpyxl.utils import get_column_letter

    wb = _wb()
    ws = wb.active
    ws.title = "Смены"
    _header(ws, 1, SHIFT_COLUMNS)
    example = [
        "ivanov@corp.kg",
        "Иванов Иван (не обязательно)",
        "",
        services.local_date(timezone.now()),
        "09:00",
        "18:00",
        60,
        "",
        "",
    ]
    for c, v in enumerate(example, start=1):
        cell = ws.cell(row=2, column=c, value=v)
        if c == 4:
            cell.number_format = "DD.MM.YYYY"
    for c, w in enumerate([30, 28, 18, 12, 9, 9, 13, 18, 30], start=1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = "A2"
    help_ws = wb.create_sheet("Как заполнять")
    rows = [
        "Обязательные колонки: Email, Дата, Начало, Конец. Остальные - по желанию.",
        "Email - рабочая почта сотрудника в CRM. Колонки «Сотрудник» и «Отдел» при импорте не читаются.",
        "Дата - ДД.ММ.ГГГГ или ячейка с датой. Время - ЧЧ:ММ. Если конец раньше начала - смена ночная.",
        "Перерыв - минуты (0–240), пусто = 0. Филиал - название как в CRM; пусто = филиал сотрудника.",
        "Если у сотрудника на эту дату уже есть смена - она будет изменена, иначе создана новая.",
        "Импорт выполняется целиком: при любой ошибке ничего не сохраняется.",
    ]
    for r, text in enumerate(rows, start=1):
        help_ws.cell(row=r, column=1, value=text)
    help_ws.column_dimensions["A"].width = 110
    return _response(wb, "shifts-template.xlsx")


# ---------------------------------------------------------------- экспорт табеля
def export_timesheet(actor, data):
    """data - payload TimesheetView (build_timesheet)."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = _wb()
    ws = wb.active
    month = dt.date.fromisoformat(data["month"] + "-01")
    ws.title = f"Табель {month:%m.%Y}"
    closed = data["period"]["status"] == "closed"
    ws.cell(row=1, column=1, value=f"Табель учёта рабочего времени за {month:%m.%Y}").font = Font(
        bold=True, size=14
    )
    ws.cell(row=2, column=1, value="Период закрыт" if closed else "Период открыт (данные могут измениться)")
    dates = [dt.date.fromisoformat(d) for d in data["dates"]]
    holidays = set(data["holidays"])
    totals = ["Отработано, ч", "План, ч", "Опоздания, мин", "Сверхурочно, ч", "Явок", "Опозданий", "Неявок"]
    head = 4
    _header(ws, head, ["Сотрудник", "Отдел", *[str(d.day) for d in dates], *totals])
    first_day_col = 3
    for i, d in enumerate(dates):
        cell = ws.cell(row=head, column=first_day_col + i)
        if d.isoformat() in holidays:
            cell.fill = PatternFill("solid", fgColor="DBEAFE")
        elif d.weekday() >= 5:
            cell.fill = PatternFill("solid", fgColor="F1F5F9")
    for r, row in enumerate(data["rows"], start=head + 1):
        u = row["user"]
        ws.cell(row=r, column=1, value=u["full_name"])
        ws.cell(row=r, column=2, value=(u.get("department") or {}).get("name", ""))
        for i, d in enumerate(dates):
            c = row["days"].get(d.isoformat())
            cell = ws.cell(row=r, column=first_day_col + i)
            if not c:
                continue
            code = DAY_CODES.get(c["status"], "")
            if c["status"] in ("present", "late", "incomplete") and c["worked_minutes"]:
                code = f"{code} {round(c['worked_minutes'] / 60, 1):g}"
            cell.value = code
            cell.alignment = Alignment(horizontal="center")
            if c["status"] in DAY_FILLS:
                cell.fill = PatternFill("solid", fgColor=DAY_FILLS[c["status"]])
        t = row["totals"]
        col = first_day_col + len(dates)
        for j, v in enumerate(
            [
                _hours(t["worked_minutes"]),
                _hours(t["planned_minutes"]),
                t["late_minutes"],
                _hours(t["overtime_minutes"]),
                t["days_present"],
                t["days_late"],
                t["days_absent"],
            ]
        ):
            ws.cell(row=r, column=col + j, value=v).font = Font(bold=j == 0)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 18
    for i in range(len(dates)):
        ws.column_dimensions[get_column_letter(first_day_col + i)].width = 7
    for j in range(len(totals)):
        ws.column_dimensions[get_column_letter(first_day_col + len(dates) + j)].width = 12
    ws.row_dimensions[head].height = 30
    ws.freeze_panes = ws.cell(row=head + 1, column=first_day_col)

    legend_row = head + len(data["rows"]) + 3
    ws.cell(row=legend_row, column=1, value="Обозначения").font = Font(bold=True)
    for k, (status, label) in enumerate(DAY_LABELS.items(), start=1):
        code_cell = ws.cell(row=legend_row + k, column=1, value=DAY_CODES[status])
        if status in DAY_FILLS:
            code_cell.fill = PatternFill("solid", fgColor=DAY_FILLS[status])
        ws.cell(row=legend_row + k, column=2, value=label)
    ws.cell(row=legend_row + len(DAY_LABELS) + 1, column=1, value="Число после кода - отработано часов.")

    audit.log(
        "timesheet.exported",
        None,
        actor,
        {"month": data["month"], "rows": len(data["rows"])},
        object_type="timesheet",
        object_id=data["month"],
        object_repr=f"Табель {month:%m.%Y}",
    )
    return _response(wb, f"timesheet-{data['month']}.xlsx")


# ---------------------------------------------------------------- импорт смен
HEADER_ALIASES = {
    "email": {"email", "e-mail", "почта", "эл. почта", "электронная почта"},
    "date": {"дата", "date", "день"},
    "start": {"начало", "start", "с"},
    "end": {"конец", "окончание", "end", "по"},
    "break": {"перерыв", "перерыв, мин", "перерыв (мин)", "break"},
    "branch": {"филиал", "branch"},
    "note": {"примечание", "комментарий", "note"},
}
REQUIRED = ("email", "date", "start", "end")
FIELD_LABELS = {
    "email": "Email",
    "date": "Дата",
    "start": "Начало",
    "end": "Конец",
    "break": "Перерыв",
    "branch": "Филиал",
    "note": "Примечание",
}
TIME_RE = re.compile(r"^\s*(\d{1,2})[:.](\d{2})(?::\d{2})?\s*$")
DATE_RE = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*$")


class RowError(Exception):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field
        self.message = message


def _norm(v):
    return re.sub(r"\s+", " ", str(v or "").strip().lower())


def _map_header(row):
    mapping = {}
    for idx, v in enumerate(row):
        key = _norm(v)
        for field, aliases in HEADER_ALIASES.items():
            if key in aliases and field not in mapping:
                mapping[field] = idx
    missing = [FIELD_LABELS[f] for f in REQUIRED if f not in mapping]
    if missing:
        raise validation_error({"file": [f"Нет обязательных колонок: {', '.join(missing)}."]})
    return mapping


def _parse_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v or "").strip()
    m = DATE_RE.match(s)
    try:
        if m:
            return dt.date(int(m[3]), int(m[2]), int(m[1]))
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        raise RowError("date", "Дата в формате ДД.ММ.ГГГГ.")


def _parse_time(v, field):
    if isinstance(v, dt.datetime):
        return v.time().replace(second=0, microsecond=0)
    if isinstance(v, dt.time):
        return v.replace(second=0, microsecond=0)
    if isinstance(v, float) and 0 <= v < 1:  # доля суток
        minutes = round(v * 24 * 60)
        return dt.time(minutes // 60 % 24, minutes % 60)
    m = TIME_RE.match(str(v or ""))
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise RowError(field, "Время в формате ЧЧ:ММ.")
    return dt.time(int(m[1]), int(m[2]))


def _parse_break(v):
    if v in (None, ""):
        return 0
    try:
        n = int(float(str(v).replace(",", ".")))
    except ValueError:
        raise RowError("break", "Перерыв - число минут.")
    if not 0 <= n <= 240:
        raise RowError("break", "Перерыв от 0 до 240 минут.")
    return n


def _read_rows(upload):
    from openpyxl import load_workbook

    if upload.size > MAX_IMPORT_BYTES:
        raise validation_error({"file": [f"Файл больше {MAX_IMPORT_BYTES // 1024 // 1024} МБ."]})
    if not upload.name.lower().endswith(".xlsx"):
        raise validation_error({"file": ["Нужен файл Excel (.xlsx)."]})
    try:
        wb = load_workbook(upload, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - любой битый файл = ошибка формата
        raise validation_error({"file": ["Не удалось прочитать файл Excel."]})
    ws = wb["Смены"] if "Смены" in wb.sheetnames else wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    header = next(it, None)
    if header is None:
        raise validation_error({"file": ["Файл пустой."]})
    mapping = _map_header(header)
    rows = []
    for n, row in enumerate(it, start=2):
        if not any(v not in (None, "") for v in row):
            continue
        if len(rows) >= MAX_IMPORT_ROWS:
            raise validation_error({"file": [f"Не больше {MAX_IMPORT_ROWS} строк за один импорт."]})
        rows.append((n, {f: (row[i] if i < len(row) else None) for f, i in mapping.items()}))
    wb.close()
    if not rows:
        raise validation_error({"file": ["В файле нет строк со сменами."]})
    return rows


def _api_error_message(e):
    if e.details:
        msgs = [m for v in e.details.values() for m in (v if isinstance(v, list) else [v])]
        if msgs:
            return " ".join(str(m) for m in msgs)
    return e.message


def import_shifts(actor, upload, *, dry_run):
    rows = _read_rows(upload)
    emails = {_norm(r["email"]) for _, r in rows if r.get("email")}
    users = {
        u.email_lc: u
        for u in User.objects.annotate(email_lc=Lower("email"))
        .filter(email_lc__in=emails, is_active=True)
        .select_related("profile__branch")
    }
    branches = {_norm(b.name): b for b in Branch.objects.filter(is_active=True).select_related("company")}
    org_tz = services.org_tz()
    manage_cache = {}

    errors = []
    parsed = []
    seen = {}
    for n, r in rows:
        try:
            email = _norm(r.get("email"))
            if not email:
                raise RowError("email", "Не указан email.")
            user = users.get(email)
            if user is None:
                raise RowError("email", "Активный сотрудник с таким email не найден.")
            if user.pk not in manage_cache:
                manage_cache[user.pk] = can_manage_user(actor, user, "schedules.manage")
            if not manage_cache[user.pk]:
                raise RowError("email", "Нет прав планировать смены этого сотрудника.")
            day = _parse_date(r.get("date"))
            start_t = _parse_time(r.get("start"), "start")
            end_t = _parse_time(r.get("end"), "end")
            if start_t == end_t:
                raise RowError("end", "Начало и конец совпадают.")
            brk = _parse_break(r.get("break"))
            branch_name = _norm(r.get("branch"))
            if branch_name:
                branch = branches.get(branch_name)
                if branch is None:
                    raise RowError("branch", "Филиал не найден или не активен.")
            else:
                branch = getattr(getattr(user, "profile", None), "branch", None)
                if branch is not None and not branch.is_active:
                    branch = None
            key = (user.pk, day)
            if key in seen:
                raise RowError("date", f"Повтор: эта смена уже есть в строке {seen[key]}.")
            seen[key] = n
            start_at, end_at = services.shift_times(day, start_t, end_t, branch.tz if branch else org_tz)
            note = str(r.get("note") or "").strip()[:255]
            parsed.append(
                (
                    n,
                    user,
                    {
                        "date": day,
                        "start_at": start_at,
                        "end_at": end_at,
                        "break_minutes": brk,
                        "branch": branch,
                        "note": note,
                    },
                )
            )
        except RowError as e:
            errors.append({"row": n, "field": e.field, "message": e.message})
        if len(errors) >= MAX_ERRORS:
            break

    created = updated = unchanged = 0
    touched = defaultdict(list)
    if not errors:
        with transaction.atomic():
            existing = {
                (s.user_id, s.date): s
                for s in Shift.objects.filter(
                    user__in={u.pk for _, u, _ in parsed},
                    date__in={d["date"] for _, _, d in parsed},
                    status=ShiftStatus.PLANNED,
                )
            }
            for n, user, data in parsed:
                try:
                    with transaction.atomic():
                        cur = existing.get((user.pk, data["date"]))
                        if cur is None:
                            services.create_shift(actor, {**data, "user": user}, notify_user=False)
                            created += 1
                        else:
                            before = (cur.start_at, cur.end_at, cur.break_minutes, cur.branch_id, cur.note)
                            after = (
                                data["start_at"],
                                data["end_at"],
                                data["break_minutes"],
                                data["branch"].pk if data["branch"] else None,
                                data["note"],
                            )
                            if before == after:
                                unchanged += 1
                                continue
                            services.update_shift(actor, cur, data, notify_user=False)
                            updated += 1
                        touched[user.pk].append(data["date"])
                except ApiError as e:
                    errors.append({"row": n, "field": "", "message": _api_error_message(e)})
                except IntegrityError:
                    errors.append({"row": n, "field": "", "message": "Конфликт с существующей сменой."})
                if len(errors) >= MAX_ERRORS:
                    break
            if errors or dry_run:
                transaction.set_rollback(True)
            else:
                _notify_imported(actor, touched)
                audit.log(
                    "shift.imported",
                    None,
                    actor,
                    {"file": upload.name, "rows": len(rows), "created": created, "updated": updated},
                    object_type="shift",
                    object_id="import",
                    object_repr=upload.name[:200],
                )
    applied = not errors and not dry_run
    return {
        "dry_run": dry_run,
        "applied": applied,
        "total": len(rows),
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "errors": sorted(errors, key=lambda e: e["row"]),
    }


def _notify_imported(actor, touched):
    stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S%f")
    by_id = {u.pk: u for u in User.objects.filter(pk__in=touched.keys())}
    for uid, dates in touched.items():
        dates = sorted(dates)
        notify(
            [by_id[uid]],
            "shift_assigned",
            "Ваш график обновлён",
            body=f"Смен: {len(dates)}, с {dates[0]:%d.%m.%Y} по {dates[-1]:%d.%m.%Y}",
            payload={"date": dates[0].isoformat()},
            dedup_key=f"shift_import:{uid}:{stamp}",
            actor=actor,
        )
