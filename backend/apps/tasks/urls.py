from django.urls import path

from . import views

urlpatterns = [
    path("tasks/", views.TasksView.as_view(), name="tasks-list"),
    path("tasks/board/", views.TaskBoardView.as_view(), name="tasks-board"),
    path("tasks/<uuid:pk>/", views.TaskDetailView.as_view(), name="task-detail"),
    path("tasks/<uuid:pk>/assign/", views.TaskAssignView.as_view(), name="task-assign"),
    path("tasks/<uuid:pk>/transition/", views.TaskTransitionView.as_view(), name="task-transition"),
    path("tasks/<uuid:pk>/comments/", views.TaskCommentsView.as_view(), name="task-comments"),
    path(
        "tasks/<uuid:pk>/comments/<uuid:comment_id>/",
        views.TaskCommentDetailView.as_view(),
        name="task-comment",
    ),
    path("tasks/<uuid:pk>/history/", views.TaskHistoryView.as_view(), name="task-history"),
    path("tasks/<uuid:pk>/attachments/", views.TaskAttachmentsView.as_view(), name="task-attachments"),
    path(
        "tasks/<uuid:pk>/attachments/<uuid:attachment_id>/download/",
        views.TaskAttachmentDownloadView.as_view(),
        name="task-attachment-download",
    ),
    path(
        "tasks/<uuid:pk>/attachments/<uuid:attachment_id>/",
        views.TaskAttachmentDetailView.as_view(),
        name="task-attachment",
    ),
    path("tasks/<uuid:pk>/watchers/", views.TaskWatchersView.as_view(), name="task-watchers"),
    path(
        "tasks/<uuid:pk>/watchers/<uuid:user_id>/", views.TaskWatcherDetailView.as_view(), name="task-watcher"
    ),
    path("tasks/<uuid:pk>/documents/", views.TaskDocumentsView.as_view(), name="task-documents"),
    path(
        "tasks/<uuid:pk>/documents/<uuid:document_id>/",
        views.TaskDocumentDetailView.as_view(),
        name="task-document",
    ),
]
