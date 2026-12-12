import html

from django.db.models import Case, DecimalField, F, Q, Sum, When
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPerm, HasScopedPerm
from apps.common.exceptions import not_found, validation_error
from apps.common.filters import apply_ordering
from apps.common.idempotency import run_idempotent
from apps.common.pagination import StandardPagination

from . import access, services
from . import serializers as sz
from .models import FinCategory, Invoice, Payment
from .money import q2, s


def _perm(request, read, write, methods=("GET",)):
    return [HasScopedPerm(read if request.method in methods else write)()]


def _body(serializer_class, request):
    ser = serializer_class(data=request.data)
    ser.is_valid(raise_exception=True)
    return ser.validated_data


def _paged(request, qs, build):
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response([build(x) for x in page])


def _filter(request, qs, params):
    """params: {query_param: orm_lookup}; некорректное значение - 400."""
    for param, lookup in params.items():
        value = request.query_params.get(param)
        if value:
            try:
                qs = qs.filter(**{lookup: value})
                str(qs.query)
            except (ValueError, TypeError, Exception) as exc:  # noqa: BLE001
                raise validation_error({param: ["Некорректное значение."]}) from exc
    return qs


# ------------------------------------------------------------------ payloads
def _balance(a):
    annotated = getattr(a, "tx_total", None)
    if annotated is None and not hasattr(a, "tx_total"):
        return services.account_balance(a)
    return q2(a.opening_balance + (annotated or services.ZERO))


def account_payload(a):
    return {
        "id": a.pk,
        "company_id": a.company_id,
        "branch_id": a.branch_id,
        "kind": a.kind,
        "name": a.name,
        "currency": a.currency,
        "number": a.number or None,
        "opening_balance": s(a.opening_balance),
        "balance": s(_balance(a)),
        "is_active": a.is_active,
        "created_at": a.created_at,
    }


def category_payload(c):
    return {
        "id": c.pk,
        "code": c.code,
        "title": c.title,
        "direction": c.direction,
        "parent_id": c.parent_id,
        "is_active": c.is_active,
    }


def transaction_payload(t):
    return {
        "id": t.pk,
        "company_id": t.company_id,
        "branch_id": t.branch_id,
        "account_id": t.account_id,
        "direction": t.direction,
        "amount": s(t.amount),
        "currency": t.currency,
        "occurred_on": t.occurred_on,
        "category_id": t.category_id,
        "payment_id": t.payment_id,
        "status": t.status,
        "reversal_of_id": t.reversal_of_id,
        "transfer_group": t.transfer_group,
        "description": t.description,
        "posted_at": t.posted_at,
        "created_at": t.created_at,
    }


def invoice_payload(i, full=False):
    data = {
        "id": i.pk,
        "number": i.number or None,
        "company_id": i.company_id,
        "branch_id": i.branch_id,
        "direction": i.direction,
        "person_id": i.person_id,
        "person_name": str(i.person) if i.person_id else None,
        "party_name": i.party_name or None,
        "student_id": i.student_id,
        "issued_on": i.issued_on,
        "due_on": i.due_on,
        "total": s(i.total),
        "paid_total": s(i.paid_total),
        "balance_due": s(i.total - i.paid_total),
        "status": i.status,
        "created_at": i.created_at,
    }
    if full:
        data["void_reason"] = i.void_reason or None
        data["lines"] = [
            {
                "id": ln.pk,
                "title": ln.title,
                "quantity": f"{ln.quantity:.3f}",
                "unit_price": s(ln.unit_price),
                "discount": s(ln.discount),
                "amount": s(ln.amount),
                "category_id": ln.category_id,
                "enrollment_id": ln.enrollment_id,
            }
            for ln in i.lines.all()
        ]
    return data


def payment_payload(p, full=False):
    allocated = sum((a.amount for a in p.allocations.all() if a.reversed_at is None), services.ZERO)
    data = {
        "id": p.pk,
        "number": p.number,
        "company_id": p.company_id,
        "branch_id": p.branch_id,
        "account_id": p.account_id,
        "payer_id": p.payer_id,
        "payer_name": p.payer_name or None,
        "direction": p.direction,
        "method": p.method,
        "amount": s(p.amount),
        "allocated": s(allocated),
        "unallocated": s(p.amount - allocated),
        "paid_at": p.paid_at,
        "external_ref": p.external_ref,
        "status": p.status,
        "posted_at": p.posted_at,
        "created_at": p.created_at,
    }
    if full:
        data["comment"] = p.comment or None
        data["allocations"] = [
            {"invoice_id": a.invoice_id, "amount": s(a.amount), "reversed_at": a.reversed_at}
            for a in p.allocations.all()
        ]
    return data


