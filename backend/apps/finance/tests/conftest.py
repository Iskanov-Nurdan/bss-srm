import datetime as dt
import uuid
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment
from apps.directory.models import Person
from apps.education.models import Course, Enrollment, Group, Student
from apps.finance.models import FinAccount, FinCategory
from apps.organizations.models import Branch, Company, Organization
from tests.helpers import make_user

A = "/api/v1/"


def idem():
    return {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}


@pytest.fixture
def fin(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Академия")
    other_company = Company.objects.create(organization=org, name="Другая")
    a = Branch.objects.create(company=company, name="Бишкек")
    b = Branch.objects.create(company=company, name="Ош")
    world.company, world.other_company, world.a, world.b = company, other_company, a, b
    world.chief = make_user("chief@corp.kg", "chief_accountant")
    RoleAssignment.objects.create(
        user=world.chief, role=Role.objects.get(code="chief_accountant"), scope_type="organization"
    )
    world.acc_a = make_user("acc.a@corp.kg", "accountant", branch=a, company=company)
    world.acc_b = make_user("acc.b@corp.kg", "accountant", branch=b, company=company)
    world.op_a = make_user("op.a@corp.kg", "operator", branch=a, company=company)
    world.mgr_a = make_user("mgr.a@corp.kg", "education_manager", branch=a, company=company)
    world.mgr_b = make_user("mgr.b@corp.kg", "education_manager", branch=b, company=company)
    world.cash_a = FinAccount.objects.create(company=company, branch=a, kind="cash", name="Касса Бишкек")
    world.cash_b = FinAccount.objects.create(company=company, branch=b, kind="cash", name="Касса Ош")
    world.bank = FinAccount.objects.create(
        company=company, kind="bank", name="Расчётный", opening_balance=Decimal("1000.00")
    )
    world.income = FinCategory.objects.create(code="tuition", title="Обучение", direction="income")
    world.expense = FinCategory.objects.create(code="rent", title="Аренда", direction="expense")
    return world


def make_student(world, branch, last="Иванов"):
    person = Person.objects.create(last_name=last, first_name="Азамат")
    return Student.objects.create(person=person, branch=branch, status="active")


def make_enrollment(world, student, price="15000.00"):
    course = Course.objects.create(name=f"Курс {uuid.uuid4().hex[:6]}", base_price=price)
    group = Group.objects.create(course=course, branch=student.branch, name=f"Г-{uuid.uuid4().hex[:6]}")
    return Enrollment.objects.create(
        student=student, group=group, start_date=timezone.localdate(), price=Decimal(price)
    )


def future(days=10):
    return timezone.localdate() + dt.timedelta(days=days)
