import datetime as dt

from apps.timekeeping.calc import MarkIn, ShiftIn, compute_day

UTC = dt.UTC


def t(h, m=0, day=10):
    return dt.datetime(2026, 12, day, h, m, tzinfo=UTC)


SHIFT = ShiftIn(t(3), t(12), break_minutes=60, grace_minutes=5)  # 09:00-18:00 Бишкек


def test_present_with_break():
    r = compute_day(shift=SHIFT, marks=[MarkIn("in", t(2, 55)), MarkIn("out", t(12, 1))], now=t(13))
    assert r.status == "present"
    assert r.planned_minutes == 480 and r.worked_minutes == 486  # 546 мин - 60 перерыв
    assert r.late_minutes == 0 and r.early_leave_minutes == 0


def test_late_after_grace_and_early_leave():
    r = compute_day(shift=SHIFT, marks=[MarkIn("in", t(3, 20)), MarkIn("out", t(11, 30))], now=t(13))
    assert r.status == "late" and r.late_minutes == 15 and r.early_leave_minutes == 30


def test_within_grace_is_not_late():
    r = compute_day(shift=SHIFT, marks=[MarkIn("in", t(3, 4)), MarkIn("out", t(12))], now=t(13))
    assert r.status == "present" and r.late_minutes == 0


def test_absent_only_after_shift_end():
    assert compute_day(shift=SHIFT, marks=[], now=t(11)).status == "scheduled"
    assert compute_day(shift=SHIFT, marks=[], now=t(12, 1)).status == "absent"


def test_incomplete_without_out():
    r = compute_day(shift=SHIFT, marks=[MarkIn("in", t(3))], now=t(13))
    assert r.status == "incomplete" and r.worked_minutes == 0 and r.early_leave_minutes == 0


def test_short_day_no_break_deducted():
    r = compute_day(shift=SHIFT, marks=[MarkIn("in", t(3)), MarkIn("out", t(6))], now=t(13))
    assert r.worked_minutes == 180


def test_no_shift():
    assert compute_day(shift=None, marks=[], now=t(13)).status == "day_off"
    assert compute_day(shift=None, marks=[], now=t(13), is_holiday=True).status == "holiday"
    r = compute_day(shift=None, marks=[MarkIn("in", t(4)), MarkIn("out", t(6))], now=t(13))
    assert r.status == "present" and r.worked_minutes == 120 and r.planned_minutes == 0


def test_overtime_only_approved_and_actual_hint():
    marks = [MarkIn("in", t(3)), MarkIn("out", t(14))]
    r = compute_day(shift=SHIFT, marks=marks, now=t(15), approved_overtime=60)
    assert r.overtime_minutes == 60 and r.actual_overtime_minutes == 120


def test_multiple_intervals_and_stray_out():
    marks = [
        MarkIn("out", t(2)),
        MarkIn("in", t(3)),
        MarkIn("out", t(7)),
        MarkIn("in", t(8)),
        MarkIn("out", t(12)),
    ]
    r = compute_day(shift=SHIFT, marks=marks, now=t(13))
    assert r.status == "present" and r.worked_minutes == 240 + 240 - 60
