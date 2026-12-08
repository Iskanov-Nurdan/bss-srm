from django.urls import path

from . import views

urlpatterns = [
    path("document-categories/", views.CategoriesView.as_view(), name="categories"),
    path("document-categories/<uuid:pk>/", views.CategoryDetailView.as_view(), name="category-detail"),
    path("document-categories/<uuid:pk>/access/", views.CategoryAccessView.as_view(), name="category-access"),
    path("documents/", views.DocumentsView.as_view(), name="documents-list"),
    path("documents/upload/", views.DocumentUploadView.as_view(), name="documents-upload"),
    path("documents/<uuid:pk>/", views.DocumentDetailView.as_view(), name="document-detail"),
    path("documents/<uuid:pk>/versions/", views.DocumentVersionsView.as_view(), name="document-versions"),
    path("documents/<uuid:pk>/download/", views.DocumentDownloadView.as_view(), name="document-download"),
    path("documents/<uuid:pk>/access/", views.DocumentAccessView.as_view(), name="document-access"),
    path("documents/<uuid:pk>/archive/", views.DocumentArchiveView.as_view(), name="document-archive"),
]
