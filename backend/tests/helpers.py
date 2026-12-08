"""Общие хелперы тестов: мир (организация, отделы, пользователи всех ролей), клиенты, задачи, документы."""

import datetime as dt
import io
import uuid
import zipfile
from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

PASSWORD = "Str0ng-Pass-123"


def make_user(email, role, dept=None, *, first="Имя", last=None, position="", **extra):
    from apps.accounts.models import User

    extra.setdefault("must_change_password", False)
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        role=role,
        first_name=first,
        last_name=last or email.split("@")[0].title(),
        department=dept,
        position=position,
        **extra,
    )


def client_for(user=None, csrf=False):
    c = APIClient(enforce_csrf_checks=csrf)
    if user is not None:
        token = RefreshToken.for_user(user).access_token
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c


def future(days=3, hours=0):
    return timezone.now() + dt.timedelta(days=days, hours=hours)


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_world():
    from apps.accounts.models import UserDepartmentScope
    from apps.documents.models import CategoryAccess, DocumentCategory
    from apps.organizations.models import Department, Organization

    org = Organization.objects.get_solo()
    org.name = "ОсОО Тест"
    org.save()
    it = Department.objects.create(organization=org, name="IT", code="it")
    acc = Department.objects.create(organization=org, name="Бухгалтерия", code="accounting")
    legal = Department.objects.create(organization=org, name="Юристы", code="legal")
    w = SimpleNamespace(org=org, it=it, acc=acc, legal=legal)
    w.sa = make_user("sa@corp.kg", "super_admin")
    w.director = make_user("director@corp.kg", "director")
    w.deputy = make_user("deputy@corp.kg", "deputy_director")
    w.head_it = make_user("head.it@corp.kg", "department_head", it)
    w.head_acc = make_user("head.acc@corp.kg", "department_head", acc)
    w.head_legal = make_user("head.legal@corp.kg", "department_head", legal)
    w.emp_it = make_user("emp.it@corp.kg", "employee", it, position="Разработчик")
    w.emp_it2 = make_user("emp.it2@corp.kg", "employee", it)
    w.emp_acc = make_user("emp.acc@corp.kg", "employee", acc)
    w.emp_legal = make_user("emp.legal@corp.kg", "employee", legal)
    w.observer = make_user("observer@corp.kg", "observer")
    for u, d in ((w.deputy, it), (w.deputy, acc), (w.observer, it)):
        UserDepartmentScope.objects.create(user=u, department=d, granted_by=w.sa)
    it.head, acc.head, legal.head = w.head_it, w.head_acc, w.head_legal
    for d in (it, acc, legal):
        d.save()
    w.cat_it = DocumentCategory.objects.create(department=it, name="Инструкции", code="it_instructions")
    w.cat_payroll = DocumentCategory.objects.create(
        department=acc, name="Зарплатные документы", code="payroll", default_confidentiality="confidential"
    )
    w.cat_acc = DocumentCategory.objects.create(department=acc, name="Счета", code="invoices")
    w.cat_court = DocumentCategory.objects.create(
        department=legal, name="Судебные материалы", code="court", default_confidentiality="confidential"
    )
    w.cat_general = DocumentCategory.objects.create(department=None, name="Общие", code="general")
    CategoryAccess.objects.create(category=w.cat_payroll, user=w.head_acc, level="manage", granted_by=w.sa)
    CategoryAccess.objects.create(category=w.cat_court, user=w.head_legal, level="manage", granted_by=w.sa)
    return w


def new_task(
    world, creator, dept, assignee=None, *, status=None, deadline_days=3, requires_review=None, **extra
):
    """Создаёт задачу через сервис (с историей) и при необходимости переводит в нужный статус ORM-ом."""
    from apps.tasks import services

    data = {"title": extra.pop("title", "Тестовая задача"), "department_id": dept.pk}
    if assignee is not None:
        data["assignee_id"] = assignee.pk
        data["deadline"] = future(deadline_days)
    if requires_review is not None:
        data["requires_review"] = requires_review
    data.update(extra)
    task = services.create_task(creator, data)
    return task


def make_docx_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()


def pdf_file(name="doc.pdf", size_pad=0):
    return SimpleUploadedFile(
        name,
        b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n" + b"0" * size_pad,
        content_type="application/pdf",
    )


def png_bytes(size=(20, 20)):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", size, (200, 10, 10)).save(buf, "PNG")
    return buf.getvalue()


def upload_document(client, world_or_cat, *, category, title="Документ", **extra):
    data = {"file": pdf_file(), "title": title, "category_id": str(category.pk)}
    data.update(extra)
    return client.post(
        "/api/v1/documents/upload/", data, format="multipart", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4())
    )


def idem():
    return {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
