from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts import auth_views
from apps.accounts import views as acc
from apps.audit.views import AuditView
from apps.calendar_events import views as cal
from apps.common.views import HealthView
from apps.employees import views as emp
from apps.notifications import views as notif
from apps.organizations import views as org
from apps.reports import views as rep
from apps.reports.search import SearchView

handler404 = "apps.common.views.not_found_view"
handler500 = "apps.common.views.server_error_view"

api = [
    path("auth/login/", auth_views.LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", auth_views.RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", auth_views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", auth_views.MeView.as_view(), name="auth-me"),
    path("auth/change-password/", auth_views.ChangePasswordView.as_view(), name="auth-change-password"),
    path("auth/password-reset/", auth_views.PasswordResetView.as_view(), name="auth-password-reset"),
    path(
        "auth/password-reset/confirm/",
        auth_views.PasswordLinkConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path("auth/ws-ticket/", auth_views.WsTicketView.as_view(), name="auth-ws-ticket"),
    path("organization/", org.OrganizationView.as_view(), name="organization"),
    path("organization/holidays/", org.HolidaysView.as_view(), name="organization-holidays"),
    path("roles/", acc.RolesView.as_view(), name="roles"),
    path("roles/<str:code>/permissions/", acc.RolePermissionsView.as_view(), name="role-permissions"),
    path("departments/", org.DepartmentsView.as_view(), name="departments"),
    path("departments/<uuid:pk>/", org.DepartmentDetailView.as_view(), name="department-detail"),
    path("users/", acc.UsersView.as_view(), name="users"),
    path("users/lookup/", acc.UserLookupView.as_view(), name="users-lookup"),
    path("users/<uuid:pk>/", acc.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:pk>/set-active/", acc.UserSetActiveView.as_view(), name="user-set-active"),
    path("users/<uuid:pk>/reset-password/", acc.UserResetPasswordView.as_view(), name="user-reset-password"),
    path("users/<uuid:pk>/invite/", acc.UserInviteView.as_view(), name="user-invite"),
    path("users/<uuid:pk>/access/", acc.UserAccessView.as_view(), name="user-access"),
    path("users/<uuid:pk>/assignments/", acc.UserAssignmentsView.as_view(), name="user-assignments"),
    path(
        "users/<uuid:pk>/assignments/<uuid:assignment_id>/",
        acc.UserAssignmentDetailView.as_view(),
        name="user-assignment",
    ),
    path("users/<uuid:pk>/stats/", emp.UserStatsView.as_view(), name="user-stats"),
    path("users/<uuid:pk>/activity/", emp.UserActivityView.as_view(), name="user-activity"),
    path("users/<uuid:pk>/avatar/", emp.AvatarView.as_view(), name="user-avatar"),
    path("calendar/events/", cal.CalendarEventsView.as_view(), name="calendar-events"),
    path("calendar/events/<uuid:pk>/", cal.CalendarEventDetailView.as_view(), name="calendar-event"),
    path("notifications/", notif.NotificationsView.as_view(), name="notifications"),
    path("notifications/read/", notif.NotificationsReadView.as_view(), name="notifications-read"),
    path("dashboard/", rep.DashboardView.as_view(), name="dashboard"),
    path("reports/overview/", rep.OverviewView.as_view(), name="report-overview"),
    path("reports/departments/", rep.DepartmentsReportView.as_view(), name="report-departments"),
    path("reports/employees/", rep.EmployeesReportView.as_view(), name="report-employees"),
    path("reports/<str:report>/export/", rep.ExportView.as_view(), name="report-export"),
    path("audit/", AuditView.as_view(), name="audit"),
    path("search/", SearchView.as_view(), name="search"),
    path("health/", HealthView.as_view(), name="health"),
    path("", include("apps.directory.urls")),
    path("", include("apps.education.urls")),
    path("", include("apps.legal.urls")),
    path("", include("apps.crm.urls")),
    path("", include("apps.employees.hr_urls")),
    path("", include("apps.tasks.urls")),
    path("", include("apps.documents.urls")),
    path("", include("apps.timekeeping.urls")),
    path("", include("apps.workflow.urls")),
    path("", include("apps.finance.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/v1/", include(api)),
]
