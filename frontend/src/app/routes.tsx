import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth, RequirePermission } from "./guards";
import { NotFoundPage } from "./ErrorPages";
import { PageLoader } from "@/components/ui/misc";
import { LoginPage } from "@/features/auth/LoginPage";
import { SetPasswordPage } from "@/features/auth/SetPasswordPage";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";

const DashboardPage = lazy(() => import("@/features/dashboard/DashboardPage"));
const TasksAllPage = lazy(() => import("@/features/tasks/TasksAllPage"));
const MyTasksPage = lazy(() => import("@/features/tasks/MyTasksPage"));
const KanbanPage = lazy(() => import("@/features/tasks/KanbanPage"));
const TaskDetailPage = lazy(() => import("@/features/tasks/TaskDetailPage"));
const DepartmentsPage = lazy(() => import("@/features/departments/DepartmentsPage"));
const DepartmentDetailPage = lazy(() => import("@/features/departments/DepartmentDetailPage"));
const EmployeesPage = lazy(() => import("@/features/employees/EmployeesPage"));
const EmployeeDetailPage = lazy(() => import("@/features/employees/EmployeeDetailPage"));
const DocumentsPage = lazy(() => import("@/features/documents/DocumentsPage"));
const CategoriesPage = lazy(() => import("@/features/documents/CategoriesPage"));
const DocumentDetailPage = lazy(() => import("@/features/documents/DocumentDetailPage"));
const CalendarPage = lazy(() => import("@/features/calendar/CalendarPage"));
const ReportsPage = lazy(() => import("@/features/reports/ReportsPage"));
const NotificationsPage = lazy(() => import("@/features/notifications/NotificationsPage"));
const AuditPage = lazy(() => import("@/features/audit/AuditPage"));
const SettingsPage = lazy(() => import("@/features/settings/SettingsPage"));
const MySchedulePage = lazy(() => import("@/features/workforce/MySchedulePage"));
const MySwapsPage = lazy(() => import("@/features/workforce/SwapsPage").then((m) => ({ default: m.MySwapsPage })));
const SwapApprovalsPage = lazy(() => import("@/features/workforce/SwapsPage"));
const CheckinPage = lazy(() => import("@/features/workforce/CheckinPage"));
const CompaniesPage = lazy(() => import("@/features/workforce/CompaniesPage"));
const BranchesPage = lazy(() => import("@/features/workforce/BranchesPage"));
const ShiftsPage = lazy(() => import("@/features/workforce/ShiftsPage"));
const TimesheetPage = lazy(() => import("@/features/workforce/TimesheetPage"));
const SchedulesPage = lazy(() => import("@/features/workforce/SchedulesPage"));
const KioskPage = lazy(() => import("@/features/workforce/KioskPage"));
const CheckpointsPage = lazy(() => import("@/features/workforce/CheckpointsPage"));
const OvertimePage = lazy(() => import("@/features/workforce/OvertimePage"));
const MyAbsencesPage = lazy(() => import("@/features/workforce/MyAbsencesPage"));
const InvoicesPage = lazy(() => import("@/features/finance/InvoicesPage"));
const StudentPaymentsPage = lazy(() => import("@/features/finance/StudentPaymentsPage"));
const StudentsPage = lazy(() => import("@/features/education/StudentsPage"));
const StudentDetailPage = lazy(() => import("@/features/education/StudentDetailPage"));
const CoursesPage = lazy(() => import("@/features/education/CoursesPage"));
const GroupsPage = lazy(() => import("@/features/education/GroupsPage"));
const GroupDetailPage = lazy(() => import("@/features/education/GroupDetailPage"));
const GroupGradesPage = lazy(() => import("@/features/lessons/GroupGradesPage"));
const LessonsPage = lazy(() => import("@/features/lessons/LessonsPage"));
const LessonDetailPage = lazy(() => import("@/features/lessons/LessonDetailPage"));
const AbsencesPage = lazy(() => import("@/features/workforce/AbsencesPage"));
const ApprovalsPage = lazy(() => import("@/features/approvals/ApprovalsPage"));
const ApprovalDetailPage = lazy(() => import("@/features/approvals/ApprovalDetailPage"));

const OffboardingPage = lazy(() => import("@/features/hr/RunsPage").then((m) => ({ default: m.OffboardingPage })));
const OffboardingRunPage = lazy(() => import("@/features/hr/RunDetailPage").then((m) => ({ default: m.OffboardingRunPage })));
const OnboardingPage = lazy(() => import("@/features/hr/RunsPage").then((m) => ({ default: m.OnboardingPage })));
const OnboardingRunPage = lazy(() => import("@/features/hr/RunDetailPage").then((m) => ({ default: m.OnboardingRunPage })));
const PositionsPage = lazy(() => import("@/features/hr/PositionsPage"));
const TemplatesPage = lazy(() => import("@/features/hr/TemplatesPage"));

