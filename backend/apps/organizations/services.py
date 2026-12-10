import datetime as dt
import zoneinfo

from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.accounts.scopes import bump_generation
from apps.audit import services as audit
from apps.common.exceptions import conflict, validation_error

from .models import Department, Holiday, Organization


def update_organization(actor, data):
    org = Organization.objects.get_solo()
    changes = {}
    errors = {}
    if "timezone" in data:
        try:
            zoneinfo.ZoneInfo(data["timezone"])
        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
            errors["timezone"] = ["Неизвестный часовой пояс."]
    if "working_days" in data:
        days = data["working_days"]
        if not days or any(d < 1 or d > 7 for d in days) or len(set(days)) != len(days):
            errors["working_days"] = ["Дни недели должны быть уникальными числами от 1 до 7."]
    start = data.get("workday_start", org.workday_start)
    end = data.get("workday_end", org.workday_end)
    if end <= start:
        errors["workday_end"] = ["Конец рабочего дня должен быть позже начала."]
    if errors:
        raise validation_error(errors)
    recalc = False
    with transaction.atomic():
        for f in ("name", "timezone", "working_days", "workday_start", "workday_end"):
            if f in data:
                old = getattr(org, f)
                new = data[f]
                if old != new:
                    changes[f] = [
                        str(old) if not isinstance(old, (list, str)) else old,
                        str(new) if not isinstance(new, (list, str)) else new,
                    ]
                    setattr(org, f, new)
                    if f != "name":
                        recalc = True
        org.save()
        if changes:
            audit.log("org.updated", org, actor, changes)
        if recalc:
            from apps.tasks.tasks import recalculate_remind_at

            transaction.on_commit(lambda: recalculate_remind_at.delay())
    return org


def replace_holidays(actor, year, items):
    org = Organization.objects.get_solo()
    errors = {}
    seen = {}
    for i, it in enumerate(items):
        d = it["date"]
        if d.year != year:
            errors[f"holidays.{i}.date"] = ["Дата должна относиться к указанному году."]
        elif d in seen:
            errors[f"holidays.{i}.date"] = ["Дублирующаяся дата."]
        seen[d] = it["name"]
    if errors:
        raise validation_error(errors)
    with transaction.atomic():
        existing = {h.date: h for h in Holiday.objects.filter(organization=org, date__year=year)}
        added = sorted(d.isoformat() for d in seen if d not in existing)
        removed = sorted(d.isoformat() for d in existing if d not in seen)
        for d, h in existing.items():
            if d not in seen:
                h.delete()
            elif h.name != seen[d]:
                h.name = seen[d]
                h.save(update_fields=["name"])
        for d, name in seen.items():
            if d not in existing:
                Holiday.objects.create(organization=org, date=d, name=name)
        audit.log(
            "holidays.updated",
            None,
            actor,
            {"year": year, "added": added, "removed": removed},
            object_type="organization",
            object_id=org.pk,
            object_repr=org.name,
        )
        from apps.tasks.tasks import recalculate_remind_at

        transaction.on_commit(lambda: recalculate_remind_at.delay())
    return Holiday.objects.filter(organization=org, date__year=year)


def validate_head(department, head_id):
    if head_id is None:
        return None
    user = User.objects.select_related("role", "profile").filter(pk=head_id).first()
    ok = (
        user is not None
        and user.is_active
        and user.role.code == "department_head"
        and department is not None
        and getattr(user.profile, "department_id", None) == department.pk
    )
    if not ok:
        raise validation_error(
            {
                "head_id": [
                    "Начальник должен быть активным пользователем с ролью «Начальник отдела» из этого отдела."
                ]
            }
        )
    return user


def create_department(actor, data):
    org = Organization.objects.get_solo()
    if data.get("head_id"):
        validate_head(None, data["head_id"])
    try:
        with transaction.atomic():
            dept = Department.objects.create(organization=org, name=data["name"], code=data["code"])
            audit.log("department.created", dept, actor, {"name": dept.name, "code": dept.code})
            bump_generation()
    except IntegrityError:
        raise conflict("Отдел с таким кодом уже существует.")
    return dept


def update_department(actor, dept, data):
    changes = {}
    with transaction.atomic():
        dept = Department.objects.select_for_update().get(pk=dept.pk)
        if "name" in data and data["name"] != dept.name:
            changes["name"] = [dept.name, data["name"]]
            dept.name = data["name"]
        if "head_id" in data:
            head = validate_head(dept, data["head_id"])
            if (head.pk if head else None) != dept.head_id:
                changes["head_id"] = [dept.head_id, head.pk if head else None]
                dept.head = head
        if "is_active" in data and data["is_active"] != dept.is_active:
            if not data["is_active"]:
                from apps.employees.models import EmployeeProfile

                if EmployeeProfile.objects.filter(department=dept, user__is_active=True).exists():
                    raise conflict("Нельзя деактивировать отдел с активными сотрудниками.")
            changes["is_active"] = [dept.is_active, data["is_active"]]
            dept.is_active = data["is_active"]
        dept.save()
        if changes:
            audit.log("department.updated", dept, actor, changes)
            if "head_id" in changes:
                for uid in (changes["head_id"][0], changes["head_id"][1]):
                    if uid:
                        from apps.accounts.scopes import invalidate_user

                        invalidate_user(uid)
            if "is_active" in changes:
                bump_generation()
    return dept


__all__ = ["dt"]


# ---------------------------------------------------------------- компании и филиалы (WORKFORCE §2)
def _apply(obj, data):
    changes = {}
    for k, v in data.items():
        if getattr(obj, k) != v:
            changes[k] = [getattr(obj, k), v]
            setattr(obj, k, v)
    return changes


def _validate_company(data, instance=None):
    from .models import Company

    inn = data.get("inn")
    if inn:
        if not inn.isdigit() or len(inn) != 14:
            raise validation_error({"inn": ["ИНН - 14 цифр."]})
        qs = Company.objects.filter(inn=inn)
        if instance is not None:
            qs = qs.exclude(pk=instance.pk)
        if qs.exists():
            raise validation_error({"inn": ["Компания с таким ИНН уже есть."]})


@transaction.atomic
def create_company(actor, data):
    from .models import Company

    _validate_company(data)
    c = Company.objects.create(organization=Organization.objects.get_solo(), **data)
    audit.log("company.created", c, actor, {"name": c.name})
    return c


@transaction.atomic
def update_company(actor, company, data):
    from .models import Company

    c = Company.objects.select_for_update().get(pk=company.pk)
    _validate_company(data, c)
    changes = _apply(c, data)
    if changes:
        c.save()
        audit.log("company.updated", c, actor, changes)
    return c


def _validate_branch(data):
    tz = data.get("timezone")
    if tz:
        try:
            zoneinfo.ZoneInfo(tz)
        except Exception:  # noqa: BLE001
            raise validation_error({"timezone": ["Неизвестный часовой пояс."]})
    company = data.get("company")
    if company is not None and not company.is_active:
        raise validation_error({"company_id": ["Компания неактивна."]})


@transaction.atomic
def create_branch(actor, data):
    from .models import Branch

    _validate_branch(data)
    b = Branch.objects.create(**data)
    audit.log("branch.created", b, actor, {"name": b.name, "company": str(b.company_id)})
    return b


@transaction.atomic
def update_branch(actor, branch, data):
    from .models import Branch

    b = Branch.objects.select_for_update().get(pk=branch.pk)
    _validate_branch(data)
    changes = _apply(b, data)
    if changes:
        b.save()
        audit.log("branch.updated", b, actor, changes)
    return b
