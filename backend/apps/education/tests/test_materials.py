import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditLog
from apps.education.models import Lesson
from apps.education.tests.helpers import build_edu, hours_ago

pytestmark = pytest.mark.django_db

M = "/api/v1/learning-materials/"


@pytest.fixture
def edu(world):
    build_edu(world)
    Lesson.objects.create(group=world.g1, teacher=world.t1, starts_at=hours_ago(900), ends_at=hours_ago(899))
    Lesson.objects.create(group=world.g2, teacher=world.t2, starts_at=hours_ago(900), ends_at=hours_ago(899))
    return world


def _link(c, **extra):
    return c.post(
        M, {"title": "Книга", "kind": "link", "url": "https://example.com/book", **extra}, format="json"
    )


def test_group_materials_file_link_visibility_and_download(api, edu):
    t = api(edu.t1_user)
    res = _link(t, group_id=str(edu.g1.pk))
    assert res.status_code == 201, res.data
    assert res.data["status"] == "hidden" and res.data["file"] is None
    mid = res.data["id"]
    assert t.patch(f"{M}{mid}/", {"is_visible": True}, format="json").data["status"] == "available"
    soon = t.patch(f"{M}{mid}/", {"available_from": "2999-01-01T00:00:00Z"}, format="json")
    assert soon.data["status"] == "hidden"
    assert t.patch(f"{M}{mid}/", {"url": "ftp://x"}, format="json").status_code == 400
    assert _link(t, group_id=str(edu.g1.pk), url="javascript:alert(1)").status_code == 400
    # файл
    f = t.post(
        M,
        {
            "title": "Конспект",
            "kind": "file",
            "group_id": str(edu.g1.pk),
            "file": SimpleUploadedFile("n.txt", b"notes"),
        },
        format="multipart",
    )
    assert f.status_code == 201, f.data
    assert f.data["file"]["filename"] == "n.txt"
    dl = t.get(f"{M}{f.data['id']}/download/")
    assert dl.status_code == 200 and b"".join(dl.streaming_content) == b"notes"
    assert t.get(f"{M}{mid}/download/").status_code == 404  # у ссылки нет файла
    no_file = t.post(M, {"title": "X", "kind": "file", "group_id": str(edu.g1.pk)}, format="multipart")
    assert no_file.status_code == 400
    both = t.post(
        M,
        {
            "title": "X",
            "kind": "link",
            "url": "https://a.b",
            "group_id": str(edu.g1.pk),
            "course_id": str(edu.course.pk),
        },
        format="json",
    )
    assert both.status_code == 400
    # чужая группа
    assert api(edu.t2_user).get(f"{M}{mid}/").status_code == 404
    assert _link(t, group_id=str(edu.g2.pk)).status_code == 404
    assert api(edu.cur_user).get(f"{M}{mid}/").status_code == 200
    assert _link(api(edu.cur_user), group_id=str(edu.g1.pk)).status_code == 403
    assert api(edu.op_a).get(M).status_code == 403
    assert api(edu.cur_user).delete(f"{M}{mid}/").status_code == 403
    assert api(edu.t2_user).delete(f"{M}{mid}/").status_code == 404
    assert t.delete(f"{M}{mid}/").status_code == 204  # преподаватель архивирует материалы своей группы
    assert t.get(f"{M}{mid}/").status_code == 404
    assert {
        "learning_material.created",
        "learning_material.updated",
        "learning_material.archived",
        "learning_material.downloaded",
    } <= set(AuditLog.objects.values_list("action", flat=True))


def test_course_materials_are_for_course_managers_only(api, edu):
    body = {"course_id": str(edu.course.pk)}
    assert _link(api(edu.t1_user), **body).status_code == 403
    res = _link(api(edu.mgr_a), **body)
    assert res.status_code == 201, res.data
    # материал курса виден всем, у кого есть право просмотра (в т.ч. преподавателю другой группы)
    assert api(edu.t2_user).get(f"{M}{res.data['id']}/").status_code == 200
    assert api(edu.t2_user).get(M, {"course": str(edu.course.pk)}).data["count"] == 1
