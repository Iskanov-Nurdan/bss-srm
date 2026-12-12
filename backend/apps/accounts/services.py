"""Бизнес-логика пользователей и сессий."""

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, permission_denied, validation_error
from apps.employees.models import EmployeeProfile
from apps.notifications import ws
from apps.organizations.models import Branch, Company, Department

from . import links
from .catalog import DIRECTOR, SUPER_ADMIN
from .models import Role, RoleAssignment, ScopeType, User, UserDepartmentScope
from .scopes import can_act_on_user, get_access_context, invalidate_user

HEAD_RANK = 40


def check_password_strength(password, user=None, field="password"):
    try:
        validate_password(password, user)
    except DjangoValidationError as e:
        raise validation_error({field: list(e.messages)})


def revoke_user_tokens(user, except_jti=None):
    qs = OutstandingToken.objects.filter(user=user)
    if except_jti:
        qs = qs.exclude(jti=except_jti)
    for tok in qs:
        BlacklistedToken.objects.get_or_create(token=tok)


def notify_me_changed(user_id):
    transaction.on_commit(lambda: ws.send_to_user(user_id, "me.changed", {}))


def clear_head_if_invalid(user):
    """Снимает Department.head, если пользователь больше не подходит. Возвращает список warnings."""
    cleared = False
    profile = getattr(user, "profile", None)
    for dept in Department.objects.filter(head=user):
        valid = (
            user.is_active
            and user.role.code == "department_head"
            and profile is not None
            and profile.department_id == dept.pk
        )
        if not valid:
            dept.head = None
            dept.save(update_fields=["head", "updated_at"])
            cleared = True
    return ["department_head_cleared"] if cleared else []


def _count_active_super_admins(exclude=None):
    qs = User.objects.filter(is_active=True, role__code=SUPER_ADMIN)
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs.count()


def _resolve_departments(ids, field):
    ids = list(dict.fromkeys(ids or []))
    depts = list(Department.objects.filter(pk__in=ids))
    if len(depts) != len(ids):
        raise validation_error({field: ["Отдел не найден."]})
    return depts


def resolve_placement(data, company=None, branch=None):
    """Компания и филиал сотрудника после изменения. Филиал всегда принадлежит компании."""
    if "company_id" in data and data["company_id"] != (company.pk if company else None):
        company = None
        if data["company_id"]:
            company = Company.objects.filter(pk=data["company_id"]).first()
            if company is None or not company.is_active:
                raise validation_error({"company_id": ["Компания не найдена или неактивна."]})
    if "branch_id" in data and data["branch_id"] != (branch.pk if branch else None):
        branch = None
        if data["branch_id"]:
            branch = Branch.objects.select_related("company").filter(pk=data["branch_id"]).first()
            if branch is None or not branch.is_active:
                raise validation_error({"branch_id": ["Филиал не найден или неактивен."]})
            if "company_id" not in data:
                company = branch.company
    if branch is not None and (company is None or branch.company_id != company.pk):
        raise validation_error({"branch_id": ["Филиал не относится к выбранной компании."]})
    return company, branch


def create_user(actor, data):
    ctx = get_access_context(actor)
    role = Role.objects.filter(code=data["role"]).first()
    if role is None:
        raise validation_error({"role": ["Неизвестная роль."]})
    supervised = data.get("supervised_department_ids") or []
    if role.rank >= HEAD_RANK or supervised:
        if not ctx.has_perm("roles.manage"):
            raise permission_denied("Назначать эту роль или область видимости может только Super Admin.")
        if actor.role.code != SUPER_ADMIN and not role.rank < ctx.rank:
            raise permission_denied()
    elif role.rank >= ctx.rank and actor.role.code != SUPER_ADMIN:
        raise permission_denied()
    department = None
    if data.get("department_id"):
        department = Department.objects.filter(pk=data["department_id"]).first()
        if department is None:
            raise validation_error({"department_id": ["Отдел не найден."]})
    if role.code in ("employee", "department_head") and department is None:
        raise validation_error({"department_id": ["Для этой роли требуется отдел."]})
    if not ctx.is_org_wide and (department is None or department.pk not in ctx.managed):
        raise permission_denied("Отдел вне вашей области управления.")
    scope_depts = _resolve_departments(supervised, "supervised_department_ids")
    manager = None
    if data.get("manager_id"):
        manager = User.staff.filter(pk=data["manager_id"], is_active=True).first()
        if manager is None:
            raise validation_error({"manager_id": ["Руководитель не найден."]})
    company, branch = resolve_placement(data)
    password = data.get("password") or None
    if password:
        check_password_strength(password, field="password")
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=data["email"],
                password=password,
                role=role,
                first_name=data["first_name"],
                last_name=data["last_name"],
                middle_name=data.get("middle_name") or "",
                must_change_password=bool(password),
                department=department,
                company=company,
                branch=branch,
                position=data.get("position") or "",
                phone=data.get("phone") or "",
                hire_date=data.get("hire_date"),
                manager=manager,
            )
            for d in scope_depts:
                UserDepartmentScope.objects.create(user=user, department=d, granted_by=actor)
            audit.log(
                "user.created",
                user,
                actor,
                {
                    "email": user.email,
                    "role": role.code,
                    "department": department.code if department else None,
                },
                target_user=user,
            )
            if not password:
                _queue_invite(actor, user)
    except IntegrityError:
        raise conflict("Пользователь с таким email уже существует.")
    return user


