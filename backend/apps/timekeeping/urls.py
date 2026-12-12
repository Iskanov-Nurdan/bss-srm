from django.urls import path

from apps.organizations import views as org

from . import absence_views as av
from . import views as v
from .models import PeriodStatus

urlpatterns = [
    path("companies/", org.CompaniesView.as_view(), name="companies"),
    path("companies/<uuid:pk>/", org.CompanyDetailView.as_view(), name="company-detail"),
    path("branches/", org.BranchesView.as_view(), name="branches"),
    path("branches/<uuid:pk>/", org.BranchDetailView.as_view(), name="branch-detail"),
    path("checkpoints/", v.CheckpointsView.as_view(), name="checkpoints"),
    path("checkpoints/<uuid:pk>/", v.CheckpointDetailView.as_view(), name="checkpoint-detail"),
    path("checkpoints/<uuid:pk>/rotate-secret/", v.CheckpointRotateView.as_view(), name="checkpoint-rotate"),
    path("checkpoints/<uuid:pk>/kiosks/", v.CheckpointKiosksView.as_view(), name="checkpoint-kiosks"),
    path(
        "checkpoints/<uuid:pk>/kiosks/<uuid:kiosk_id>/",
        v.CheckpointKioskDetailView.as_view(),
        name="checkpoint-kiosk",
    ),
    path("kiosk/qr/", v.KioskQrView.as_view(), name="kiosk-qr"),
    path("schedules/", v.SchedulesView.as_view(), name="schedules"),
    path("schedules/<uuid:pk>/", v.ScheduleDetailView.as_view(), name="schedule-detail"),
    path("schedule-assignments/", v.AssignmentsView.as_view(), name="schedule-assignments"),
    path("schedule-assignments/<uuid:pk>/", v.AssignmentDetailView.as_view(), name="schedule-assignment"),
    path("shifts/", v.ShiftsView.as_view(), name="shifts"),
    path("shifts/generate/", v.ShiftGenerateView.as_view(), name="shifts-generate"),
    path("shifts/export/", v.ShiftExportView.as_view(), name="shifts-export"),
    path("shifts/import/", v.ShiftImportView.as_view(), name="shifts-import"),
    path("shifts/import/template/", v.ShiftImportTemplateView.as_view(), name="shifts-import-template"),
    path("shifts/<uuid:pk>/", v.ShiftDetailView.as_view(), name="shift-detail"),
    path("shifts/<uuid:pk>/cancel/", v.ShiftCancelView.as_view(), name="shift-cancel"),
    path("attendance/scan/", v.ScanView.as_view(), name="attendance-scan"),
    path("attendance/today/", v.TodayView.as_view(), name="attendance-today"),
    path("attendance/manual/", v.ManualMarkView.as_view(), name="attendance-manual"),
    path("attendance/marks/", v.MarksView.as_view(), name="attendance-marks"),
    path("timesheet/", v.TimesheetView.as_view(), name="timesheet"),
    path("timesheet/export/", v.TimesheetExportView.as_view(), name="timesheet-export"),
    path("timesheet/recompute/", v.RecomputeView.as_view(), name="timesheet-recompute"),
    path("timesheet/periods/", v.PeriodsView.as_view(), name="timesheet-periods"),
    path(
        "timesheet/periods/<str:month>/close/",
        v.PeriodActionView.as_view(status=PeriodStatus.CLOSED),
        name="timesheet-period-close",
    ),
    path(
        "timesheet/periods/<str:month>/reopen/",
        v.PeriodActionView.as_view(status=PeriodStatus.OPEN),
        name="timesheet-period-reopen",
    ),
    path("timesheet/<uuid:user_id>/<str:day>/", v.TimesheetDayView.as_view(), name="timesheet-day"),
    path("overtime/", v.OvertimeListView.as_view(), name="overtime"),
    path("overtime/<uuid:pk>/decide/", v.OvertimeDecideView.as_view(), name="overtime-decide"),
    path("overtime/<uuid:pk>/cancel/", v.OvertimeCancelView.as_view(), name="overtime-cancel"),
    path("shift-swaps/", v.SwapsView.as_view(), name="shift-swaps"),
    path("shift-swaps/<uuid:pk>/respond/", v.SwapRespondView.as_view(), name="shift-swap-respond"),
    path("shift-swaps/<uuid:pk>/decide/", v.SwapDecideView.as_view(), name="shift-swap-decide"),
    path("shift-swaps/<uuid:pk>/cancel/", v.SwapCancelView.as_view(), name="shift-swap-cancel"),
    path("absences/", av.AbsencesView.as_view(), name="absences"),
    path("absences/balance/", av.MyBalanceView.as_view(), name="absence-balance"),
    path("absences/balances/", av.BalancesView.as_view(), name="absence-balances"),
    path(
        "absences/balances/<uuid:user_id>/<int:year>/",
        av.BalanceDetailView.as_view(),
        name="absence-balance-detail",
    ),
    path("absences/<uuid:pk>/decide/", av.AbsenceDecideView.as_view(), name="absence-decide"),
    path("absences/<uuid:pk>/cancel/", av.AbsenceCancelView.as_view(), name="absence-cancel"),
]
