from django.urls import path

from . import views as v

urlpatterns = [
    path("persons/", v.PersonsView.as_view(), name="persons"),
    path("persons/lookup/", v.PersonLookupView.as_view(), name="persons-lookup"),
    path("persons/<uuid:pk>/", v.PersonDetailView.as_view(), name="person-detail"),
    path("persons/<uuid:pk>/merge/", v.PersonMergeView.as_view(), name="person-merge"),
]
