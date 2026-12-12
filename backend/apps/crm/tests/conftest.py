import pytest

from apps.organizations.models import Branch, Company, Organization
from tests.helpers import make_user


@pytest.fixture
def sales(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Академия")
    a = Branch.objects.create(company=company, name="Бишкек")
    b = Branch.objects.create(company=company, name="Ош")
    world.a, world.b = a, b
    world.sm_a = make_user("sm.a@corp.kg", "sales_manager", branch=a, company=company)
    world.sm_b = make_user("sm.b@corp.kg", "sales_manager", branch=b, company=company)
    world.op_a = make_user("op.a@corp.kg", "operator", branch=a, company=company)
    world.edu_a = make_user("edu.a@corp.kg", "education_manager", branch=a, company=company)
    world.sm_none = make_user("sm.none@corp.kg", "sales_manager")
    return world


STAGES = [
    {"title": "Новая", "probability": 10},
    {"title": "Переговоры", "probability": 50},
    {"title": "Выиграна", "is_won": True},
    {"title": "Проиграна", "is_lost": True},
]


def make_pipeline(api, who, branch=None, title="Набор", stages=STAGES, **extra):
    body = {"title": title, "kind": "education", "stages": stages, **extra}
    if branch is not None:
        body["branch_id"] = str(branch.pk)
    return api(who).post("/api/v1/pipelines/", body, format="json")


def grant(user, role_code, branch):
    """Дополнительная роль в области филиала (расширяет права пользователя)."""
    from apps.accounts.models import Role, RoleAssignment
    from apps.accounts.scopes import invalidate_user

    RoleAssignment.objects.create(
        user=user, role=Role.objects.get(code=role_code), scope_type="branch", scope_id=branch.pk
    )
    invalidate_user(user.pk)
