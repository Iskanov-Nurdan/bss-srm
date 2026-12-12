from django.urls import path

from . import views as v

urlpatterns = [
    path("approvals/", v.ApprovalsView.as_view(), name="approvals"),
    path("approvals/<uuid:step_id>/", v.ApprovalDetailView.as_view(), name="approval-detail"),
    path("approvals/<uuid:step_id>/decide/", v.ApprovalDecideView.as_view(), name="approval-decide"),
]
