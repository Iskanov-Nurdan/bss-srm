"""Расчёт дня табеля - чистая функция без БД (WORKFORCE §3.2)."""

import datetime as dt
from dataclasses import dataclass, field

BREAK_THRESHOLD_MIN = 240  # перерыв вычитается, если отработано больше 4 ч


@dataclass
class ShiftIn:
    start_at: dt.datetime
    end_at: dt.datetime
    break_minutes: int = 0
    grace_minutes: int = 0


@dataclass
class MarkIn:
    kind: str  # "in" | "out"
    at: dt.datetime


@dataclass
class DayResult:
    status: str
    planned_minutes: int = 0
    worked_minutes: int = 0
    late_minutes: int = 0
    early_leave_minutes: int = 0
    overtime_minutes: int = 0
    actual_overtime_minutes: int = 0
    first_in: dt.datetime | None = None
    last_out: dt.datetime | None = None
    intervals: list = field(default_factory=list)


def _minutes(delta: dt.timedelta) -> int:
    return max(0, int(delta.total_seconds() // 60))


def compute_day(
    *,
    shift: ShiftIn | None,
    marks: list[MarkIn],
    now: dt.datetime,
    is_holiday: bool = False,
    approved_overtime: int = 0,
) -> DayResult:
    marks = sorted(marks, key=lambda m: m.at)
    intervals = []
    open_in = None
    unclosed = False
    for m in marks:
        if m.kind == "in":
            if open_in is not None:
                unclosed = True  # повторный in без out: предыдущий интервал незавершён
            open_in = m.at
        elif open_in is not None:
            intervals.append((open_in, m.at))
            open_in = None
        # out без in игнорируется
    if open_in is not None:
        unclosed = True

    first_in = next((m.at for m in marks if m.kind == "in"), None)
    last_out = next((m.at for m in reversed(marks) if m.kind == "out"), None)
    raw = sum(_minutes(b - a) for a, b in intervals)

    planned = 0
    brk = 0
    if shift is not None:
        brk = shift.break_minutes
        planned = max(0, _minutes(shift.end_at - shift.start_at) - brk)
    worked = raw - brk if raw > BREAK_THRESHOLD_MIN else raw
    worked = max(0, worked)

    res = DayResult(
        status="day_off",
        planned_minutes=planned,
        worked_minutes=worked,
        overtime_minutes=max(0, approved_overtime),
        first_in=first_in,
        last_out=last_out,
        intervals=intervals,
    )

    if shift is None:
        if marks:
            res.status = "incomplete" if unclosed else "present"
        else:
            res.status = "holiday" if is_holiday else "day_off"
        return res

    if first_in is not None:
        res.late_minutes = _minutes(first_in - (shift.start_at + dt.timedelta(minutes=shift.grace_minutes)))
    if last_out is not None and not unclosed:
        res.early_leave_minutes = _minutes(shift.end_at - last_out)
    res.actual_overtime_minutes = max(0, worked - planned)

    if not marks:
        # смена ещё не закончилась - пока не прогул
        res.status = "absent" if now >= shift.end_at else "scheduled"
        return res
    if unclosed:
        res.status = "incomplete"
    elif res.late_minutes > 0:
        res.status = "late"
    else:
        res.status = "present"
    return res
