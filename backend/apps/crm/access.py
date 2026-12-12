"""Видимость продаж: только по разрешению и только в своих филиалах (воронка без филиала - общая)."""

from django.db.models import Q

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import Customer, CustomerContact, Deal, Lead, Pipeline


def _branches(user, code):
    return get_access_context(user).branches_for(code)


def _scoped(qs, user, code, lookup):
    scope = _branches(user, code)
    if scope is None:
        return qs
    return qs.filter(**{f"{lookup}__in": scope})


def pipelines_for(user):
    qs = Pipeline.objects.all()
    scope = _branches(user, "crm.sales_pipeline.view")
    if scope is None:
        return qs
    return qs.filter(Q(branch__isnull=True) | Q(branch_id__in=scope))


def leads_for(user):
    return _scoped(Lead.objects.all(), user, "crm.leads.view", "branch_id")


def customers_for(user):
    return _scoped(Customer.objects.all(), user, "crm.customers.view", "branch_id")


def contacts_for(user):
    return _scoped(CustomerContact.objects.all(), user, "crm.contacts.view", "customer__branch_id")


def deals_for(user):
    return _scoped(Deal.objects.all(), user, "crm.deals.view", "branch_id")


def require_in_branch(user, code, branch_id):
    """Запись видима (иначе 404), но без права в её филиале - 403."""
    if not get_access_context(user).has_perm_in(code, branch_id=branch_id):
        raise permission_denied()


def get_or_404(qs, pk):
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj


def customers_for_contacts(user, code):
    """Клиенты, к которым пользователь вправе добавлять контакты: область задаёт право на контакты, не на клиентов."""
    return _scoped(Customer.objects.all(), user, code, "branch_id")
