import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditLog
from apps.education.models import Assignment, Enrollment, Lesson
from apps.education.tests.helpers import build_edu, hours_ago, make_student

pytestmark = pytest.mark.django_db

A = "/api/v1/assignments/"
S = "/api/v1/submissions/"


@pytest.fixture
def edu(world):
    build_edu(world)
    world.student, world.e1 = make_student(world.a, world.g1)
    # группа «своя» для преподавателя, пока у него есть в ней занятия
    Lesson.objects.create(group=world.g1, teacher=world.t1, starts_at=hours_ago(900), ends_at=hours_ago(899))
    Lesson.objects.create(group=world.g2, teacher=world.t2, starts_at=hours_ago(900), ends_at=hours_ago(899))
    return world


def _mk(c, group, **extra):
    return c.post(
        A, {"group_id": str(group.pk), "title": "Домашняя 1", "max_score": "10", **extra}, format="json"
    )


def _txt(name="work.txt", data=b"hello text"):
    return SimpleUploadedFile(name, data)


def _submit(c, aid, enrollment, **extra):
    return c.post(f"{A}{aid}/submit/", {"enrollment_id": str(enrollment.pk), **extra}, format="multipart")


def test_assignment_crud_scope_and_roles(api, edu):
    t = api(edu.t1_user)
    lesson = Lesson.objects.create(group=edu.g1, teacher=edu.t1, starts_at=hours_ago(5), ends_at=hours_ago(4))
    res = _mk(t, edu.g1, lesson_id=str(lesson.pk), due_at="2030-01-01T10:00:00Z")
    assert res.status_code == 201, res.data
    aid = res.data["id"]
    # занятие чужой группы
    other = Lesson.objects.create(group=edu.g2, teacher=edu.t2, starts_at=hours_ago(5), ends_at=hours_ago(4))
    assert _mk(t, edu.g1, lesson_id=str(other.pk)).status_code == 400
    # чужая группа невидима преподавателю
    assert _mk(t, edu.g2).status_code == 404
    assert api(edu.t2_user).get(f"{A}{aid}/").status_code == 404
    assert api(edu.t2_user).get(A).data["count"] == 0
    # куратор смотрит, не пишет; оператор не видит раздел
    cur = api(edu.cur_user)
    assert cur.get(f"{A}{aid}/").status_code == 200
    assert cur.patch(f"{A}{aid}/", {"title": "X"}, format="json").status_code == 403
    assert _mk(cur, edu.g1).status_code == 403
    assert api(edu.op_a).get(A).status_code == 403
    assert (
        t.patch(f"{A}{aid}/", {"title": "Новое", "max_score": "20"}, format="json").data["title"] == "Новое"
    )
    assert t.get(A, {"group": str(edu.g1.pk)}).data["count"] == 1
    assert t.delete(f"{A}{aid}/").status_code == 204
    assert t.get(f"{A}{aid}/").status_code == 404
    assert {"assignment.created", "assignment.updated", "assignment.archived"} <= set(
        AuditLog.objects.values_list("action", flat=True)
    )


def test_assignment_files(api, edu):
    t = api(edu.t1_user)
    aid = _mk(t, edu.g1).data["id"]
    res = t.post(f"{A}{aid}/files/", {"file": _txt("task.txt")}, format="multipart")
    assert res.status_code == 201, res.data
    fid = res.data["id"]
    assert t.post(f"{A}{aid}/files/", {}, format="multipart").status_code == 400
    evil = t.post(
        f"{A}{aid}/files/",
        {"file": SimpleUploadedFile("evil.pdf", b"MZ\x90\x00" + b"\0" * 100)},
        format="multipart",
    )
    assert evil.status_code in (400, 415)
    assert len(t.get(f"{A}{aid}/").data["files"]) == 1
    dl = t.get(f"{A}{aid}/files/{fid}/download/")
    assert dl.status_code == 200 and b"".join(dl.streaming_content) == b"hello text"
    assert api(edu.cur_user).post(f"{A}{aid}/files/", {"file": _txt()}, format="multipart").status_code == 403
    assert api(edu.t2_user).get(f"{A}{aid}/files/{fid}/download/").status_code == 404
    assert t.delete(f"{A}{aid}/files/{fid}/").status_code == 204
    assert t.get(f"{A}{aid}/").data["files"] == []
    assert AuditLog.objects.filter(action="assignment.file_downloaded").count() == 1
    assert (
        AuditLog.objects.filter(action__in=["assignment.file_added", "assignment.file_removed"]).count() == 2
    )


