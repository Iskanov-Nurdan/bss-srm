import datetime as dt

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.education.models import Lesson, LessonSchedule, Room
from apps.education.tests.helpers import build_edu, hours_ago, lesson_body, make_student
from apps.notifications.models import Notification
from apps.organizations.models import Holiday

pytestmark = pytest.mark.django_db


@pytest.fixture
def edu(world):
    build_edu(world)
    world.room = Room.objects.create(branch=world.a, name="Ауд. 1", capacity=20)
    world.room2 = Room.objects.create(branch=world.a, name="Ауд. 2", capacity=20)
    return world


def _schedule(edu, **extra):
    body = {
        "group_id": str(edu.g1.pk),
        "weekday": 1,
        "start_time": "18:00",
        "end_time": "19:30",
        "teacher_id": str(edu.t1.pk),
        "room_id": str(edu.room.pk),
        "valid_from": "2027-03-01",
        "valid_to": "2027-03-31",
        **extra,
    }
    return body


# ------------------------------------------------------------------ расписание
def test_schedule_crud_roles_and_scope(api, edu):
    c = api(edu.mgr_a)
    res = c.post("/api/v1/lesson-schedules/", _schedule(edu), format="json")
    assert res.status_code == 201, res.data
    sid = res.data["id"]
    assert res.data["teacher"]["full_name"].startswith("Первый")
    assert api(edu.t1_user).get(f"/api/v1/lesson-schedules/{sid}/").status_code == 200  # своя группа
    assert api(edu.t2_user).get(f"/api/v1/lesson-schedules/{sid}/").status_code == 404  # группа коллеги
    assert api(edu.mgr_b).get(f"/api/v1/lesson-schedules/{sid}/").status_code == 404
    assert (
        api(edu.t1_user)
        .post("/api/v1/lesson-schedules/", _schedule(edu, weekday=2), format="json")
        .status_code
        == 403
    )
    assert api(edu.op_a).get("/api/v1/lesson-schedules/").status_code == 403
    assert api(edu.cur_user).get("/api/v1/lesson-schedules/").data["count"] == 1  # куратор группы
    bad = c.post("/api/v1/lesson-schedules/", _schedule(edu, weekday=3, end_time="17:00"), format="json")
    assert bad.status_code == 400
    assert c.post("/api/v1/lesson-schedules/", _schedule(edu, weekday=7), format="json").status_code == 400
    wrong_branch = Room.objects.create(branch=edu.b, name="Чужая", capacity=5)
    assert (
        c.post(
            "/api/v1/lesson-schedules/",
            _schedule(edu, weekday=3, room_id=str(wrong_branch.pk)),
            format="json",
        ).status_code
        == 400
    )
    assert (
        c.patch(f"/api/v1/lesson-schedules/{sid}/", {"end_time": "20:00"}, format="json").status_code == 200
    )
    assert c.delete(f"/api/v1/lesson-schedules/{sid}/").status_code == 204
    assert LessonSchedule.objects.count() == 0
    assert AuditLog.objects.filter(action__startswith="lesson_schedule.").count() == 3


def test_schedule_conflicts(api, edu):
    c = api(edu.mgr_a)
    assert c.post("/api/v1/lesson-schedules/", _schedule(edu), format="json").status_code == 201
    other = {"group_id": str(edu.g2.pk)}
    busy_teacher = c.post(
        "/api/v1/lesson-schedules/",
        _schedule(edu, **other, room_id=str(edu.room2.pk), start_time="19:00", end_time="20:00"),
        format="json",
    )
    assert busy_teacher.status_code == 409 and busy_teacher.data["error"]["code"] == "teacher_busy"
    busy_room = c.post(
        "/api/v1/lesson-schedules/",
        _schedule(edu, **other, teacher_id=str(edu.t2.pk), start_time="19:00", end_time="20:00"),
        format="json",
    )
    assert busy_room.status_code == 409 and busy_room.data["error"]["code"] == "room_busy"
    busy_group = c.post(
        "/api/v1/lesson-schedules/",
        _schedule(
            edu, teacher_id=str(edu.t2.pk), room_id=str(edu.room2.pk), start_time="19:00", end_time="20:00"
        ),
        format="json",
    )
    assert busy_group.status_code == 409 and busy_group.data["error"]["code"] == "group_busy"
    # впритык и другой срок действия - не конфликт
    assert (
        c.post(
            "/api/v1/lesson-schedules/",
            _schedule(edu, **other, start_time="19:30", end_time="20:30"),
            format="json",
        ).status_code
        == 201
    )
    later = _schedule(edu, **other, valid_from="2027-04-01", valid_to=None)
    assert c.post("/api/v1/lesson-schedules/", later, format="json").status_code == 201


