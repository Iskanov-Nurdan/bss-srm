"""Регрессии по ревью и число запросов в списках (программы, задания, материалы)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import Role, RoleAssignment
from apps.education.models import (
    Assessment,
    Assignment,
    AssignmentFile,
    Group,
    LearningMaterial,
    Lesson,
    Program,
    ProgramCourse,
)
from apps.education.tests.helpers import build_edu, hours_ago

pytestmark = pytest.mark.django_db

API = "/api/v1"


@pytest.fixture
def edu(world):
    build_edu(world)
    Lesson.objects.create(group=world.g1, teacher=world.t1, starts_at=hours_ago(900), ends_at=hours_ago(899))
    return world


def test_program_patch_course_without_id_is_400(api, edu):
    p = Program.objects.create(name="Разработка")
    res = api(edu.director).patch(f"{API}/programs/{p.pk}/", {"courses": [{}]}, format="json")
    assert res.status_code == 400, res.data
    assert "courses.0.course_id" in res.data["error"]["details"]


def test_grades_and_admission_require_permission_in_group_branch(api, edu):
    """Право оценок, выданное на филиал A, не открывает итоги и допуск группы филиала B."""
    group_b = Group.objects.create(course=edu.course, branch=edu.b, name="OSH-1", capacity=10)
    RoleAssignment.objects.create(
        user=edu.op_a, role=Role.objects.get(code="teacher"), scope_type="branch", scope_id=edu.a.pk
    )
    RoleAssignment.objects.create(
        user=edu.op_a, role=Role.objects.get(code="operator"), scope_type="branch", scope_id=edu.b.pk
    )
    res = api(edu.op_a).get(f"{API}/groups/{group_b.pk}/final-grades/")
    assert res.status_code == 403, res.data

    exam = Assessment.objects.create(group=edu.g1, kind="exam", title="Экзамен")
    Group.objects.filter(pk=edu.g1.pk).update(curator=edu.cur_user)
    RoleAssignment.objects.create(
        user=edu.cur_user, role=Role.objects.get(code="teacher"), scope_type="branch", scope_id=edu.b.pk
    )
    res = api(edu.cur_user).get(f"{API}/assessments/{exam.pk}/admission/")
    assert res.status_code == 403, res.data


def test_unavailable_material_file_only_for_editors(api, edu):
    teacher = api(edu.t1_user)
    res = teacher.post(
        f"{API}/learning-materials/",
        {
            "group_id": str(edu.g1.pk),
            "title": "Ключи",
            "kind": "file",
            "file": SimpleUploadedFile("a.txt", b"answers"),
        },
        format="multipart",
    )
    assert res.status_code == 201, res.data
    url = res.data["file"]["download_url"]
    curator = api(edu.cur_user)
    assert curator.get(url).status_code == 403
    assert teacher.get(url).status_code == 200
    future = {"is_visible": True, "available_from": "2999-01-01T00:00:00Z"}
    patch = teacher.patch(f"{API}/learning-materials/{res.data['id']}/", future, format="json")
    assert patch.status_code == 200, patch.data
    assert curator.get(url).status_code == 403
    teacher.patch(f"{API}/learning-materials/{res.data['id']}/", {"available_from": None}, format="json")
    assert curator.get(url).status_code == 200


def test_hidden_link_url_only_for_editors(api, edu):
    m = LearningMaterial.objects.create(group=edu.g1, title="Ключи", kind="link", url="https://x.kg/keys")
    url = f"{API}/learning-materials/{m.pk}/"
    assert api(edu.cur_user).get(url).data["url"] is None
    assert api(edu.t1_user).get(url).data["url"] == m.url
    assert api(edu.director).get(f"{API}/learning-materials/").data["count"] == 1


def test_delete_is_not_allowed_on_download_route(api, edu):
    a = Assignment.objects.create(group=edu.g1, title="ДЗ")
    f = AssignmentFile.objects.create(
        assignment=a,
        storage_key="k",
        original_filename="a.txt",
        mime_type="text/plain",
        size=1,
        sha256="0",
        uploaded_by=edu.t1_user,
    )
    res = api(edu.t1_user).delete(f"{API}/assignments/{a.pk}/files/{f.pk}/download/")
    assert res.status_code == 405
    assert AssignmentFile.objects.filter(pk=f.pk).exists()


def _count(client, url):
    with CaptureQueriesContext(connection) as ctx:
        res = client.get(url)
    assert res.status_code == 200, res.data
    return len(ctx.captured_queries), res.data["count"]


@pytest.mark.parametrize("who", ["director", "t1_user"])
def test_list_query_counts_do_not_grow(api, edu, who):
    def add(n):
        for i in range(n):
            tag = f"{n}-{i}"
            p = Program.objects.create(name=f"Программа {tag}")
            ProgramCourse.objects.create(program=p, course=edu.course, position=1)
            Group.objects.create(course=edu.course, branch=edu.a, name=tag, capacity=5, program=p)
            a = Assignment.objects.create(group=edu.g1, title=tag)
            AssignmentFile.objects.create(
                assignment=a,
                storage_key=tag,
                original_filename="a.txt",
                mime_type="text/plain",
                size=1,
                sha256="0",
                uploaded_by=edu.t1_user,
            )
            LearningMaterial.objects.create(group=edu.g1, title=tag, kind="link", url="https://x.kg")

    client = api(getattr(edu, who))
    urls = [f"{API}/programs/", f"{API}/assignments/", f"{API}/learning-materials/"]
    add(1)
    for u in urls:
        _count(client, u)  # прогрев кэшей аутентификации и прав
    before = {u: _count(client, u) for u in urls}
    add(5)
    for u in urls:
        queries, count = _count(client, u)
        assert count == before[u][1] + 5
        assert queries == before[u][0], u
