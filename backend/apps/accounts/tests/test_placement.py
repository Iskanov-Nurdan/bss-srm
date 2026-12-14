import pytest

from apps.organizations.models import Branch, Company, Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def places():
    org = Organization.objects.get_solo()
    alpha = Company.objects.create(organization=org, name="Альфа")
    beta = Company.objects.create(organization=org, name="Бета")
    return {
        "alpha": alpha,
        "beta": beta,
        "alpha_main": Branch.objects.create(company=alpha, name="Центр"),
        "beta_main": Branch.objects.create(company=beta, name="Ош"),
    }


def _patch(api, world, **body):
    return api(world.director).patch(f"/api/v1/users/{world.emp_it.pk}/", body, format="json")


def test_branch_sets_company_and_is_returned(api, world, places):
    res = _patch(api, world, branch_id=str(places["alpha_main"].pk))
    assert res.status_code == 200, res.data
    assert res.data["branch"]["name"] == "Центр"
    assert res.data["company"]["name"] == "Альфа"
    world.emp_it.profile.refresh_from_db()
    assert world.emp_it.profile.branch_id == places["alpha_main"].pk


def test_branch_of_another_company_is_rejected(api, world, places):
    res = _patch(api, world, company_id=str(places["alpha"].pk), branch_id=str(places["beta_main"].pk))
    assert res.status_code == 400
    assert "branch_id" in res.data["error"]["details"]


def test_changing_company_requires_matching_branch(api, world, places):
    _patch(api, world, branch_id=str(places["alpha_main"].pk))
    assert _patch(api, world, company_id=str(places["beta"].pk)).status_code == 400
    res = _patch(api, world, company_id=str(places["beta"].pk), branch_id=None)
    assert res.status_code == 200
    assert res.data["branch"] is None
    assert res.data["company"]["name"] == "Бета"


def test_inactive_branch_is_rejected(api, world, places):
    Branch.objects.filter(pk=places["alpha_main"].pk).update(is_active=False)
    assert _patch(api, world, branch_id=str(places["alpha_main"].pk)).status_code == 400


def test_create_with_branch_and_filter(api, world, places):
    client = api(world.director)
    res = client.post(
        "/api/v1/users/",
        {
            "email": "new.branch@corp.kg",
            "first_name": "Нур",
            "last_name": "Асанов",
            "role": "employee",
            "department_id": str(world.emp_it.profile.department_id),
            "branch_id": str(places["beta_main"].pk),
            "password": "Str0ng-Pass-2026!",
        },
        format="json",
    )
    assert res.status_code == 201, res.data
    assert res.data["company"]["name"] == "Бета"
    found = client.get("/api/v1/users/", {"branch": str(places["beta_main"].pk)})
    assert [u["email"] for u in found.data["results"]] == ["new.branch@corp.kg"]


def test_employee_cannot_change_placement(api, world, places):
    res = api(world.emp_it).patch(
        f"/api/v1/users/{world.emp_it.pk}/", {"branch_id": str(places["alpha_main"].pk)}, format="json"
    )
    assert res.status_code == 403


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/branches/?company=abc",
        "/api/v1/audit/?actor=abc",
        "/api/v1/audit/?target_user=abc",
        "/api/v1/audit/?object_id=abc",
        "/api/v1/audit/?ip=abc",
        "/api/v1/documents/?department=abc",
        "/api/v1/documents/?task=abc",
        "/api/v1/tasks/?department=abc",
        "/api/v1/reports/dashboard/?department=abc",
        "/api/v1/absences/?user=abc",
        "/api/v1/shifts/?branch=abc",
        "/api/v1/shifts/?user=abc",
        "/api/v1/attendance/marks/?branch=abc",
        "/api/v1/schedule-assignments/?schedule=abc",
        "/api/v1/timesheet/?department=abc",
    ],
)
def test_invalid_filter_value_never_500(api, world, url):
    res = api(world.sa).get(url)
    assert res.status_code < 500, (url, res.status_code)
