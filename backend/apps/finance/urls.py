from django.urls import path

from . import views as v

urlpatterns = [
    path("fin-accounts/", v.AccountsView.as_view(), name="fin-accounts"),
    path("fin-accounts/<uuid:pk>/", v.AccountDetailView.as_view(), name="fin-account-detail"),
    path("fin-categories/", v.CategoriesView.as_view(), name="fin-categories"),
    path("fin-categories/<uuid:pk>/", v.CategoryDetailView.as_view(), name="fin-category-detail"),
    path("transactions/", v.TransactionsView.as_view(), name="transactions"),
    path("transactions/transfer/", v.TransferView.as_view(), name="transaction-transfer"),
    path("transactions/<uuid:pk>/", v.TransactionDetailView.as_view(), name="transaction-detail"),
    path("transactions/<uuid:pk>/post/", v.TransactionPostView.as_view(), name="transaction-post"),
    path("transactions/<uuid:pk>/reverse/", v.TransactionReverseView.as_view(), name="transaction-reverse"),
    path("invoices/", v.InvoicesView.as_view(), name="invoices"),
    path("invoices/<uuid:pk>/", v.InvoiceDetailView.as_view(), name="invoice-detail"),
    path("invoices/<uuid:pk>/issue/", v.InvoiceIssueView.as_view(), name="invoice-issue"),
    path("invoices/<uuid:pk>/void/", v.InvoiceVoidView.as_view(), name="invoice-void"),
    path("invoices/<uuid:pk>/pdf/", v.InvoicePdfView.as_view(), name="invoice-pdf"),
    path("payments/", v.PaymentsView.as_view(), name="payments"),
    path("payments/<uuid:pk>/", v.PaymentDetailView.as_view(), name="payment-detail"),
    path("payments/<uuid:pk>/post/", v.PaymentPostView.as_view(), name="payment-post"),
    path("payments/<uuid:pk>/cancel/", v.PaymentCancelView.as_view(), name="payment-cancel"),
    path("payments/<uuid:pk>/allocate/", v.PaymentAllocateView.as_view(), name="payment-allocate"),
    path("payments/<uuid:pk>/reverse/", v.PaymentReverseView.as_view(), name="payment-reverse"),
    path("enrollments/<uuid:pk>/charge-schedule/", v.ChargeScheduleView.as_view(), name="charge-schedule"),
    path("students/<uuid:pk>/balance/", v.StudentBalanceView.as_view(), name="student-balance"),
]