def update_user(actor, target, data):
    """PATCH /users/{id}/ (без роли и области). Возвращает warnings."""
    warnings = []
    with transaction.atomic():
        target = (
            User.objects.select_for_update(of=("self",)).select_related("role", "profile").get(pk=target.pk)
        )
        profile = target.profile
        changes = {}
        for f in ("first_name", "last_name", "middle_name"):
            if f in data and (data[f] or "") != getattr(target, f):
                changes[f] = [getattr(target, f), data[f] or ""]
                setattr(target, f, data[f] or "")
        if "email" in data:
            new_email = data["email"].strip().lower()
            if new_email != target.email:
                if User.objects.filter(email__iexact=new_email).exclude(pk=target.pk).exists():
                    raise conflict("Пользователь с таким email уже существует.")
                changes["email"] = [target.email, new_email]
                target.email = new_email
        dept_changed = False
        for f in ("position", "phone"):
            if f in data and (data[f] or "") != getattr(profile, f):
                changes[f] = [getattr(profile, f), data[f] or ""]
                setattr(profile, f, data[f] or "")
        if "hire_date" in data and data["hire_date"] != profile.hire_date:
            changes["hire_date"] = [profile.hire_date, data["hire_date"]]
            profile.hire_date = data["hire_date"]
        if "department_id" in data and data["department_id"] != profile.department_id:
            new_dept = None
            if data["department_id"]:
                new_dept = Department.objects.filter(pk=data["department_id"]).first()
                if new_dept is None:
                    raise validation_error({"department_id": ["Отдел не найден."]})
            ctx = get_access_context(actor)
            if not ctx.is_org_wide and (new_dept is None or new_dept.pk not in ctx.managed):
                raise permission_denied("Отдел вне вашей области управления.")
            changes["department_id"] = [profile.department_id, data["department_id"]]
            profile.department = new_dept
            dept_changed = True
        if "company_id" in data or "branch_id" in data:
            company, branch = resolve_placement(data, profile.company, profile.branch)
            for field, value in (("company_id", company), ("branch_id", branch)):
                new_id = value.pk if value else None
                if new_id != getattr(profile, field):
                    changes[field] = [getattr(profile, field), new_id]
                    setattr(profile, field, new_id)
        if "manager_id" in data and data["manager_id"] != profile.manager_id:
            mgr = None
            if data["manager_id"]:
                mgr = User.staff.filter(pk=data["manager_id"], is_active=True).first()
                if mgr is None:
                    raise validation_error({"manager_id": ["Руководитель не найден."]})
            changes["manager_id"] = [profile.manager_id, data["manager_id"]]
            profile.manager = mgr
        target.save()
        profile.save()
        if dept_changed:
            warnings += clear_head_if_invalid(target)
            invalidate_user(target.pk)
            notify_me_changed(target.pk)
        if changes:
            audit.log("user.updated", target, actor, changes, target_user=target)
    return target, warnings