def test_generate_lessons_skips_holidays_and_is_idempotent(api, edu):
    Holiday.objects.create(organization=edu.org, date=dt.date(2027, 3, 9), name="Праздник")
    c = api(edu.mgr_a)
    c.post("/api/v1/lesson-schedules/", _schedule(edu), format="json")
    url = f"/api/v1/groups/{edu.g1.pk}/lessons/generate/"
    res = c.post(url, {"date_from": "2027-03-01", "date_to": "2027-03-31"}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["created"] == 4 and res.data["skipped_holidays"] == 1 and res.data["conflicts"] == []
    first = Lesson.objects.order_by("starts_at").first()
    assert first.starts_at == dt.datetime(2027, 3, 2, 18, 0, tzinfo=edu.a.tz)
    # перегенерация: проведённое/отменённое не трогается, дубликатов нет
    Lesson.objects.filter(pk=first.pk).update(status="held", topic="Введение")
    again = c.post(url, {"date_from": "2027-03-01", "date_to": "2027-03-31"}, format="json")
    assert again.data["created"] == 0 and Lesson.objects.count() == 4
    first.refresh_from_db()
    assert first.status == "held" and first.topic == "Введение"
    # удалённое занятие может быть создано заново
    assert c.post(url, {}, format="json").status_code == 400  # у группы нет даты окончания
    assert api(edu.t1_user).post(url, {"date_to": "2027-03-31"}, format="json").status_code == 403
    assert api(edu.mgr_b).post(url, {"date_to": "2027-03-31"}, format="json").status_code == 404
    assert c.post(url, {"date_from": "2027-03-10", "date_to": "2027-03-01"}, format="json").status_code == 400
    assert AuditLog.objects.filter(action="lesson.generated").count() == 2


def test_generate_reports_conflicts_without_failing(api, edu):
    c = api(edu.mgr_a)
    c.post("/api/v1/lesson-schedules/", _schedule(edu), format="json")
    # преподаватель занят разовым занятием в первый вторник
    tz = edu.a.tz
    Lesson.objects.create(
        group=edu.g2,
        teacher=edu.t1,
        starts_at=dt.datetime(2027, 3, 2, 18, 30, tzinfo=tz),
        ends_at=dt.datetime(2027, 3, 2, 19, 0, tzinfo=tz),
    )
    res = c.post(
        f"/api/v1/groups/{edu.g1.pk}/lessons/generate/",
        {"date_from": "2027-03-01", "date_to": "2027-03-31"},
        format="json",
    )
    assert res.data["created"] == 4
    assert [(str(x["date"]), x["code"]) for x in res.data["conflicts"]] == [("2027-03-02", "teacher_busy")]


# ------------------------------------------------------------------ занятия
def test_create_lesson_and_db_overlap_guard(api, edu):
    c = api(edu.mgr_a)
    start = hours_ago(48)
    res = c.post(
        "/api/v1/lessons/",
        lesson_body(edu.g1, edu.t1, start, room_id=str(edu.room.pk), topic="Введение"),
        format="json",
    )
    assert res.status_code == 201, res.data
    # пересечения по преподавателю, аудитории и группе
    clash_teacher = c.post(
        "/api/v1/lessons/", lesson_body(edu.g2, edu.t1, start + dt.timedelta(minutes=30)), format="json"
    )
    assert clash_teacher.status_code == 409 and clash_teacher.data["error"]["code"] == "teacher_busy"
    clash_room = c.post(
        "/api/v1/lessons/", lesson_body(edu.g2, edu.t2, start, room_id=str(edu.room.pk)), format="json"
    )
    assert clash_room.status_code == 409 and clash_room.data["error"]["code"] == "room_busy"
    clash_group = c.post("/api/v1/lessons/", lesson_body(edu.g1, edu.t2, start), format="json")
    assert clash_group.status_code == 409 and clash_group.data["error"]["code"] == "group_busy"
    # встык - можно
    assert (
        c.post(
            "/api/v1/lessons/", lesson_body(edu.g1, edu.t1, start + dt.timedelta(hours=1)), format="json"
        ).status_code
        == 201
    )
    # даже в обход сервиса БД не даст создать пересечение (параллельные запросы)
    with pytest.raises(IntegrityError), transaction.atomic():
        Lesson.objects.create(
            group=edu.g2, teacher=edu.t1, starts_at=start, ends_at=start + dt.timedelta(hours=1)
        )
    assert (
        c.post(
            "/api/v1/lessons/",
            {**lesson_body(edu.g2, edu.t2, start), "ends_at": start.isoformat()},
            format="json",
        ).status_code
        == 400
    )
    assert (
        api(edu.t1_user)
        .post("/api/v1/lessons/", lesson_body(edu.g1, edu.t1, start - dt.timedelta(days=3)), format="json")
        .status_code
        == 403
    )
    assert (
        api(edu.mgr_b)
        .post("/api/v1/lessons/", lesson_body(edu.g1, edu.t1, start - dt.timedelta(days=3)), format="json")
        .status_code
        == 404
    )


def test_hold_rules_and_teacher_window(api, edu):
    past = Lesson.objects.create(group=edu.g1, teacher=edu.t1, starts_at=hours_ago(5), ends_at=hours_ago(4))
    future = Lesson.objects.create(
        group=edu.g1,
        teacher=edu.t1,
        starts_at=timezone.now() + dt.timedelta(days=2),
        ends_at=timezone.now() + dt.timedelta(days=2, hours=1),
    )
    old = Lesson.objects.create(group=edu.g1, teacher=edu.t1, starts_at=hours_ago(100), ends_at=hours_ago(99))
    t1 = api(edu.t1_user)
    assert (
        t1.post(f"/api/v1/lessons/{future.pk}/hold/", {"topic": "Тема"}, format="json").data["error"]["code"]
        == "invalid_state"
    )
    assert (
        t1.post(f"/api/v1/lessons/{past.pk}/hold/", {}, format="json").status_code == 400
    )  # тема обязательна
    ok = t1.post(f"/api/v1/lessons/{past.pk}/hold/", {"topic": "Циклы"}, format="json")
    assert ok.status_code == 200 and ok.data["status"] == "held" and ok.data["held_at"]
    assert t1.post(f"/api/v1/lessons/{past.pk}/hold/", {"topic": "Ещё"}, format="json").status_code == 409
    # позже 48 часов преподаватель не правит, менеджер - может
    late = t1.post(f"/api/v1/lessons/{old.pk}/hold/", {"topic": "Поздно"}, format="json")
    assert late.status_code == 403
    assert (
        api(edu.mgr_a).post(f"/api/v1/lessons/{old.pk}/hold/", {"topic": "Поздно"}, format="json").status_code
        == 200
    )
    # чужой преподаватель: группа не его - 404; куратор - только просмотр
    assert (
        api(edu.t2_user).post(f"/api/v1/lessons/{future.pk}/hold/", {"topic": "x"}, format="json").status_code
        == 404
    )
    assert api(edu.cur_user).get(f"/api/v1/lessons/{future.pk}/").status_code == 200
    assert (
        api(edu.cur_user)
        .post(f"/api/v1/lessons/{future.pk}/cancel/", {"reason": "x"}, format="json")
        .status_code
        == 403
    )
    assert (
        t1.patch(f"/api/v1/lessons/{past.pk}/", {"topic": "Циклы и ветвления"}, format="json").status_code
        == 200
    )
    assert (
        t1.patch(f"/api/v1/lessons/{past.pk}/", {"room_id": str(edu.room.pk)}, format="json").status_code
        == 403
    )


def test_colleague_of_same_group_cannot_hold_foreign_lesson(api, edu):
    Lesson.objects.create(group=edu.g1, teacher=edu.t1, starts_at=hours_ago(30), ends_at=hours_ago(29))
    mine = Lesson.objects.create(group=edu.g1, teacher=edu.t2, starts_at=hours_ago(5), ends_at=hours_ago(4))
    # t2 видит группу g1 через своё занятие, но чужое занятие провести не может
    foreign = Lesson.objects.filter(teacher=edu.t1).first()
    assert api(edu.t2_user).get(f"/api/v1/lessons/{foreign.pk}/").status_code == 200
    assert (
        api(edu.t2_user)
        .post(f"/api/v1/lessons/{foreign.pk}/hold/", {"topic": "x"}, format="json")
        .status_code
        == 403
    )
    assert (
        api(edu.t2_user).post(f"/api/v1/lessons/{mine.pk}/hold/", {"topic": "x"}, format="json").status_code
        == 200
    )


def test_cancel_and_reschedule(api, edu):
    s = timezone.now() + dt.timedelta(days=3)
    lesson = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, room=edu.room, starts_at=s, ends_at=s + dt.timedelta(hours=1)
    )
    c = api(edu.mgr_a)
    assert (
        c.post(f"/api/v1/lessons/{lesson.pk}/cancel/", {}, format="json").status_code == 400
    )  # причина обязательна
    moved = c.post(
        f"/api/v1/lessons/{lesson.pk}/reschedule/",
        {
            "starts_at": (s + dt.timedelta(days=1)).isoformat(),
            "ends_at": (s + dt.timedelta(days=1, hours=1)).isoformat(),
            "reason": "праздник",
        },
        format="json",
    )
    assert moved.status_code == 200, moved.data
    assert str(moved.data["rescheduled_from_id"]) == str(lesson.pk) and moved.data["status"] == "planned"
    lesson.refresh_from_db()
    assert lesson.status == "rescheduled"
    assert (
        c.post(f"/api/v1/lessons/{lesson.pk}/cancel/", {"reason": "x"}, format="json").data["error"]["code"]
        == "invalid_state"
    )
    # старый слот освободился, новый занят
    assert c.post("/api/v1/lessons/", lesson_body(edu.g1, edu.t1, s), format="json").status_code == 201
    new_id = moved.data["id"]
    cancelled = c.post(
        f"/api/v1/lessons/{new_id}/cancel/", {"reason": "болезнь преподавателя"}, format="json"
    )
    assert (
        cancelled.status_code == 200
        and cancelled.data["status"] == "cancelled"
        and cancelled.data["cancel_reason"]
    )
    # уведомления: преподаватель и куратор группы
    notes = Notification.objects.filter(type__in=["lesson_cancelled", "lesson_rescheduled"])
    assert {(n.type, n.recipient_id) for n in notes} >= {
        ("lesson_rescheduled", edu.t1_user.pk),
        ("lesson_cancelled", edu.t1_user.pk),
        ("lesson_cancelled", edu.cur_user.pk),
    }
    assert (
        api(edu.mgr_a)
        .patch(f"/api/v1/lessons/{new_id}/", {"topic": "x"}, format="json")
        .data["error"]["code"]
        == "invalid_state"
    )
    assert AuditLog.objects.filter(action__in=["lesson.rescheduled", "lesson.cancelled"]).count() == 2


