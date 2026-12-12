"""Определение согласующих по правилу шага. Инициатор исключается всегда; отбираются только те,
кто вправе решать в области экземпляра (`has_perm_in`), иначе решение всё равно получило бы 403."""

from django.db.models import Q

from apps.accounts.models import User
from apps.accounts.scopes import get_access_context

APPROVE = "management.approvals.approve"


def can_decide(user, department_id):
    return get_access_context(user).has_perm_in(APPROVE, department_id=department_id)


def _staff():
    return User.staff.filter(is_active=True)


def _manager_levels(department_id):
    """Уровни: head отдела -> head-ы отдела -> замы с этим отделом -> директора."""
    from apps.organizations.models import Department

    if department_id is not None:
        dept = Department.objects.select_related("head").filter(pk=department_id).first()
        if dept and dept.head and dept.head.is_active:
            yield [dept.head]
        yield list(_staff().filter(role__code="department_head", profile__department_id=department_id))
        yield list(_staff().filter(role__code="deputy_director", scopes__department_id=department_id))
    yield list(_staff().filter(role__code="director"))


def _candidates(rule, instance):
    kind = rule["rule"]
    if kind == "role":
        code = rule["role"]
        return list(_staff().filter(Q(role__code=code) | Q(assignments__role__code=code)).distinct())
    if kind == "user_field":
        uid = instance.context.get(rule["field"])
        return list(_staff().filter(pk=uid)) if uid else []
    if kind == "explicit":
        return list(_staff().filter(pk__in=rule["user_ids"]))
    return []


def _eligible(users, instance, exclude_ids):
    seen, result = set(), []
    for u in users:
        if u.pk in seen or u.pk == instance.initiator_id or u.pk in exclude_ids:
            continue
        seen.add(u.pk)
        if can_decide(u, instance.department_id):
            result.append(u)
    return result


def resolve(rule, instance, exclude_ids=()):
    """Список согласующих; для department_manager пустой уровень сменяется следующим."""
    exclude_ids = set(exclude_ids)
    if rule["rule"] == "department_manager":
        for level in _manager_levels(instance.department_id):
            users = _eligible(level, instance, exclude_ids)
            if users:
                return users
        return []
    return _eligible(_candidates(rule, instance), instance, exclude_ids)
