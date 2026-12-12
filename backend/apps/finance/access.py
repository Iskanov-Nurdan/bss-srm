"""Видимость финансов: по разрешению и по филиалу. Запись без филиала (уровень компании) видна
только тем, у кого право действует на всю организацию. Невидимое - 404, видимое без права на действие - 403."""

from apps.accounts.scopes import get_access_context
from apps.common.exceptions import not_found, permission_denied

from .models import Discount, FinAccount, Invoice, Payment, Refund, Transaction


def _scoped(qs, user, code):
    scope = get_access_context(user).branches_for(code)
    if scope is None:
        return qs
    return qs.filter(branch_id__in=scope)


def accounts_for(user):
    return _scoped(FinAccount.objects.all(), user, "finance.accounts.view")


def transactions_for(user):
    return _scoped(Transaction.objects.all(), user, "finance.transactions.view")


def invoices_for(user):
    return _scoped(Invoice.objects.all(), user, "finance.invoices.view")


def payments_for(user):
    return _scoped(Payment.objects.all(), user, "finance.payments.view")


def require(user, code, branch_id):
    """Право на действие в филиале записи (None - уровень компании: только организация целиком)."""
    if not get_access_context(user).has_perm_in(code, branch_id=branch_id):
        raise permission_denied()


def get_or_404(qs, pk):
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise not_found()
    return obj


def require_any(user, code):
    """Справочники без филиала (статьи): право в любой области."""
    if not get_access_context(user).has_perm(code):
        raise permission_denied()


def students_for(user, code):
    """Студенты филиалов, где у пользователя есть право `code` (оплаты студентов не требуют прав на обучение)."""
    from apps.education.models import Student

    return _scoped(Student.objects.all(), user, code)


def enrollments_for(user, code):
    from apps.education.models import Enrollment

    scope = get_access_context(user).branches_for(code)
    qs = Enrollment.objects.all()
    return qs if scope is None else qs.filter(student__branch_id__in=scope)


def refunds_for(user, code="education.refunds.view"):
    return _scoped(Refund.objects.all(), user, code)


def discounts_for(user, code="education.discounts.view"):
    return _scoped(Discount.objects.all(), user, code)