def test_substitution(api, edu):
    s = timezone.now() + dt.timedelta(days=3)
    lesson = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=s, ends_at=s + dt.timedelta(hours=1)
    )
    Lesson.objects.create(group=edu.g2, teacher=edu.t2, starts_at=s, ends_at=s + dt.timedelta(hours=1))
    c = api(edu.mgr_a)
    busy = c.patch(f"/api/v1/lessons/{lesson.pk}/", {"teacher_id": str(edu.t2.pk)}, format="json")
    assert busy.status_code == 409 and busy.data["error"]["code"] == "teacher_busy"
    assert (
        api(edu.t1_user)
        .patch(f"/api/v1/lessons/{lesson.pk}/", {"teacher_id": str(edu.t2.pk)}, format="json")
        .status_code
        == 403
    )
    Lesson.objects.filter(teacher=edu.t2).update(is_deleted=True)
    ok = c.patch(f"/api/v1/lessons/{lesson.pk}/", {"teacher_id": str(edu.t2.pk)}, format="json")
    assert ok.status_code == 200 and str(ok.data["teacher"]["id"]) == str(edu.t2.pk)
    assert str(ok.data["substitute_for"]["id"]) == str(edu.t1.pk)
    assert Notification.objects.filter(type="lesson_substituted").count() == 2
    back = c.patch(f"/api/v1/lessons/{lesson.pk}/", {"teacher_id": str(edu.t1.pk)}, format="json")
    assert back.data["substitute_for"] is None
    assert AuditLog.objects.filter(action="lesson.substituted").count() == 2


