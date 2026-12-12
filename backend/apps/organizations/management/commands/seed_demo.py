"""Демо-данные для локального запуска. Идемпотентна. Пароли - из env SEED_PASSWORD."""

import datetime as dt

import environ
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserDepartmentScope
from apps.documents.models import CategoryAccess, Document, DocumentCategory
from apps.organizations.models import Department, Organization

DEPTS = [("it", "IT"), ("accounting", "Бухгалтерия"), ("legal", "Юристы")]
CATEGORIES = [
    ("it", "it_tech", "Технические документы", "internal"),
    ("it", "it_tz", "ТЗ", "internal"),
    ("it", "it_manuals", "Инструкции", "internal"),
    ("it", "it_project", "Проектная документация", "internal"),
    ("accounting", "acc_reports", "Финансовые отчёты", "internal"),
    ("accounting", "acc_invoices", "Счета", "internal"),
    ("accounting", "acc_acts", "Акты", "internal"),
    ("accounting", "acc_payments", "Платёжные документы", "internal"),
    ("accounting", "payroll", "Зарплатные документы", "confidential"),
    ("legal", "legal_contracts", "Договоры", "department"),
    ("legal", "legal_opinions", "Юридические заключения", "department"),
    ("legal", "legal_claims", "Претензии", "department"),
    ("legal", "court", "Судебные материалы", "confidential"),
]


def pdf_bytes(title):
    return b"%PDF-1.4\n1 0 obj<<>>endobj\n% " + title.encode("ascii", "ignore") + b"\ntrailer<<>>\n%%EOF\n"


