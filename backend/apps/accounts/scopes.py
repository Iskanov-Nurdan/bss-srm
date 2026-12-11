"""Центральные функции видимости и прав (ARCHITECTURE §7.2-7.3).

Все списки и детали строятся только через них. Контекст доступа кэшируется в Redis на 5 минут
(`acl:{gen}:{user_id}`); если Redis недоступен - читается из БД.
"""

import logging
import uuid
from dataclasses import dataclass, field

from django.core.cache import cache

from .catalog import DIRECTOR, SUPER_ADMIN

logger = logging.getLogger(__name__)

ACL_TTL = 300
GEN_KEY = "acl:gen"
ORG_WIDE_ROLES = (SUPER_ADMIN, DIRECTOR)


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

    def has_perm(self, codename):
        return codename in self.permissions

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
    return AccessContext(
        user_id=str(user.pk),
        role_code=role.code,
        rank=role.rank,
        department_id=dept_id,
        permissions=perms,
        managed=managed,
        supervised=supervised,
        visible=frozenset(visible),
    )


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
