"""Центральные функции видимости и прав (ARCHITECTURE §7.2-7.3).

Все списки и детали строятся только через них. Контекст доступа кэшируется в Redis на 5 минут
(`acl:{gen}:{user_id}`); если Redis недоступен - читается из БД.
"""

import logging
import uuid
from dataclasses import dataclass, field

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from .catalog import DEPUTY, DIRECTOR, EMPLOYEE, HEAD, OBSERVER, SUPER_ADMIN

logger = logging.getLogger(__name__)

ACL_TTL = 300
GEN_KEY = "acl:gen"
ORG_WIDE_ROLES = (SUPER_ADMIN, DIRECTOR)


@dataclass(frozen=True)
class Grant:
    """Разрешения, действующие только в области: вся организация, отделы или филиалы."""

    permissions: frozenset
    organization: bool = False
    departments: frozenset = frozenset()
    branches: frozenset = frozenset()

    def covers(self, department_id=None, branch_id=None):
        if self.organization:
            return True
        return (department_id is not None and department_id in self.departments) or (
            branch_id is not None and branch_id in self.branches
        )

    def to_dict(self):
        return {
            "permissions": sorted(self.permissions),
            "organization": self.organization,
            "departments": sorted(str(i) for i in self.departments),
            "branches": sorted(str(i) for i in self.branches),
        }

    @classmethod
    def from_dict(cls, d):
        u = uuid.UUID
        return cls(
            permissions=frozenset(d["permissions"]),
            organization=d["organization"],
            departments=frozenset(u(i) for i in d["departments"]),
            branches=frozenset(u(i) for i in d["branches"]),
        )


@dataclass
class AccessContext:
    user_id: str
    role_code: str
    rank: int
    department_id: str | None
    permissions: frozenset = field(default_factory=frozenset)
    managed: frozenset = field(default_factory=frozenset)
    supervised: frozenset = field(default_factory=frozenset)
    visible: frozenset = field(default_factory=frozenset)
    grants: tuple = ()

    def has_perm(self, codename):
        """Право есть где-либо. Для проверки конкретной записи используйте `has_perm_in`."""
        return codename in self.permissions

    def has_perm_in(self, codename, *, department_id=None, branch_id=None):
        """Право действует для записи: хотя бы одно назначение с этим правом покрывает её отдел или филиал."""
        return any(codename in g.permissions and g.covers(department_id, branch_id) for g in self.grants)

    @property
    def scoped_permissions(self):
        """Права, которые действуют только в части филиалов: в `permissions` их нет."""
        return frozenset().union(*(g.permissions for g in self.grants)) - self.permissions

    def has_perm_anywhere(self, codename):
        """Право действует хотя бы в одной области. Годится только там, где запись затем проверяется
        через `has_perm_in` или `branches_for`: сама по себе эта проверка область не ограничивает."""
        return codename in self.permissions or any(codename in g.permissions for g in self.grants)

    def branches_for(self, codename):
        """Филиалы, где действует разрешение: None - везде, пустое множество - нигде."""
        grants = [g for g in self.grants if codename in g.permissions]
        if any(g.organization for g in grants):
            return None
        return frozenset().union(*(g.branches for g in grants)) if grants else frozenset()

    def branch_scope(self):
        """None - без ограничения по филиалам; иначе множество доступных филиалов (запись вне него - 404)."""
        if any(g.organization for g in self.grants):
            return None
        return frozenset().union(*(g.branches for g in self.grants)) if self.grants else frozenset()

    @property
    def is_org_wide(self):
        return self.role_code in ORG_WIDE_ROLES

    def to_dict(self):
        return {
            "user_id": str(self.user_id),
            "role_code": self.role_code,
            "rank": self.rank,
            "department_id": str(self.department_id) if self.department_id else None,
            "permissions": sorted(self.permissions),
            "managed": sorted(str(i) for i in self.managed),
            "supervised": sorted(str(i) for i in self.supervised),
            "visible": sorted(str(i) for i in self.visible),
            "grants": [g.to_dict() for g in self.grants],
        }

    @classmethod
    def from_dict(cls, d):
        u = uuid.UUID
        return cls(
            user_id=d["user_id"],
            role_code=d["role_code"],
            rank=d["rank"],
            department_id=u(d["department_id"]) if d["department_id"] else None,
            permissions=frozenset(d["permissions"]),
            managed=frozenset(u(i) for i in d["managed"]),
            supervised=frozenset(u(i) for i in d["supervised"]),
            visible=frozenset(u(i) for i in d["visible"]),
            grants=tuple(Grant.from_dict(g) for g in d["grants"]),
        )


def _generation():
    try:
        return cache.get(GEN_KEY, 0)
    except Exception:  # noqa: BLE001
        return 0


def _key(user_id, gen=None):
    return f"acl:{_generation() if gen is None else gen}:{user_id}"


