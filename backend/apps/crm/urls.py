from django.urls import path

from . import views as v

urlpatterns = [
    path("pipelines/", v.PipelinesView.as_view(), name="pipelines"),
    path("pipelines/<uuid:pk>/", v.PipelineDetailView.as_view(), name="pipeline-detail"),
    path("leads/", v.LeadsView.as_view(), name="leads"),
    path("leads/<uuid:pk>/", v.LeadDetailView.as_view(), name="lead-detail"),
    path("leads/<uuid:pk>/convert/", v.LeadConvertView.as_view(), name="lead-convert"),
    path("customers/", v.CustomersView.as_view(), name="customers"),
    path("customers/<uuid:pk>/", v.CustomerDetailView.as_view(), name="customer-detail"),
    path("customer-contacts/", v.ContactsView.as_view(), name="customer-contacts"),
    path("customer-contacts/<uuid:pk>/", v.ContactDetailView.as_view(), name="customer-contact-detail"),
    path("deals/", v.DealsView.as_view(), name="deals"),
    path("deals/<uuid:pk>/", v.DealDetailView.as_view(), name="deal-detail"),
    path("deals/<uuid:pk>/move/", v.DealMoveView.as_view(), name="deal-move"),
    path("deals/<uuid:pk>/win/", v.DealWinView.as_view(), name="deal-win"),
    path("deals/<uuid:pk>/lose/", v.DealLoseView.as_view(), name="deal-lose"),
]
