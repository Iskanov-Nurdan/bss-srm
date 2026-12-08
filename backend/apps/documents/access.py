"""Доступ к документам (ARCHITECTURE §7.4).

Два представления одной логики: SQL-аннотация `access_rank_expr` (списки, visible_to, my_access) и
Python-функция `document_access_level` (проверки объекта). Согласованность покрыта параметризованным тестом.
"""

from django.db.models import Case, Exists, IntegerField, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, Greatest

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import validation_error

from .models import LEVEL_RANK, RANK_LEVEL, CategoryAccess, Document, DocumentAccess

DIRECTOR = "director"
SUPER_ADMIN = "super_admin"
OBSERVER = "observer"


def _level_case(field="level"):
    return Case(
        When(**{field: "manage"}, then=Value(4)),
        When(**{field: "edit"}, then=Value(3)),
        When(**{field: "download"}, then=Value(2)),
        When(**{field: "view"}, then=Value(1)),
        default=Value(0),
        output_field=IntegerField(),
    )


def _category_grant_q(user, dept_id):
    q = Q(user_id=user.pk)
    if dept_id:
        q |= Q(department_id=dept_id)
    return q


def access_rank_expr(user):
    ctx = get_access_context(user)
    dept_id = ctx.department_id
    role = ctx.role_code
    zero = Value(0, output_field=IntegerField())

    cat_grants = CategoryAccess.objects.filter(category_id=OuterRef("category_id")).filter(
        _category_grant_q(user, dept_id)
    )
    # 1. владелец: активен и (в отделе документа или имеет грант на категорию)
    owner_dept_q = Q(department_id=dept_id) if dept_id else Q(pk__in=[])
    owner_cond = Q(owner_id=user.pk) & (owner_dept_q | Exists(cat_grants))
    e_owner = Case(When(owner_cond, then=Value(4)), default=zero, output_field=IntegerField())
    # 2. персональный грант
    e_doc = Coalesce(
        Subquery(
            DocumentAccess.objects.filter(document_id=OuterRef("pk"), user=user)
            .annotate(r=_level_case())
            .values("r")[:1],
            output_field=IntegerField(),
        ),
        zero,
    )
    # 3. грант на категорию (пользователю или его отделу) - максимум
    e_cat = Coalesce(
        Subquery(
            cat_grants.annotate(r=_level_case()).order_by("-r").values("r")[:1], output_field=IntegerField()
        ),
        zero,
    )
    # 4. директор
    e_dir = Value(4, output_field=IntegerField()) if role == DIRECTOR else zero
    # 5. не confidential
    not_conf = ~Q(confidentiality="confidential")
    whens = []
    if role == SUPER_ADMIN:
        whens.append(When(not_conf, then=Value(4)))
    if ctx.managed:
        whens.append(When(not_conf & Q(department_id__in=list(ctx.managed)), then=Value(4)))
    low = 1 if role == OBSERVER else 2
    dept_ids = set(ctx.supervised)
    if dept_id:
        dept_ids.add(dept_id)
    if dept_ids:
        whens.append(
            When(Q(confidentiality="department") & Q(department_id__in=list(dept_ids)), then=Value(low))
        )
    whens.append(When(Q(confidentiality="internal"), then=Value(low)))
    e_general = Case(*whens, default=zero, output_field=IntegerField())
    return Greatest(e_owner, e_doc, e_cat, e_dir, e_general)


def category_access_rank(user, category):
    ctx = get_access_context(user)
    best = 0
    for g in CategoryAccess.objects.filter(category=category).filter(
        _category_grant_q(user, ctx.department_id)
    ):
        best = max(best, LEVEL_RANK[g.level])
    return best


def document_access_rank(user, doc):
    """Python-эквивалент access_rank_expr (0 = нет доступа)."""
    ctx = get_access_context(user)
    role = ctx.role_code
    dept_id = ctx.department_id
    best = 0
    cat_rank = category_access_rank(user, doc.category)
    if doc.owner_id == user.pk and user.is_active and (dept_id == doc.department_id or cat_rank > 0):
        best = 4
    grant = DocumentAccess.objects.filter(document=doc, user=user).values_list("level", flat=True).first()
    if grant:
        best = max(best, LEVEL_RANK[grant])
    best = max(best, cat_rank)
    if role == DIRECTOR:
        best = 4
    if doc.confidentiality != "confidential":
        low = 1 if role == OBSERVER else 2
        if role == SUPER_ADMIN:
            best = 4
        if doc.department_id in ctx.managed:
            best = max(best, 4)
        dept_ids = set(ctx.supervised) | ({dept_id} if dept_id else set())
        if doc.confidentiality == "department" and doc.department_id in dept_ids:
            best = max(best, low)
        if doc.confidentiality == "internal":
            best = max(best, low)
    return best


def document_access_level(user, doc):
    rank = document_access_rank(user, doc)
    return RANK_LEVEL.get(rank)


def rank_to_level(rank):
    return RANK_LEVEL.get(rank)


def has_strong_access(user, doc):
    """«Сильный доступ»: director или CategoryAccess manage на категорию документа."""
    ctx = get_access_context(user)
    return ctx.role_code == DIRECTOR or category_access_rank(user, doc.category) >= 4


def can_set_confidential(user, doc_department_id, category):
    """Поставить confidential: director, менеджер отдела документа, CategoryAccess >= edit на категорию."""
    ctx = get_access_context(user)
    return (
        ctx.role_code == DIRECTOR
        or (ctx.has_perm("tasks.manage") and doc_department_id in ctx.managed)
        or category_access_rank(user, category) >= 3
    )


def get_visible_document(user, pk, min_rank=1):
    """Возвращает Document (с my_access_rank) или None, если невидим."""
    return (
        Document.objects.visible_to(user)
        .select_related("category", "department", "owner__profile__department", "current_version")
        .filter(pk=pk)
        .first()
    )


def editable_documents(user, ids, strict=True):
    ids = list(dict.fromkeys(ids))
    docs = {d.pk: d for d in Document.objects.visible_to(user).filter(pk__in=ids, my_access_rank__gte=3)}
    if strict:
        errors = {
            f"document_ids.{i}": ["Документ не найден или нет права редактирования."]
            for i, pk in enumerate(ids)
            if pk not in docs
        }
        if errors:
            raise validation_error(errors)
    return [docs[i] for i in ids if i in docs]