def _invoice_qs():
    return Invoice.objects.select_related("person").prefetch_related("lines")


def _payment_qs():
    return Payment.objects.prefetch_related("allocations")


# ------------------------------------------------------------------ счета и кассы
class AccountsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.accounts.view", "finance.accounts.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = access.accounts_for(request.user)
        qs = _filter(request, qs, {"company": "company_id", "branch": "branch_id", "kind": "kind"})
        if request.query_params.get("is_active") in ("true", "false"):
            qs = qs.filter(is_active=request.query_params["is_active"] == "true")
        qs = qs.annotate(
            tx_total=Sum(
                Case(
                    When(transactions__direction="in", then=F("transactions__amount")),
                    default=-F("transactions__amount"),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                ),
                filter=Q(transactions__status__in=["posted", "reversed"]),
            )
        )
        return _paged(request, qs.order_by("company_id", "name", "id"), account_payload)

    @extend_schema(request=sz.AccountCreateSerializer, responses={201: dict})
    def post(self, request):
        acc = services.create_account(request.user, _body(sz.AccountCreateSerializer, request))
        return Response(account_payload(acc), status=201)


class AccountDetailView(APIView):
    def get_permissions(self):
        m = self.request.method
        code = {"GET": "view", "PATCH": "update", "DELETE": "archive"}.get(m, "view")
        return [HasScopedPerm(f"finance.accounts.{code}")()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(account_payload(access.get_or_404(access.accounts_for(request.user), pk)))

    @extend_schema(request=sz.AccountPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        acc = services.update_account(request.user, pk, _body(sz.AccountPatchSerializer, request))
        return Response(account_payload(acc))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_account(request.user, pk)
        return Response(status=204)


class CategoriesView(APIView):
    """Статьи общие для организации: читают все с правом просмотра в любой области, правят - с правом на организацию."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [HasScopedPerm("finance.transactions.view")()]
        return [HasPerm("finance.transactions.create")()]

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _filter(request, FinCategory.objects.all(), {"direction": "direction"})
        return _paged(request, qs.order_by("code"), category_payload)

    @extend_schema(request=sz.CategoryCreateSerializer, responses={201: dict})
    def post(self, request):
        cat = services.create_category(request.user, _body(sz.CategoryCreateSerializer, request))
        return Response(category_payload(cat), status=201)


class CategoryDetailView(APIView):
    def get_permissions(self):
        code = {"GET": "view", "PATCH": "update", "DELETE": "approve"}.get(self.request.method, "view")
        perm = HasScopedPerm if self.request.method == "GET" else HasPerm
        return [perm(f"finance.transactions.{code}")()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(category_payload(access.get_or_404(FinCategory.objects.all(), pk)))

    @extend_schema(request=sz.CategoryPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        cat = services.update_category(request.user, pk, _body(sz.CategoryPatchSerializer, request))
        return Response(category_payload(cat))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_category(request.user, pk)
        return Response(status=204)


# ------------------------------------------------------------------ операции
class TransactionsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.transactions.view", "finance.transactions.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = access.transactions_for(request.user)
        qs = _filter(
            request,
            qs,
            {
                "account": "account_id",
                "status": "status",
                "direction": "direction",
                "category": "category_id",
                "date_from": "occurred_on__gte",
                "date_to": "occurred_on__lte",
            },
        )
        qs = apply_ordering(
            qs,
            request.query_params.get("ordering"),
            {"occurred_on": (["occurred_on", "id"], ["-occurred_on", "id"])},
            "-occurred_on",
        )
        return _paged(request, qs, transaction_payload)

    @extend_schema(request=sz.TransactionCreateSerializer, responses={201: dict})
    def post(self, request):
        tx = services.create_transaction(request.user, _body(sz.TransactionCreateSerializer, request))
        return Response(transaction_payload(tx), status=201)


class TransactionDetailView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.transactions.view", "finance.transactions.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(transaction_payload(access.get_or_404(access.transactions_for(request.user), pk)))

    @extend_schema(request=sz.TransactionPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        tx = services.update_transaction(request.user, pk, _body(sz.TransactionPatchSerializer, request))
        return Response(transaction_payload(tx))


class TransactionPostView(APIView):
    permission_classes = [HasScopedPerm("finance.transactions.approve")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        return Response(transaction_payload(services.post_transaction(request.user, pk)))


class TransactionReverseView(APIView):
    permission_classes = [HasScopedPerm("finance.transactions.approve")]

    @extend_schema(request=sz.ReasonSerializer, responses={201: dict})
    def post(self, request, pk):
        rev = services.reverse_transaction(request.user, pk, _body(sz.ReasonSerializer, request)["reason"])
        return Response(transaction_payload(rev), status=201)


class TransferView(APIView):
    permission_classes = [HasScopedPerm("finance.transactions.approve")]

    @extend_schema(request=sz.TransferSerializer, responses={201: dict})
    def post(self, request):
        legs = services.transfer(request.user, _body(sz.TransferSerializer, request))
        return Response([transaction_payload(t) for t in legs], status=201)


# --------------------------------------------------------------------- счета
class InvoicesView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.invoices.view", "finance.invoices.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        p = request.query_params
        qs = _invoice_qs().filter(pk__in=access.invoices_for(request.user).values("pk"))
        qs = _filter(
            request,
            qs,
            {
                "status": "status",
                "student": "student_id",
                "company": "company_id",
                "branch": "branch_id",
                "due_from": "due_on__gte",
                "due_to": "due_on__lte",
            },
        )
        if p.get("search"):
            found = Q(number__icontains=p["search"]) | Q(party_name__icontains=p["search"])
            names = Q()
            for word in p["search"].split():
                names &= Q(person__last_name__icontains=word) | Q(person__first_name__icontains=word)
            qs = qs.filter(found | names)
        qs = apply_ordering(
            qs,
            p.get("ordering"),
            {
                "due_on": (["due_on", "id"], ["-due_on", "id"]),
                "created_at": (["created_at", "id"], ["-created_at", "id"]),
            },
            "-created_at",
        )
        return _paged(request, qs, invoice_payload)

    @extend_schema(request=sz.InvoiceCreateSerializer, responses={201: dict})
    def post(self, request):
        def handler():
            inv = services.create_invoice(request.user, _body(sz.InvoiceCreateSerializer, request))
            return Response(invoice_payload(_invoice_qs().get(pk=inv.pk), True), status=201)

        return run_idempotent(request, "invoices-list", handler)


class InvoiceDetailView(APIView):
    def get_permissions(self):
        code = {"GET": "view", "PATCH": "update", "DELETE": "archive"}.get(self.request.method, "view")
        return [HasScopedPerm(f"finance.invoices.{code}")()]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        inv = access.get_or_404(
            _invoice_qs().filter(pk__in=access.invoices_for(request.user).values("pk")), pk
        )
        return Response(invoice_payload(inv, True))

    @extend_schema(request=sz.InvoicePatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        inv = services.update_invoice(request.user, pk, _body(sz.InvoicePatchSerializer, request))
        return Response(invoice_payload(_invoice_qs().get(pk=inv.pk), True))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.archive_invoice(request.user, pk)
        return Response(status=204)


class InvoiceIssueView(APIView):
    permission_classes = [HasScopedPerm("finance.invoices.update")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        inv = services.issue_invoice(request.user, pk)
        return Response(invoice_payload(_invoice_qs().get(pk=inv.pk), True))


class InvoiceVoidView(APIView):
    permission_classes = [HasScopedPerm("finance.invoices.approve")]

    @extend_schema(request=sz.ReasonSerializer, responses={200: dict})
    def post(self, request, pk):
        inv = services.void_invoice(request.user, pk, _body(sz.ReasonSerializer, request)["reason"])
        return Response(invoice_payload(_invoice_qs().get(pk=inv.pk), True))


class InvoicePdfView(APIView):
    permission_classes = [HasScopedPerm("finance.invoices.view")]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk):
        inv = access.get_or_404(
            _invoice_qs().filter(pk__in=access.invoices_for(request.user).values("pk")), pk
        )
        if not inv.number:
            raise not_found("PDF доступен после выставления счёта.")
        rows = "".join(
            f"<tr><td>{html.escape(ln.title)}</td><td>{ln.quantity:.3f}</td><td>{s(ln.unit_price)}</td>"
            f"<td>{s(ln.discount)}</td><td>{s(ln.amount)}</td></tr>"
            for ln in inv.lines.all()
        )
        party = html.escape(inv.party_name or (str(inv.person) if inv.person_id else ""))
        doc = (
            "<html><head><meta charset='utf-8'><style>body{font-family:sans-serif}"
            "table{border-collapse:collapse;width:100%}td,th{border:1px solid #444;padding:4px}</style></head><body>"
            f"<h2>Счёт на оплату {html.escape(inv.number)}</h2><p>Плательщик: {party}</p>"
            f"<p>Выставлен: {inv.issued_on:%d.%m.%Y}, оплатить до: {inv.due_on:%d.%m.%Y}</p>"
            "<table><tr><th>Наименование</th><th>Кол-во</th><th>Цена</th><th>Скидка</th><th>Сумма</th></tr>"
            f"{rows}</table><p><b>Итого: {s(inv.total)} KGS</b></p></body></html>"
        )
        from weasyprint import HTML

        resp = HttpResponse(HTML(string=doc).write_pdf(), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{inv.number}.pdf"'
        return resp


# ------------------------------------------------------------------- платежи
class PaymentsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.payments.view", "finance.payments.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _payment_qs().filter(pk__in=access.payments_for(request.user).values("pk"))
        qs = _filter(
            request,
            qs,
            {
                "status": "status",
                "account": "account_id",
                "payer": "payer_id",
                "direction": "direction",
                "date_from": "paid_at__date__gte",
                "date_to": "paid_at__date__lte",
            },
        )
        return _paged(request, qs.order_by("-paid_at", "id"), payment_payload)

    @extend_schema(request=sz.PaymentCreateSerializer, responses={201: dict})
    def post(self, request):
        def handler():
            p = services.create_payment(request.user, _body(sz.PaymentCreateSerializer, request))
            return Response(payment_payload(_payment_qs().get(pk=p.pk), True), status=201)

        return run_idempotent(request, "payments-list", handler, required=True)


def _payment_response(p):
    return Response(payment_payload(_payment_qs().get(pk=p.pk), True))


class PaymentDetailView(APIView):
    def get_permissions(self):
        return _perm(self.request, "finance.payments.view", "finance.payments.update")

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        p = access.get_or_404(_payment_qs().filter(pk__in=access.payments_for(request.user).values("pk")), pk)
        return Response(payment_payload(p, True))

    @extend_schema(request=sz.PaymentPatchSerializer, responses={200: dict})
    def patch(self, request, pk):
        return _payment_response(
            services.update_payment(request.user, pk, _body(sz.PaymentPatchSerializer, request))
        )


class PaymentPostView(APIView):
    permission_classes = [HasScopedPerm("finance.payments.approve")]

    @extend_schema(request=sz.PaymentPostSerializer, responses={200: dict})
    def post(self, request, pk):
        d = _body(sz.PaymentPostSerializer, request)
        allocations = [dict(a) for a in d.get("allocations", [])] or None
        return _payment_response(services.post_payment(request.user, pk, allocations, d.get("category_id")))


class PaymentCancelView(APIView):
    permission_classes = [HasScopedPerm("finance.payments.update")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        return _payment_response(services.cancel_payment(request.user, pk))


class PaymentAllocateView(APIView):
    permission_classes = [HasScopedPerm("finance.payments.update")]

    @extend_schema(request=sz.AllocateSerializer, responses={200: dict})
    def post(self, request, pk):
        d = _body(sz.AllocateSerializer, request)

        def handler():
            return _payment_response(
                services.allocate_payment(request.user, pk, [dict(a) for a in d["allocations"]])
            )

        return run_idempotent(request, f"payment-allocate-{pk}", handler, required=True)


class PaymentReverseView(APIView):
    permission_classes = [HasScopedPerm("finance.payments.approve")]

    @extend_schema(request=sz.ReasonSerializer, responses={200: dict})
    def post(self, request, pk):
        return _payment_response(
            services.reverse_payment(request.user, pk, _body(sz.ReasonSerializer, request)["reason"])
        )


# ------------------------------------------------------- оплаты студентов
class ChargeScheduleView(APIView):
    permission_classes = [HasScopedPerm("education.student_payments.create")]

    @extend_schema(request=sz.ScheduleSerializer, responses={201: dict})
    def post(self, request, pk):
        d = _body(sz.ScheduleSerializer, request)
        invoices = services.create_charge_schedule(request.user, pk, d["installments"], d["first_due_on"])
        return Response([invoice_payload(i) for i in invoices], status=201)


class StudentBalanceView(APIView):
    permission_classes = [HasScopedPerm("education.student_payments.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        student, invoices, totals = services.student_balance(request.user, pk)
        return Response(
            {
                "student_id": student.pk,
                "currency": "KGS",
                "charged": s(totals["charged"]),
                "paid": s(totals["paid"]),
                "debt": s(totals["debt"]),
                "overdue_debt": s(totals["overdue_debt"]),
                "refunded": s(totals["refunded"]),
                "invoices": [invoice_payload(i) for i in invoices],
            }
        )


# ------------------------------------------------------- возвраты и скидки (EDU-19, EDU-18)
from . import edu_services  # noqa: E402


def refund_payload(r):
    return {
        "id": r.pk,
        "enrollment_id": r.enrollment_id,
        "payment_id": r.payment_id,
        "company_id": r.company_id,
        "branch_id": r.branch_id,
        "reason": r.reason,
        "calculated_amount": s(r.calculated_amount),
        "amount": s(r.amount),
        "currency": "KGS",
        "status": r.status,
        "payout_payment_id": r.payout_payment_id,
        "decided_at": r.decided_at,
        "paid_at": r.paid_at,
        "created_at": r.created_at,
    }


def discount_payload(d):
    return {
        "id": d.pk,
        "enrollment_id": d.enrollment_id,
        "branch_id": d.branch_id,
        "kind": d.kind,
        "value": s(d.value),
        "amount": s(d.amount),
        "percent": s(d.percent),
        "reason": d.reason,
        "valid_from": d.valid_from,
        "valid_to": d.valid_to,
        "status": d.status,
        "auto_approved": d.auto_approved,
        "applied_amount": s(d.applied_amount),
        "decided_at": d.decided_at,
        "created_at": d.created_at,
    }


class RefundsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.refunds.view", "education.refunds.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _filter(
            request,
            access.refunds_for(request.user),
            {
                "status": "status",
                "enrollment": "enrollment_id",
                "payment": "payment_id",
                "branch": "branch_id",
            },
        )
        return _paged(request, qs.order_by("-created_at", "id"), refund_payload)

    @extend_schema(request=sz.RefundCreateSerializer, responses={201: dict})
    def post(self, request):
        def handler():
            refund = edu_services.create_refund(request.user, _body(sz.RefundCreateSerializer, request))
            return Response(refund_payload(refund), status=201)

        return run_idempotent(request, "refunds-list", handler, required=True)


class RefundDetailView(APIView):
    permission_classes = [HasScopedPerm("education.refunds.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(refund_payload(access.get_or_404(access.refunds_for(request.user), pk)))


class RefundSubmitView(APIView):
    permission_classes = [HasScopedPerm("education.refunds.create")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        return Response(refund_payload(edu_services.submit_refund(request.user, pk)))


class RefundPayView(APIView):
    permission_classes = [HasScopedPerm("education.refunds.update")]

    @extend_schema(request=sz.RefundPaySerializer, responses={200: dict})
    def post(self, request, pk):
        d = _body(sz.RefundPaySerializer, request)

        def handler():
            return Response(refund_payload(edu_services.pay_refund(request.user, pk, dict(d))))

        return run_idempotent(request, f"refund-pay-{pk}", handler, required=True)


class DiscountsView(APIView):
    def get_permissions(self):
        return _perm(self.request, "education.discounts.view", "education.discounts.create")

    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = _filter(
            request,
            access.discounts_for(request.user),
            {"status": "status", "enrollment": "enrollment_id", "branch": "branch_id"},
        )
        return _paged(request, qs.order_by("-created_at", "id"), discount_payload)

    @extend_schema(request=sz.DiscountCreateSerializer, responses={201: dict})
    def post(self, request):
        def handler():
            d = edu_services.create_discount(request.user, _body(sz.DiscountCreateSerializer, request))
            return Response(discount_payload(d), status=201)

        return run_idempotent(request, "discounts-list", handler, required=True)


class DiscountDetailView(APIView):
    permission_classes = [HasScopedPerm("education.discounts.view")]

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return Response(discount_payload(access.get_or_404(access.discounts_for(request.user), pk)))


class DiscountCancelView(APIView):
    permission_classes = [HasScopedPerm("education.discounts.create")]

    @extend_schema(request=None, responses={200: dict})
    def post(self, request, pk):
        return Response(discount_payload(edu_services.cancel_discount(request.user, pk)))
