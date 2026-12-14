from django.urls import path

from . import hr_views as v

urlpatterns = [
    path("positions/", v.PositionsView.as_view(), name="hr-positions"),
    path("positions/<uuid:pk>/", v.PositionDetailView.as_view(), name="hr-position"),
    path("positions/<uuid:pk>/assign/", v.PositionAssignView.as_view(), name="hr-position-assign"),
    path("positions/<uuid:pk>/unassign/", v.PositionUnassignView.as_view(), name="hr-position-unassign"),
    path("checklist-templates/", v.TemplatesView.as_view(), name="hr-templates"),
    path("checklist-templates/<uuid:pk>/", v.TemplateDetailView.as_view(), name="hr-template"),
    path("checklist-runs/", v.RunsView.as_view(), name="hr-runs"),
    path("checklist-runs/<uuid:pk>/", v.RunDetailView.as_view(), name="hr-run"),
    path("checklist-runs/<uuid:pk>/complete/", v.RunCompleteView.as_view(), name="hr-run-complete"),
    path("checklist-runs/<uuid:pk>/cancel/", v.RunCancelView.as_view(), name="hr-run-cancel"),
    path("checklist-runs/<uuid:pk>/revoke-access/", v.RunRevokeAccessView.as_view(), name="hr-run-revoke"),
    path(
        "checklist-runs/<uuid:pk>/items/<uuid:item_id>/complete/",
        v.RunItemCompleteView.as_view(),
        name="hr-run-item-complete",
    ),
]