export function AppRoutes() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/set-password" element={<SetPasswordPage />} />
        <Route path="/kiosk" element={<KioskPage />} />
        <Route element={<RequireAuth />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/tasks" element={<Navigate to="/tasks/all" replace />} />
          <Route path="/tasks/all" element={<TasksAllPage />} />
          <Route path="/tasks/my-tasks" element={<MyTasksPage />} />
          <Route path="/tasks/kanban" element={<KanbanPage />} />
          <Route path="/tasks/task/:id" element={<TaskDetailPage />} />
          <Route path="/departments" element={<DepartmentsPage />} />
          <Route path="/departments/department/:id" element={<DepartmentDetailPage />} />
          <Route path="/employees" element={<RequirePermission perm="users.view"><EmployeesPage /></RequirePermission>} />
          <Route path="/education" element={<Navigate to="/education/students" replace />} />
          <Route path="/education/students" element={<RequirePermission perm="education.students.view" scoped><StudentsPage /></RequirePermission>} />
          <Route path="/education/students/student/:id" element={<RequirePermission perm="education.students.view" scoped><StudentDetailPage /></RequirePermission>} />
          <Route path="/finance" element={<Navigate to="/finance/invoices" replace />} />
          <Route path="/finance/invoices" element={<RequirePermission perm="finance.invoices.view" scoped><InvoicesPage /></RequirePermission>} />
          <Route path="/finance/students/:id" element={<RequirePermission perm="education.student_payments.view" scoped><StudentPaymentsPage /></RequirePermission>} />
          <Route path="/education/courses" element={<RequirePermission perm="education.courses.view" scoped><CoursesPage /></RequirePermission>} />
          <Route path="/education/groups" element={<RequirePermission perm="education.groups.view" scoped><GroupsPage /></RequirePermission>} />
          <Route path="/education/groups/group/:id" element={<RequirePermission perm="education.groups.view" scoped><GroupDetailPage /></RequirePermission>} />
          <Route path="/education/groups/group/:id/grades" element={<RequirePermission perm="education.grades.view" scoped><GroupGradesPage /></RequirePermission>} />
          <Route path="/education/lessons" element={<RequirePermission perm="education.lessons.view" scoped><LessonsPage /></RequirePermission>} />
          <Route path="/education/lessons/lesson/:id" element={<RequirePermission perm="education.lessons.view" scoped><LessonDetailPage /></RequirePermission>} />
          <Route path="/employees/employee/:id" element={<EmployeeDetailPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/documents/categories" element={<CategoriesPage />} />
          <Route path="/documents/document/:id" element={<DocumentDetailPage />} />
          <Route path="/calendar" element={<CalendarPage />} />
          <Route path="/reports" element={<RequirePermission perm="reports.view"><ReportsPage /></RequirePermission>} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/audit" element={<RequirePermission perm="audit.view"><AuditPage /></RequirePermission>} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/me/schedule" element={<MySchedulePage />} />
          <Route path="/me/swaps" element={<MySwapsPage />} />
          <Route path="/me/absences" element={<MyAbsencesPage />} />
          <Route path="/checkin" element={<CheckinPage />} />
          <Route path="/staff/companies" element={<RequirePermission perm="companies.manage"><CompaniesPage /></RequirePermission>} />
          <Route path="/staff/branches" element={<RequirePermission perm="companies.manage"><BranchesPage /></RequirePermission>} />
          <Route path="/work/shifts" element={<ShiftsPage />} />
          <Route path="/work/timesheet" element={<TimesheetPage />} />
          <Route path="/work/schedules" element={<RequirePermission perm="schedules.manage"><SchedulesPage /></RequirePermission>} />
          <Route path="/work/checkpoints" element={<RequirePermission perm="checkpoints.manage"><CheckpointsPage /></RequirePermission>} />
          <Route path="/work/overtime" element={<OvertimePage />} />
          <Route path="/work/swaps" element={<RequirePermission perm="overtime.approve"><SwapApprovalsPage /></RequirePermission>} />
          <Route path="/work/absences" element={<RequirePermission perm="absences.approve"><AbsencesPage /></RequirePermission>} />
          <Route path="/approvals" element={<RequirePermission perm="management.approvals.view"><ApprovalsPage /></RequirePermission>} />
          <Route path="/approvals/:id" element={<RequirePermission perm="management.approvals.view"><ApprovalDetailPage /></RequirePermission>} />
          <Route path="/hr/positions" element={<RequirePermission perm="hr.positions.view"><PositionsPage /></RequirePermission>} />
          <Route path="/hr/templates" element={<RequirePermission perm="hr.onboarding.create"><TemplatesPage /></RequirePermission>} />
          <Route path="/hr/onboarding" element={<RequirePermission perm="hr.onboarding.view"><OnboardingPage /></RequirePermission>} />
          <Route path="/hr/onboarding/:id" element={<RequirePermission perm="hr.onboarding.view"><OnboardingRunPage /></RequirePermission>} />
          <Route path="/hr/offboarding" element={<RequirePermission perm="hr.offboarding.view"><OffboardingPage /></RequirePermission>} />
          <Route path="/hr/offboarding/:id" element={<RequirePermission perm="hr.offboarding.view"><OffboardingRunPage /></RequirePermission>} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