def compute_access_context(user):
    from apps.organizations.models import Department

    if user.is_portal:
        # внешняя учётка не имеет внутренних прав и областей, какой бы ни была её роль
        return AccessContext(user_id=str(user.pk), role_code="portal", rank=0, department_id=None)
    role = user.role
    perms = frozenset(role.permissions.values_list("codename", flat=True))
    profile = getattr(user, "profile", None)
    dept_id = profile.department_id if profile else None
    supervised = frozenset(user.scopes.values_list("department_id", flat=True))
    if role.code in ORG_WIDE_ROLES:
        managed = frozenset(Department.objects.filter(is_active=True).values_list("id", flat=True))
    elif role.code == "deputy_director":
        managed = supervised
    elif role.code == "department_head" and dept_id:
        managed = frozenset([dept_id])
    else:
        managed = frozenset()
    if role.code in ("department_head", "observer"):
        visible = managed | supervised
    elif role.code == "deputy_director":
        visible = managed
    else:
        visible = managed
    branch_id = profile.branch_id if profile else None
    own_scope = frozenset(managed | supervised | ({dept_id} if dept_id else set()))
    grants = [
        Grant(
            permissions=perms,
            organization=role.code in ORG_WIDE_ROLES,
            departments=own_scope,
            branches=frozenset([branch_id]) if branch_id else frozenset(),
        )
    ]
    managed, visible = set(managed), set(visible)
    for assignment in _active_assignments(user):
        perms, managed, visible = _merge_assignment(assignment, grants, perms, managed, visible)
    return AccessContext(
        user_id=str(user.pk),
        role_code=role.code,
        rank=role.rank,
        department_id=dept_id,
        permissions=perms,
        managed=frozenset(managed),
        supervised=supervised,
        visible=frozenset(visible),
        grants=tuple(grants),
    )


def _active_assignments(user):
    today = timezone.now().date()
    return list(
        user.assignments.filter(Q(valid_from__isnull=True) | Q(valid_from__lte=today))
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=today))
        .select_related("role")
        .prefetch_related("role__permissions")
    )


def _merge_assignment(a, grants, perms, managed, visible):
    """Добавляет назначение. Для существующих модулей (знают только отделы) учитываются организация и отделы;
    филиалы и компании попадают лишь в `grants` - их читают новые модули."""
    from apps.organizations.models import Branch, Department

    role_perms = frozenset(p.codename for p in a.role.permissions.all())
    organization, departments, branches = False, frozenset(), frozenset()
    if a.scope_type == "organization":
        organization = True
    elif a.scope_type == "department":
        departments = frozenset([a.scope_id])
    elif a.scope_type == "branch":
        branches = frozenset([a.scope_id])
    elif a.scope_type == "company":
        branches = frozenset(Branch.objects.filter(company_id=a.scope_id).values_list("pk", flat=True))
    grants.append(Grant(role_perms, organization, departments, branches))
    if organization or departments:
        legacy = (
            frozenset(Department.objects.filter(is_active=True).values_list("id", flat=True))
            if organization
            else departments
        )
        if a.role.code in (*ORG_WIDE_ROLES, DEPUTY, HEAD):
            managed |= legacy
            visible |= legacy
        elif a.role.code == OBSERVER or organization and a.role.code != EMPLOYEE:
            visible |= legacy
        perms = perms | role_perms
    return perms, managed, visible


def get_access_context(user):
    cached = getattr(user, "_acl_ctx", None)
    if cached is not None:
        return cached
    ctx = None
    try:
        data = cache.get(_key(user.pk))
        if data:
            ctx = AccessContext.from_dict(data)
    except Exception:  # noqa: BLE001 - Redis недоступен: читаем из БД
        logger.warning("ACL cache unavailable, falling back to DB")
    if ctx is None:
        ctx = compute_access_context(user)
        try:
            cache.set(_key(user.pk), ctx.to_dict(), ACL_TTL)
        except Exception:  # noqa: BLE001
            pass
    user._acl_ctx = ctx
    return ctx


def invalidate_user(user_id):
    """Персональная инвалидация кэша прав."""
    try:
        cache.delete(_key(user_id))
    except Exception:  # noqa: BLE001
        pass


def bump_generation():
    """Глобальная инвалидация (матрица ролей, список отделов)."""
    try:
        cache.add(GEN_KEY, 0, timeout=None)
        cache.incr(GEN_KEY)
    except Exception:  # noqa: BLE001
        pass


def managed_department_ids(user):
    return get_access_context(user).managed


def visible_department_ids(user):
    return get_access_context(user).visible


def is_department_manager(user, department):
    dept_id = getattr(department, "pk", department)
    return dept_id in get_access_context(user).managed


def user_has_perm(user, codename):
    return codename in get_access_context(user).permissions


def can_act_on_user(actor, target):
    """Ранги + область (ARCHITECTURE §7.2). Права `users.manage` проверяются отдельно."""
    a = get_access_context(actor)
    t_rank = target.role.rank
    if a.role_code == SUPER_ADMIN:
        return True
    if not t_rank < a.rank:
        return False
    if a.is_org_wide:
        return True
    target_dept = getattr(getattr(target, "profile", None), "department_id", None)
    return target_dept is not None and target_dept in a.managed
