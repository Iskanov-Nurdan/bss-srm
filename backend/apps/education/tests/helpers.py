"""Общий каркас тестов обучения: мир с филиалами, преподавателями, группой и студентами."""

import datetime as dt
import itertools
from types import SimpleNamespace

from django.utils import timezone

from apps.directory.models import Person
from apps.education.models import Course, Enrollment, Group, Student, Teacher
from apps.organizations.models import Branch, Company, Organization
from tests.helpers import make_user

_seq = itertools.count(1)


def build_edu(world):
    org = Organization.objects.get_solo()
    company = Company.objects.create(organization=org, name="Академия")
    a = Branch.objects.create(company=company, name="Бишкек")
    b = Branch.objects.create(company=company, name="Ош")
    world.a, world.b, world.company = a, b, company
    world.mgr_a = make_user("mgr.a@corp.kg", "education_manager", branch=a, company=company)
    world.mgr_b = make_user("mgr.b@corp.kg", "education_manager", branch=b, company=company)
    world.op_a = make_user("op.a@corp.kg", "operator", branch=a, company=company)
    world.t1_user = make_user("t1@corp.kg", "teacher", branch=a, company=company, last="Первый")
    world.t2_user = make_user("t2@corp.kg", "teacher", branch=a, company=company, last="Второй")
    world.cur_user = make_user("cur@corp.kg", "curator", branch=a, company=company)
    world.t1 = Teacher.objects.create(person=world.t1_user.person, employee=world.t1_user)
    world.t2 = Teacher.objects.create(person=world.t2_user.person, employee=world.t2_user)
    course = Course.objects.create(name="Python", base_price=15000)
    world.course = course
    world.g1 = Group.objects.create(course=course, branch=a, name="PY-1", capacity=30, curator=world.cur_user)
    world.g2 = Group.objects.create(course=course, branch=a, name="PY-2", capacity=30)
    return world


def make_student(branch, group=None, last=None, start=None):
    n = next(_seq)
    person = Person.objects.create(last_name=last or f"Студент{n}", first_name="Имя")
    student = Student.objects.create(person=person, branch=branch, status="active")
    enrollment = None
    if group is not None:
        enrollment = Enrollment.objects.create(
            student=student, group=group, start_date=start or dt.date(2020, 1, 1), price=0
        )
    return student, enrollment


def hours_ago(h):
    return timezone.now() - dt.timedelta(hours=h)


def lesson_body(group, teacher, starts_at, minutes=60, **extra):
    return {
        "group_id": str(group.pk),
        "teacher_id": str(teacher.pk),
        "starts_at": starts_at.isoformat(),
        "ends_at": (starts_at + dt.timedelta(minutes=minutes)).isoformat(),
        **extra,
    }


def ns(**kw):
    return SimpleNamespace(**kw)
