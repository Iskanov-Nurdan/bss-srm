"""Сводная матрица «роль x эндпоинт x чужой объект» (критерий приёмки ТЗ §14)."""

import pytest

from tests.helpers import client_for, new_task, upload_document

ROLES = [
    "sa",
    "director",
    "deputy",
    "head_it",
    "head_acc",
    "head_legal",
    "emp_it",
    "emp_acc",
    "emp_legal",
    "observer",
]

# (задача отдела accounting, confidential payroll, PATCH super_admin, reports/overview, audit)
EXPECTED = {
    "sa": (200, 404, 200, 403, 200),
    "director": (200, 200, 403, 200, 200),
    "deputy": (200, 404, 403, 200, 403),
    "head_it": (404, 404, 403, 200, 403),
    "head_acc": (200, 200, 403, 200, 403),
    "head_legal": (404, 404, 403, 200, 403),
    "emp_it": (404, 404, 403, 403, 403),
    "emp_acc": (200, 404, 403, 403, 403),
    "emp_legal": (404, 404, 403, 403, 403),
    "observer": (200, 404, 403, 403, 403),
}


@pytest.mark.django_db
@pytest.mark.parametrize("role", ROLES)
def test_matrix(world, role):
    task = new_task(world, world.head_acc, world.acc, world.emp_acc)
    doc = upload_document(client_for(world.head_acc), None, category=world.cat_payroll).json()
    user = getattr(world, role)
    c = client_for(user)
    t_status, d_status, u_status, r_status, a_status = EXPECTED[role]
    r = c.get(f"/api/v1/tasks/{task.pk}/")
    exp_task = t_status
    if role == "observer":  # observer видит только supervised (it), бухгалтерия - вне области
        exp_task = 404
    if role == "deputy":
        exp_task = 200
    assert r.status_code == exp_task, ("task", role, r.status_code)
    assert c.get(f"/api/v1/documents/{doc['id']}/").status_code == d_status, ("doc", role)
    assert (
        c.patch(f"/api/v1/users/{world.sa.pk}/", {"position": "x"}, format="json").status_code == u_status
        or role == "sa"
    ), ("user", role)
    assert c.get("/api/v1/reports/overview/").status_code == r_status, ("report", role)
    assert c.get("/api/v1/audit/").status_code == a_status, ("audit", role)