def set_active(actor, target, is_active, reason=""):
    """Возвращает (user, warnings, open_tasks_count|None)."""
    if target.pk == actor.pk and not is_active:
        raise conflict("Нельзя деактивировать самого себя.")
    with transaction.atomic():
        target = (
            User.objects.select_for_update(of=("self",)).select_related("role", "profile").get(pk=target.pk)
        )
        if target.is_active == is_active:
            return target, [], None
        if (
            not is_active
            and target.role.code == SUPER_ADMIN
            and _count_active_super_admins(exclude=target) == 0
        ):
            raise conflict("Нельзя деактивировать последнего активного super_admin.")
        target.is_active = is_active
        target.deactivated_at = None if is_active else timezone.now()
        target.deactivated_by = None if is_active else actor
        target.save(update_fields=["is_active", "deactivated_at", "deactivated_by"])
        warnings = []
        open_tasks = None
        if not is_active:
            from apps.tasks.models import ACTIVE_STATUSES, Task

            revoke_user_tokens(target)
            warnings = clear_head_if_invalid(target)
            open_tasks = Task.objects.filter(assignee=target, status__in=ACTIVE_STATUSES).count()
            uid = target.pk
            transaction.on_commit(lambda: ws.send_to_user(uid, "session.revoked", {}))
        invalidate_user(target.pk)
        audit.log(
            "user.activated" if is_active else "user.deactivated",
            target,
            actor,
            {"reason": reason} if reason else {},
            target_user=target,
        )
    return target, warnings, open_tasks


def reset_password(actor, target, new_password):
    check_password_strength(new_password, target, field="new_password")
    with transaction.atomic():
        target.set_password(new_password)
        target.must_change_password = True
        target.save(update_fields=["password", "must_change_password"])
        revoke_user_tokens(target)
        audit.log("auth.password_reset_by_admin", target, actor, {}, target_user=target)


def _queue_invite(actor, user):
    from .tasks import send_invite_email

    audit.log("user.invited", user, actor, {"email": user.email}, target_user=user)
    transaction.on_commit(lambda: send_invite_email.delay(str(user.pk)))


def invite_user(actor, target):
    """Повторное приглашение. Только пока человек не установил пароль: потом есть сброс."""
    with transaction.atomic():
        target = User.staff.select_for_update(of=("self",)).get(pk=target.pk)
        if not target.is_active:
            raise conflict("Пользователь деактивирован.")
        if target.has_usable_password():
            raise conflict("Пользователь уже установил пароль.", code="already_accepted")
        _queue_invite(actor, target)