def test_archive_lesson_and_filters(api, edu):
    s = timezone.now() + dt.timedelta(days=3)
    lesson = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=s, ends_at=s + dt.timedelta(hours=1)
    )
    c = api(edu.mgr_a)
    assert c.get("/api/v1/lessons/", {"group": str(edu.g1.pk), "status": "planned"}).data["count"] == 1
    assert c.get("/api/v1/lessons/", {"teacher": str(edu.t2.pk)}).data["count"] == 0
    day = timezone.localtime(s, edu.a.tz).date().isoformat()
    assert c.get("/api/v1/lessons/", {"date_from": day, "date_to": day}).data["count"] == 1
    assert c.get("/api/v1/lessons/", {"date_from": "вчера"}).status_code == 400
    assert api(edu.t1_user).delete(f"/api/v1/lessons/{lesson.pk}/").status_code == 403
    assert c.delete(f"/api/v1/lessons/{lesson.pk}/").status_code == 204
    assert c.get(f"/api/v1/lessons/{lesson.pk}/").status_code == 404


def test_lessons_list_query_count(api, edu, django_assert_max_num_queries):
    for i in range(6):
        s = timezone.now() + dt.timedelta(days=1 + i)
        Lesson.objects.create(
            group=edu.g1, teacher=edu.t1, room=edu.room, starts_at=s, ends_at=s + dt.timedelta(hours=1)
        )
    c = api(edu.mgr_a)
    c.get("/api/v1/lessons/")  # прогрев кэша прав
    with django_assert_max_num_queries(8):
        res = c.get("/api/v1/lessons/")
    assert res.data["count"] == 6