def test_submission_flow_return_resubmit_accept(api, edu):
    t = api(edu.t1_user)
    aid = _mk(t, edu.g1, due_at="2000-01-01T00:00:00Z").data["id"]
    assert _submit(t, aid, edu.e1).status_code == 400  # пусто
    res = _submit(t, aid, edu.e1, text="Мой ответ", files=[_txt("a.txt"), _txt("b.txt", b"second")])
    assert res.status_code == 201, res.data
    sid = res.data["id"]
    assert res.data["status"] == "submitted" and res.data["attempt"] == 1 and res.data["is_late"] is True
    assert len(res.data["files"]) == 2
    assert _submit(t, aid, edu.e1, text="ещё").status_code == 409  # уже сдано
    # проверка: вернуть можно только с комментарием
    assert t.post(f"{S}{sid}/review/", {"action": "return"}, format="json").status_code == 400
    back = t.post(f"{S}{sid}/review/", {"action": "return", "feedback": "Дополните"}, format="json")
    assert back.status_code == 200 and back.data["status"] == "returned"
    assert t.post(f"{S}{sid}/review/", {"action": "accept"}, format="json").status_code == 409  # не сдано
    again = _submit(t, aid, edu.e1, text="Исправлено", files=[_txt("c.txt", b"third")])
    assert again.status_code == 201 and again.data["attempt"] == 2 and again.data["status"] == "submitted"
    assert sorted(f["attempt"] for f in again.data["files"]) == [1, 1, 2]
    assert t.post(f"{S}{sid}/review/", {"action": "accept", "score": "11"}, format="json").status_code == 400
    ok = t.post(
        f"{S}{sid}/review/", {"action": "accept", "score": "9.5", "feedback": "Хорошо"}, format="json"
    )
    assert ok.status_code == 200 and ok.data["status"] == "accepted" and str(ok.data["score"]) == "9.500"
    assert _submit(t, aid, edu.e1, text="поздно").status_code == 409
    # скачивание файла сдачи
    fid = ok.data["files"][0]["id"]
    dl = t.get(f"{S}{sid}/files/{fid}/download/")
    assert dl.status_code == 200
    assert api(edu.t2_user).get(f"{S}{sid}/").status_code == 404
    assert api(edu.cur_user).get(f"{S}{sid}/").status_code == 200
    assert api(edu.cur_user).post(f"{S}{sid}/review/", {"action": "accept"}, format="json").status_code == 403
    assert t.get(S, {"assignment": aid, "status": "accepted"}).data["count"] == 1
    # задание со сдачами не архивируется
    assert t.delete(f"{A}{aid}/").status_code == 409
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {
        "submission.submitted",
        "submission.returned",
        "submission.accepted",
        "submission.file_downloaded",
    } <= actions


def test_submission_enrollment_rules(api, edu):
    t = api(edu.t1_user)
    aid = _mk(t, edu.g1).data["id"]
    foreign = make_student(edu.b, edu.g2)[1]
    assert _submit(t, aid, foreign, text="x").status_code == 400  # не из этой группы
    Enrollment.objects.filter(pk=edu.e1.pk).update(status="dropped")
    assert _submit(t, aid, edu.e1, text="x").status_code == 409
    assert (
        api(edu.cur_user)
        .post(f"{A}{aid}/submit/", {"enrollment_id": str(edu.e1.pk), "text": "x"}, format="multipart")
        .status_code
        == 403
    )
    assert Assignment.objects.filter(pk=aid).exists()