def send_invite(user_id):
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None or user.has_usable_password():
        return False
    days = settings.PASSWORD_LINK_INVITE_SECONDS // 86400
    send_mail(
        "Приглашение в CRM",
        f"Здравствуйте, {user.first_name}!\n\n"
        "Для вас создана учётная запись. Чтобы начать работу, установите пароль по ссылке:\n"
        f"{links.build_link(user, links.invite_token)}\n\n"
        f"Ссылка действует {days} дн. и только один раз. Если она устарела, попросите новую у администратора.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )
    return True


def send_password_reset(email, ip=""):
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None:
        return False
    minutes = settings.PASSWORD_LINK_RESET_SECONDS // 60
    send_mail(
        "Сброс пароля в CRM",
        f"Здравствуйте, {user.first_name}!\n\n"
        "Чтобы установить новый пароль, перейдите по ссылке:\n"
        f"{links.build_link(user, links.reset_token)}\n\n"
        f"Ссылка действует {minutes} мин. и только один раз. "
        "Если вы не запрашивали сброс, ничего не делайте: пароль останется прежним.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )
    audit.log("auth.password_reset_requested", user, None, {"ip": ip}, target_user=user)
    return True


def set_password_by_link(uid, token, new_password):
    """Установка пароля по ссылке сброса или приглашения. Все открытые сессии завершаются."""
    invalid = ApiError(400, "link_invalid", "Ссылка недействительна или устарела. Запросите новую.")
    pk = links.user_pk_from_uid(uid)
    with transaction.atomic():
        try:
            # блокировка не даёт использовать одну ссылку дважды параллельно
            user = User.objects.select_for_update(of=("self",)).filter(pk=pk).first()
        except (DjangoValidationError, ValueError):
            user = None
        if user is None or not user.is_active:
            raise invalid
        invited = links.invite_token.check_token(user, token)
        if not invited and not links.reset_token.check_token(user, token):
            raise invalid
        check_password_strength(new_password, user, field="new_password")
        user.set_password(new_password)
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        revoke_user_tokens(user)
        audit.log(
            "auth.password_set_by_link",
            user,
            user,
            {"kind": "invite" if invited else "reset"},
            target_user=user,
        )
    return user


def change_access(actor, target, role_code, supervised_ids):
    """PUT /users/{id}/access/."""
    role = Role.objects.filter(code=role_code).first()
    if role is None:
        raise validation_error({"role": ["Неизвестная роль."]})
    a = get_access_context(actor)
    if actor.role.code != SUPER_ADMIN and not role.rank < a.rank:
        raise permission_denied("Нельзя назначить роль не ниже вашей.")
    depts = _resolve_departments(supervised_ids, "supervised_department_ids")
    with transaction.atomic():
        target = (
            User.objects.select_for_update(of=("self",)).select_related("role", "profile").get(pk=target.pk)
        )
        if (
            target.role.code == SUPER_ADMIN
            and role.code != SUPER_ADMIN
            and target.is_active
            and _count_active_super_admins(exclude=target) == 0
        ):
            raise conflict("Нельзя снять роль у последнего активного super_admin.")
        old_role = target.role
        old_scope = sorted(str(i) for i in target.scopes.values_list("department_id", flat=True))
        new_scope = sorted(str(d.pk) for d in depts)
        warnings = []
        if old_role.pk != role.pk:
            target.role = role
            target.save(update_fields=["role"])
            audit.log(
                "user.role_changed", target, actor, {"role": [old_role.code, role.code]}, target_user=target
            )
        if old_scope != new_scope:
            target.scopes.exclude(department__in=depts).delete()
            existing = set(target.scopes.values_list("department_id", flat=True))
            for d in depts:
                if d.pk not in existing:
                    UserDepartmentScope.objects.create(user=target, department=d, granted_by=actor)
            audit.log(
                "user.scope_changed",
                target,
                actor,
                {"departments": [old_scope, new_scope]},
                target_user=target,
            )
        target = User.objects.select_related("role", "profile__department").get(pk=target.pk)
        warnings += clear_head_if_invalid(target)
        invalidate_user(target.pk)
        notify_me_changed(target.pk)
    return target, warnings


def _check_scope(scope_type, scope_id):
    if scope_type == ScopeType.ORGANIZATION:
        if scope_id is not None:
            raise validation_error({"scope_id": ["Для всей организации идентификатор не указывается."]})
        return
    model = {
        ScopeType.COMPANY: Company,
        ScopeType.BRANCH: Branch,
        ScopeType.DEPARTMENT: Department,
    }[scope_type]
    obj = model.objects.filter(pk=scope_id).first() if scope_id else None
    if obj is None or not obj.is_active:
        raise validation_error({"scope_id": ["Область не найдена или неактивна."]})


def add_assignment(actor, target, data):
    """POST /users/{id}/assignments/ — дополнительная роль в области."""
    if target.is_portal:
        raise validation_error({"role": ["Внешней учётке нельзя назначать внутренние роли."]})
    role = Role.objects.filter(code=data["role"]).first()
    if role is None:
        raise validation_error({"role": ["Неизвестная роль."]})
    if actor.role.code != SUPER_ADMIN and not role.rank < get_access_context(actor).rank:
        raise permission_denied("Нельзя назначить роль не ниже вашей.")
    scope_type, scope_id = data["scope_type"], data.get("scope_id")
    _check_scope(scope_type, scope_id)
    start, end = data.get("valid_from"), data.get("valid_to")
    if start and end and end < start:
        raise validation_error({"valid_to": ["Конец срока раньше начала."]})
    with transaction.atomic():
        try:
            with transaction.atomic():
                assignment = RoleAssignment.objects.create(
                    user=target,
                    role=role,
                    scope_type=scope_type,
                    scope_id=scope_id,
                    valid_from=start,
                    valid_to=end,
                    granted_by=actor,
                )
        except IntegrityError:
            raise conflict("Такое назначение уже есть.")
        audit.log(
            "user.assignment_added",
            target,
            actor,
            {"role": role.code, "scope_type": scope_type, "scope_id": str(scope_id) if scope_id else None},
            target_user=target,
        )
        invalidate_user(target.pk)
        notify_me_changed(target.pk)
    return assignment


def remove_assignment(actor, target, assignment):
    if actor.role.code != SUPER_ADMIN and not assignment.role.rank < get_access_context(actor).rank:
        raise permission_denied("Нельзя снять роль не ниже вашей.")
    with transaction.atomic():
        info = {
            "role": assignment.role.code,
            "scope_type": assignment.scope_type,
            "scope_id": str(assignment.scope_id) if assignment.scope_id else None,
        }
        assignment.delete()
        audit.log("user.assignment_removed", target, actor, info, target_user=target)
        invalidate_user(target.pk)
        notify_me_changed(target.pk)


def ensure_can_act(actor, target):
    if not can_act_on_user(actor, target):
        raise permission_denied()


def ensure_profile(user):
    EmployeeProfile.objects.get_or_create(user=user)


__all__ = ["DIRECTOR", "ApiError"]