# ------------------------------------------------------------------ посещаемость
def _held_lesson(edu, n_students=20, **extra):
    lesson = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=hours_ago(3), ends_at=hours_ago(2), **extra
    )
    enrollments = [make_student(edu.a, edu.g1)[1] for _ in range(n_students)]
    return lesson, enrollments


def test_bulk_attendance_twenty_students_one_request(api, edu, django_assert_max_num_queries):
    lesson, enrollments = _held_lesson(edu)
    records = [{"enrollment_id": str(e.pk), "status": "present"} for e in enrollments]
    records[0]["status"], records[1]["status"], records[2]["status"] = "absent", "late", "excused"
    t1 = api(edu.t1_user)
    res = t1.put(f"/api/v1/lessons/{lesson.pk}/attendance/", {"records": records}, format="json")
    assert res.status_code == 200, res.data
    assert len(res.data["records"]) == 20
    assert sum(r["status"] == "present" for r in res.data["records"]) == 17
    listing = t1.get("/api/v1/lesson-attendance/", {"lesson": str(lesson.pk), "status": "absent"})
    assert listing.data["count"] == 1
    # повторная отметка меняет статус и пишет аудит
    records[0]["status"] = "excused"
    t1.put(f"/api/v1/lessons/{lesson.pk}/attendance/", {"records": records[:1]}, format="json")
    assert AuditLog.objects.filter(action="lesson_attendance.changed").count() == 1
    assert AuditLog.objects.filter(action="lesson_attendance.marked").count() == 1
    one = t1.get("/api/v1/lesson-attendance/", {"lesson": str(lesson.pk)}).data["results"][0]
    patched = t1.patch(
        f"/api/v1/lesson-attendance/{one['id']}/", {"status": "late", "note": "пробки"}, format="json"
    )
    assert (
        patched.status_code == 200 and patched.data["status"] == "late" and patched.data["note"] == "пробки"
    )