class Command(BaseCommand):
    help = "Создаёт демо-данные (идемпотентно)"

    @transaction.atomic
    def handle(self, *args, **opts):
        from apps.tasks import services as ts

        pwd = environ.Env()("SEED_PASSWORD", default="Demo-Pass-12345")
        org = Organization.objects.get_solo()
        org.name = "ОсОО Пример"
        org.save()
        depts = {}
        for code, name in DEPTS:
            depts[code], _ = Department.objects.get_or_create(
                code=code, defaults={"organization": org, "name": name}
            )

        def user(email, role, first, last, dept=None, position=""):
            u = User.objects.filter(email=email).first()
            if u:
                return u
            return User.objects.create_user(
                email,
                pwd,
                role=role,
                first_name=first,
                last_name=last,
                department=depts.get(dept),
                position=position,
                must_change_password=False,
            )

        sa = user("admin@corp.kg", "super_admin", "Админ", "Системный")
        sa.is_staff = sa.is_superuser = True
        sa.save()
        director = user("director@corp.kg", "director", "Айбек", "Садыков", position="Директор")
        deputy = user(
            "deputy@corp.kg", "deputy_director", "Нурлан", "Исаев", position="Заместитель директора"
        )
        heads = {
            c: user(f"head.{c}@corp.kg", "department_head", n, ln, c, "Начальник отдела")
            for c, n, ln in (
                ("it", "Эрлан", "Жумабаев"),
                ("accounting", "Гульнара", "Орозова"),
                ("legal", "Бакыт", "Сатыбалдиев"),
            )
        }
        emps = {
            c: [
                user(f"emp{i}.{c}@corp.kg", "employee", f"Сотрудник{i}", c.title(), c, "Специалист")
                for i in range(1, 5)
            ]
            for c in depts
        }
        observer = user("observer@corp.kg", "observer", "Наталья", "Наблюдатель")
        for c, d in depts.items():
            d.head = heads[c]
            d.save()
        for u, d in ((deputy, "it"), (deputy, "accounting"), (deputy, "legal"), (observer, "it")):
            UserDepartmentScope.objects.get_or_create(
                user=u, department=depts[d], defaults={"granted_by": sa}
            )
        cats = {}
        for dcode, code, name, conf in CATEGORIES:
            cats[code], _ = DocumentCategory.objects.get_or_create(
                code=code,
                defaults={"department": depts[dcode], "name": name, "default_confidentiality": conf},
            )
        CategoryAccess.objects.get_or_create(
            category=cats["payroll"], user=heads["accounting"], defaults={"level": "manage", "granted_by": sa}
        )
        CategoryAccess.objects.get_or_create(
            category=cats["court"], user=heads["legal"], defaults={"level": "manage", "granted_by": sa}
        )

        from apps.tasks.models import Task

        if not Task.objects.exists():
            now = timezone.now()
            for code, d in depts.items():
                h, es = heads[code], emps[code]
                for i, (status, days) in enumerate(
                    (
                        ("new", None),
                        ("assigned", 5),
                        ("in_progress", 3),
                        ("on_review", 2),
                        ("done", 4),
                        ("paused", 6),
                        ("rejected", None),
                        ("cancelled", None),
                    )
                ):
                    data = {
                        "title": f"{d.name}: задача {i + 1}",
                        "department_id": d.pk,
                        "priority": ["low", "medium", "high", "critical"][i % 4],
                        "complexity": 1 + i % 5,
                        "description": "Демо-задача",
                    }
                    if days is not None:
                        data.update(assignee_id=es[i % 4].pk, deadline=now + dt.timedelta(days=days))
                    t = ts.create_task(h, data)
                    if status == "new":
                        continue
                    ex = es[i % 4]
                    if status in ("in_progress", "on_review", "done", "paused"):
                        ts.transition(t, "start", ex)
                    if status == "on_review" or status == "done":
                        ts.transition(t, "submit", ex)
                    if status == "done":
                        ts.transition(t, "approve", h, quality_score=4)
                    if status == "paused":
                        ts.transition(t, "pause", h, reason="Ожидание")
                    if status == "rejected":
                        ts.transition(t, "reject", h, reason="Не актуально")
                    if status == "cancelled":
                        ts.transition(t, "cancel", h, reason="Отмена")
        if not Document.objects.exists():
            from apps.documents import services as ds

            for _code, uploader, cat in (
                ("it", heads["it"], "it_manuals"),
                ("accounting", heads["accounting"], "acc_invoices"),
                ("accounting", heads["accounting"], "payroll"),
                ("legal", heads["legal"], "court"),
                ("legal", heads["legal"], "legal_contracts"),
            ):
                import uuid

                from apps.common import storage
                from apps.common.files import validate_upload

                f = SimpleUploadedFile("demo.pdf", pdf_bytes(cat))
                info = validate_upload(f)
                prepared = ds.prepare_upload(uploader, {"category_id": cats[cat].pk})
                doc_id, ver_id = uuid.uuid4(), uuid.uuid4()
                key = f"documents/{doc_id}/{ver_id}"
                f.seek(0)
                storage.put(key, f)
                ds.create_document(
                    uploader,
                    doc_id=doc_id,
                    version_id=ver_id,
                    prepared=prepared,
                    info=info,
                    key=key,
                    data={"title": f"Демо: {cats[cat].name}", "tags": ["демо"]},
                )
        from apps.calendar_events.models import CalendarEvent

        if not CalendarEvent.objects.exists():
            from apps.calendar_events import services as cs

            start = timezone.now() + dt.timedelta(days=1)
            cs.create_event(
                heads["it"],
                {
                    "title": "Планёрка IT",
                    "start_at": start,
                    "end_at": start + dt.timedelta(hours=1),
                    "visibility": "department",
                    "department_id": depts["it"].pk,
                    "participant_ids": [e.pk for e in emps["it"]],
                },
            )
            cs.create_event(
                director,
                {
                    "title": "Общее собрание",
                    "start_at": start + dt.timedelta(days=2),
                    "end_at": start + dt.timedelta(days=2, hours=2),
                    "visibility": "organization",
                },
            )
        self._seed_workforce(org, director, heads, emps)
        self.stdout.write(
            self.style.SUCCESS(
                "Демо-данные готовы. Логины: director@corp.kg, admin@corp.kg, head.it@corp.kg ..."
            )
        )

    def _seed_workforce(self, org, director, heads, emps):
        """Компания, филиалы, точка отметки, графики, смены и отметки за текущий месяц (WORKFORCE §3)."""
        from apps.employees.models import EmployeeProfile
        from apps.organizations.models import Branch, Company
        from apps.timekeeping import services as tk
        from apps.timekeeping.models import AttendanceMark, Checkpoint, ScheduleAssignment, WorkSchedule

        company, _ = Company.objects.get_or_create(
            name="ОсОО Пример", defaults={"organization": org, "legal_name": "ОсОО «Пример»"}
        )
        main, _ = Branch.objects.get_or_create(
            company=company, name="Главный офис", defaults={"address": "Бишкек, пр. Чуй, 1"}
        )
        Branch.objects.get_or_create(
            company=company, name="Филиал Ош", defaults={"address": "Ош, ул. Ленина, 5"}
        )
        Checkpoint.objects.get_or_create(
            branch=main,
            name="Главный вход",
            defaults={"latitude": "42.874600", "longitude": "74.612000", "radius_m": 150},
        )
        five, _ = WorkSchedule.objects.get_or_create(
            name="Пятидневка 9:00–18:00",
            defaults={
                "kind": "weekly",
                "weekdays": [1, 2, 3, 4, 5],
                "start_time": dt.time(9),
                "end_time": dt.time(18),
                "break_minutes": 60,
            },
        )
        two, _ = WorkSchedule.objects.get_or_create(
            name="2/2 дневная 8:00–20:00",
            defaults={
                "kind": "cycle",
                "cycle_pattern": [True, True, False, False],
                "start_time": dt.time(8),
                "end_time": dt.time(20),
                "break_minutes": 60,
            },
        )
        staff = list(heads.values()) + [u for lst in emps.values() for u in lst]
        EmployeeProfile.objects.filter(user__in=staff + [director]).update(company=company, branch=main)
        today = tk.local_date(timezone.now())
        first = today.replace(day=1)
        for u in staff:
            sched = two if u in emps["it"][2:] else five
            if not ScheduleAssignment.objects.filter(user=u).exists():
                ScheduleAssignment.objects.create(
                    user=u,
                    schedule=sched,
                    branch=main,
                    valid_from=first,
                    cycle_anchor=first,
                    created_by=director,
                )
        tk.generate_shifts(director, first, today + dt.timedelta(days=14), staff)
        if AttendanceMark.objects.exists():
            return
        from apps.timekeeping.models import Shift

        now = timezone.now()
        for i, sh in enumerate(
            Shift.objects.filter(user__in=staff, date__lt=today, status="planned").order_by("id")
        ):
            roll = (i * 37) % 100
            if roll < 6:
                continue  # прогул
            late = 25 if roll < 18 else -((roll % 10) + 2)
            early = 40 if roll > 94 else -((roll % 7) + 1)
            t_in = sh.start_at + dt.timedelta(minutes=late)
            t_out = sh.end_at - dt.timedelta(minutes=early)
            AttendanceMark.objects.create(user=sh.user, kind="in", at=t_in, method="qr", shift=sh)
            if roll < 97:
                AttendanceMark.objects.create(
                    user=sh.user, kind="out", at=min(t_out, now), method="qr", shift=sh
                )
            tk.recompute_day(sh.user, sh.date)
