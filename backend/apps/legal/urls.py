from django.urls import path

from . import views as v

urlpatterns = [
    path("counterparties/", v.CounterpartiesView.as_view(), name="counterparties"),
    path("counterparties/<uuid:pk>/", v.CounterpartyDetailView.as_view(), name="counterparty-detail"),
    path("counterparties/<uuid:pk>/merge/", v.CounterpartyMergeView.as_view(), name="counterparty-merge"),
]