def test_attendance_rules(api, edu):
    lesson, enrollments = _held_lesson(edu, 2)
    outsider = make_student(edu.a, edu.g2)[1]
    gone = make_student(edu.a, edu.g1, start=dt.date(2999, 1, 1))[1]  # зачислен позже занятия
    t1 = api(edu.t1_user)
    url = f"/api/v1/lessons/{lesson.pk}/attendance/"
    for bad in (outsider, gone):
        r = t1.put(url, {"records": [{"enrollment_id": str(bad.pk), "status": "present"}]}, format="json")
        assert r.status_code == 400 and "records.0.enrollment_id" in r.data["error"]["details"]
    dup = {"enrollment_id": str(enrollments[0].pk), "status": "present"}
    assert t1.put(url, {"records": [dup, dup]}, format="json").status_code == 400
    assert (
        t1.put(
            url, {"records": [{"enrollment_id": str(enrollments[0].pk), "status": "ушёл"}]}, format="json"
        ).status_code
        == 400
    )
    assert t1.put(url, {"records": []}, format="json").status_code == 400
    # будущее и отменённое занятие
    s = timezone.now() + dt.timedelta(days=1)
    future = Lesson.objects.create(
        group=edu.g1, teacher=edu.t1, starts_at=s, ends_at=s + dt.timedelta(hours=1)
    )
    assert (
        t1.put(f"/api/v1/lessons/{future.pk}/attendance/", {"records": [dup]}, format="json").data["error"][
            "code"
        ]
        == "invalid_state"
    )
    Lesson.objects.filter(pk=lesson.pk).update(status="cancelled")
    assert t1.put(url, {"records": [dup]}, format="json").status_code == 409
    Lesson.objects.filter(pk=lesson.pk).update(status="planned")
    # роли: чужой преподаватель - 404, куратор - только чтение, оператор - нет права
    assert api(edu.t2_user).put(url, {"records": [dup]}, format="json").status_code == 404
    assert api(edu.cur_user).get(url).status_code == 200
    assert api(edu.cur_user).put(url, {"records": [dup]}, format="json").status_code == 403
    assert api(edu.op_a).get(url).status_code == 403
    assert api(edu.mgr_b).put(url, {"records": [dup]}, format="json").status_code == 404
    assert api(edu.mgr_a).put(url, {"records": [dup]}, format="json").status_code == 200
    sheet = t1.get(url).data["records"]
    assert len(sheet) == 2 and {r["status"] for r in sheet} == {"present", None}


def test_attendance_summary_percent(api, edu):
    (e1, e2) = [make_student(edu.a, edu.g1)[1] for _ in range(2)]
    statuses = [("present", "absent"), ("late", "excused"), ("absent", "present"), ("present", "present")]
    for i, (s1, s2) in enumerate(statuses):
        lesson = Lesson.objects.create(
            group=edu.g1, teacher=edu.t1, starts_at=hours_ago(100 - 3 * i), ends_at=hours_ago(99 - 3 * i)
        )
        api(edu.mgr_a).put(
            f"/api/v1/lessons/{lesson.pk}/attendance/",
            {
                "records": [
                    {"enrollment_id": str(e1.pk), "status": s1},
                    {"enrollment_id": str(e2.pk), "status": s2},
                ]
            },
            format="json",
        )
    res = api(edu.t1_user).get(f"/api/v1/groups/{edu.g1.pk}/attendance-summary/").data["students"]
    by_enr = {str(r["enrollment_id"]): r for r in res}
    assert by_enr[str(e1.pk)]["percent"] == 75.0  # 3 из 4
    assert by_enr[str(e2.pk)]["percent"] == pytest.approx(66.7)  # 2 из 3 (excused не считается)
    assert api(edu.t2_user).get(f"/api/v1/groups/{edu.g1.pk}/attendance-summary/").status_code == 404
