/**
 * Типы API строго по docs/api-contract.md.
 * Даты — ISO-строки (UTC, Z), даты без времени — "YYYY-MM-DD".
 */

export type UUID = string;
export type ISODateTime = string;
export type ISODate = string;

// ---- §0.7 перечисления ----
export const ROLE_CODES = [
  "super_admin",
  "director",
  "deputy_director",
  "department_head",
  "employee",
  "observer",
  "education_manager",
  "operator",
] as const;
export type RoleCode = (typeof ROLE_CODES)[number];

export const TASK_STATUSES = [
  "new",
  "assigned",
  "in_progress",
  "on_review",
  "done",
  "paused",
  "rejected",
  "cancelled",
] as const;
export type TaskStatus = (typeof TASK_STATUSES)[number];

export const TASK_PRIORITIES = ["low", "medium", "high", "critical"] as const;
export type TaskPriority = (typeof TASK_PRIORITIES)[number];

export const TASK_ACTIONS = [
  "start",
  "submit",
  "complete",
  "approve",
  "return",
  "pause",
  "resume",
  "reject",
  "cancel",
  "reopen",
] as const;
export type TaskAction = (typeof TASK_ACTIONS)[number];

export type TaskHistoryEvent =
  | "created"
  | "updated"
  | "assigned"
  | "status_changed"
  | "deadline_changed"
  | "member_added"
  | "member_removed"
  | "attachment_added"
  | "attachment_removed"
  | "document_linked"
  | "document_unlinked"
  | "comment_deleted"
  | "overdue";

export type MemberRole = "co_assignee" | "watcher";

export const CONFIDENTIALITIES = ["internal", "department", "confidential"] as const;
export type Confidentiality = (typeof CONFIDENTIALITIES)[number];

export const ACCESS_LEVELS = ["view", "download", "edit", "manage"] as const;
export type AccessLevel = (typeof ACCESS_LEVELS)[number];

export const EVENT_TYPES = ["meeting", "event", "other"] as const;
export type EventType = (typeof EVENT_TYPES)[number];

export const EVENT_VISIBILITIES = ["participants", "department", "organization"] as const;
export type EventVisibility = (typeof EVENT_VISIBILITIES)[number];

export const NOTIFICATION_TYPES = [
  "task_assigned",
  "task_unassigned",
  "request_received",
  "task_deadline_changed",
  "task_comment",
  "task_deadline_soon",
  "task_overdue",
  "task_review_requested",
  "task_returned",
  "task_status_changed",
  "document_uploaded",
  "event_invited",
  "event_reminder",
  "shift_assigned",
  "shift_changed",
  "swap_requested",
  "swap_peer_accepted",
  "swap_decided",
  "overtime_requested",
  "approval_requested",
  "approval_decided",
  "approval_overdue",
  "approval_escalated",
  "overtime_decided",
  "attendance_missing",
  "absence_requested",
  "absence_decided",
  "absence_cancelled",
] as const;
export type NotificationType = (typeof NOTIFICATION_TYPES)[number];

export type ExportFormat = "xlsx" | "pdf" | "csv";

export const DEADLINE_BUCKETS = ["overdue", "today", "week", "later", "none"] as const;
export type DeadlineBucket = (typeof DEADLINE_BUCKETS)[number];

export const PERMISSION_CODES = [
  "org.manage",
  "users.view",
  "users.manage",
  "roles.manage",
  "departments.manage",
  "tasks.create",
  "tasks.manage",
  "documents.upload",
  "documents.manage_categories",
  "calendar.create_events",
  "calendar.org_events",
  "reports.view",
  "reports.export",
  "audit.view",
  "dashboard.org",
  "companies.manage",
  "checkpoints.manage",
  "schedules.manage",
  "timesheet.view",
  "timesheet.manage",
  "overtime.approve",
  "absences.approve",
  "management.approvals.view",
  "management.approvals.approve",
  "education.students.view",
  "education.students.create",
  "education.students.update",
  "education.students.archive",
  "education.courses.view",
  "education.courses.manage",
  "education.groups.view",
  "education.groups.manage",
  "education.enrollments.view",
  "education.enrollments.create",
  "education.enrollments.manage",
  "education.student_payments.view",
  "education.student_payments.create",
  "finance.accounts.view",
  "finance.invoices.view",
  "finance.payments.view",
  "finance.payments.create",
  "finance.payments.update",
  "finance.payments.approve",
  "education.teachers.view",
  "education.classrooms.view",
  "education.schedules.view",
  "education.schedules.create",
  "education.lessons.view",
  "education.lessons.create",
  "education.lessons.update",
  "education.lessons.archive",
  "education.attendance.view",
  "education.attendance.update",
  "education.grades.view",
  "education.grades.create",
  "education.grades.update",
  "hr.positions.view",
  "hr.positions.create",
  "hr.positions.update",
  "hr.positions.archive",
  "hr.onboarding.view",
  "hr.onboarding.create",
  "hr.onboarding.update",
  "hr.offboarding.view",
  "hr.offboarding.create",
  "hr.offboarding.update",
  "hr.offboarding.approve",
  "hr.onboarding.archive",
] as const;
export type PermissionCode = (typeof PERMISSION_CODES)[number];

export type TaskChange =
  | "created"
  | "updated"
  | "assigned"
  | "status_changed"
  | "deleted"
  | "comment"
  | "attachment"
  | "members"
  | "documents";

export const AUDIT_OBJECT_TYPES = [
  "user",
  "role",
  "department",
  "organization",
  "task",
  "document",
  "category",
  "report",
  "auth",
  "company",
  "branch",
  "checkpoint",
  "schedule",
  "shift",
  "attendance",
  "timesheet",
  "overtime",
  "swap",
  "absence",
] as const;
export type AuditObjectType = (typeof AUDIT_OBJECT_TYPES)[number];

export const AUDIT_ACTIONS = [
  "auth.login",
  "auth.login_failed",
  "auth.logout",
  "auth.password_changed",
  "auth.password_reset_by_admin",
  "user.created",
  "user.updated",
  "user.role_changed",
  "user.scope_changed",
  "user.deactivated",
  "user.activated",
  "role.permissions_changed",
  "department.created",
  "department.updated",
  "org.updated",
  "holidays.updated",
  "task.created",
  "task.updated",
  "task.assigned",
  "task.status_changed",
  "task.deleted",
  "task.attachment_downloaded",
  "document.created",
  "document.version_uploaded",
  "document.updated",
  "document.confidentiality_changed",
  "document.viewed",
  "document.downloaded",
  "document.access_changed",
  "document.archived",
  "document.unarchived",
  "document.deleted",
  "category.created",
  "category.updated",
  "category.access_changed",
  "report.exported",
  "company.created",
  "company.updated",
  "branch.created",
  "branch.updated",
  "checkpoint.created",
  "checkpoint.updated",
  "checkpoint.secret_rotated",
  "checkpoint.kiosk_added",
  "checkpoint.kiosk_revoked",
  "schedule.created",
  "schedule.updated",
  "schedule.assigned",
  "schedule.unassigned",
  "shift.created",
  "shift.updated",
  "shift.cancelled",
  "shift.generated",
  "shift.imported",
  "shift.exported",
  "attendance.manual_mark",
  "timesheet.adjusted",
  "timesheet.period_closed",
  "timesheet.period_reopened",
  "timesheet.exported",
  "overtime.decided",
  "swap.decided",
  "absence.created",
  "absence.decided",
  "absence.cancelled",
  "absence.balance_updated",
] as const;
export type AuditAction = (typeof AUDIT_ACTIONS)[number];

// ---- §0.2 ошибки ----
export type ApiErrorDetails = Record<string, string[] | string | number | undefined>;
export interface ApiErrorBody {
  error: { code: string; message: string; details: ApiErrorDetails };
}

// ---- §0.3 пагинация ----
export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

// ---- §0.8 общие объекты ----
export interface DepartmentShort {
  id: UUID;
  name: string;
  code: string;
}

export interface UserShort {
  id: UUID;
  full_name: string;
  email: string;
  avatar_url: string | null;
  position: string | null;
  department: DepartmentShort | null;
  is_active: boolean;
}

export interface TransitionOption {
  action: TaskAction;
  to_status: TaskStatus;
  requires_reason: boolean;
  accepts_quality_score: boolean;
}

export interface FileMeta {
  original_filename: string;
  mime_type: string;
  size: number;
  sha256: string;
}

// ---- §1 auth ----
export interface OrganizationBrief {
  id: UUID;
  name: string;
  timezone: string;
  working_days: number[];
  workday_start: string;
  workday_end: string;
}

export interface Me {
  id: UUID;
  email: string;
  first_name: string;
  last_name: string;
  middle_name: string | null;
  full_name: string;
  avatar_url: string | null;
  position: string | null;
  department: DepartmentShort | null;
  role: { code: RoleCode; name: string };
  permissions: PermissionCode[];
  /** Права только в части филиалов (§1.4): их учитывает useCanAnywhere. */
  scoped_permissions?: PermissionCode[];
  role_rank: number;
  managed_department_ids: UUID[];
  supervised_department_ids: UUID[];
  visible_department_ids: UUID[];
  email_notifications: boolean;
  must_change_password: boolean;
  organization: OrganizationBrief;
  phone?: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}
export interface LoginResponse {
  access: string;
  access_expires_at: ISODateTime;
  user: Me;
}
export interface RefreshResponse {
  access: string;
  access_expires_at: ISODateTime;
}
export interface MePatch {
  first_name?: string;
  last_name?: string;
  middle_name?: string | null;
  phone?: string | null;
  email_notifications?: boolean;
}
export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}
export interface PasswordResetRequest {
  email: string;
}
export interface PasswordResetConfirmRequest {
  uid: string;
  token: string;
  new_password: string;
}
export interface WsTicketResponse {
  ticket: string;
  expires_in: number;
}

// ---- §2 организация ----
export interface Organization extends OrganizationBrief {
  file_max_size_mb: number;
  avatar_max_size_mb: number;
  preview_max_size_mb: number;
  allowed_extensions: string[];
  previewable_mime_types: string[];
}
export interface OrganizationPatch {
  name?: string;
  timezone?: string;
  working_days?: number[];
  workday_start?: string;
  workday_end?: string;
}
export interface Holiday {
  id: UUID;
  date: ISODate;
  name: string;
}
export interface HolidaysPut {
  year: number;
  holidays: { date: ISODate; name: string }[];
}

// ---- §3 роли ----
export interface Role {
  code: RoleCode;
  name: string;
  description: string;
  rank: number;
  permissions: PermissionCode[];
}
export interface PermissionInfo {
  codename: PermissionCode;
  name: string;
  description: string;
}
export interface RolesResponse {
  roles: Role[];
  permissions: PermissionInfo[];
}

// ---- §4 отделы ----
export interface Department {
  id: UUID;
  name: string;
  code: string;
  is_active: boolean;
  head: UserShort | null;
  employees_count: number;
  active_tasks_count: number | null;
  overdue_tasks_count: number | null;
  created_at: ISODateTime;
  warnings?: string[];
}
export interface DepartmentDetail extends Department {
  members: UserShort[];
}
export interface DepartmentCreate {
  name: string;
  code: string;
  head_id: UUID | null;
}
export interface DepartmentPatch {
  name?: string;
  head_id?: UUID | null;
  is_active?: boolean;
}

// ---- §5 пользователи ----
export interface UserListItem extends UserShort {
  role: { code: RoleCode; name: string };
  manager: UserShort | null;
}
export interface UserDetail {
  id: UUID;
  email: string;
  first_name: string;
  last_name: string;
  middle_name: string | null;
  full_name: string;
  avatar_url: string | null;
  position: string | null;
  department: DepartmentShort | null;
  company: { id: UUID; name: string } | null;
  branch: { id: UUID; name: string } | null;
  manager: UserShort | null;
  role: { code: RoleCode; name: string; rank: number };
  supervised_departments: DepartmentShort[];
  is_active: boolean;
  /** Приглашение отправлено и пароль ещё не задан (§5.7a). */
  invite_pending: boolean;
  phone: string | null;
  hire_date: ISODate | null;
  email_notifications: boolean;
  last_login: ISODateTime | null;
  date_joined: ISODateTime;
  deactivated_at: ISODateTime | null;
  can_edit: boolean;
  can_manage_access: boolean;
  warnings?: string[];
  open_tasks_count?: number;
}
export interface UserCreate {
  email: string;
  company_id?: UUID | null;
  branch_id?: UUID | null;
  first_name: string;
  last_name: string;
  middle_name: string | null;
  position: string | null;
  department_id: UUID | null;
  manager_id: UUID | null;
  role: RoleCode;
  supervised_department_ids: UUID[];
  phone: string | null;
  hire_date: ISODate | null;
  /** Без пароля сотруднику уходит приглашение (§5.7a). */
  password?: string;
}
export interface UserPatch {
  company_id?: UUID | null;
  branch_id?: UUID | null;
  first_name?: string;
  last_name?: string;
  middle_name?: string | null;
  email?: string;
  position?: string | null;
  department_id?: UUID | null;
  manager_id?: UUID | null;
  phone?: string | null;
  hire_date?: ISODate | null;
}
export interface UserAccessPut {
  role: RoleCode;
  supervised_department_ids: UUID[];
}
export interface Period {
  date_from: ISODate;
  date_to: ISODate;
}
export interface UserStats {
  user: UserShort;
  period: Period;
  active_now: number;
  on_review_now: number;
  overdue_now: number;
  completed_count: number;
  completed_weighted: number;
  became_overdue: number;
  on_time_rate: number | null;
  avg_quality: number | null;
  avg_completion_hours: number | null;
  by_priority_completed: Record<TaskPriority, number>;
  trend: { date: ISODate; completed: number; became_overdue: number }[];
}

/** Единый формат old_value/new_value (6.13, 5.11, 11.1) */
export type HistoryValue =
  | string
  | null
  | { id: UUID; full_name: string }
  | { id: UUID; title: string }
  | Record<string, unknown>;

export interface UserActivityItem {
  id: UUID;
  event: TaskHistoryEvent;
  task: { id: UUID; number: number; title: string };
  old_value: HistoryValue;
  new_value: HistoryValue;
  reason: string;
  created_at: ISODateTime;
}

// ---- §6 задачи ----
export interface TaskListItem {
  id: UUID;
  number: number;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  department: DepartmentShort;
  assignee: UserShort | null;
  creator: UserShort;
  deadline: ISODateTime | null;
  is_overdue: boolean;
  deadline_bucket: DeadlineBucket;
  is_request: boolean;
  comments_count: number;
  attachments_count: number;
  co_assignees_count: number;
  complexity: number | null;
  completed_at: ISODateTime | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}
export interface LinkedDocument {
  id: UUID;
  title: string;
  category: { id: UUID; name: string } | null;
  confidentiality: Confidentiality;
}
export interface Attachment {
  id: UUID;
  original_filename: string;
  mime_type: string;
  size: number;
  can_preview: boolean;
  uploaded_by: UserShort;
  created_at: ISODateTime;
  can_delete: boolean;
}
export interface TaskPermissions {
  can_edit: boolean;
  can_edit_review_settings: boolean;
  can_assign: boolean;
  can_delete: boolean;
  can_comment: boolean;
  can_attach: boolean;
  can_manage_watchers: boolean;
  can_link_documents: boolean;
}
export interface TaskDetail extends TaskListItem {
  description: string;
  source_department: DepartmentShort | null;
  reviewer: UserShort | null;
  requires_review: boolean;
  co_assignees: UserShort[];
  watchers: UserShort[];
  quality_score: number | null;
  started_at: ISODateTime | null;
  submitted_at: ISODateTime | null;
  first_overdue_at: ISODateTime | null;
  status_before_pause: TaskStatus | null;
  linked_documents: LinkedDocument[];
  attachments: Attachment[];
  allowed_transitions: TransitionOption[];
  permissions: TaskPermissions;
}
export interface TaskBoardItem extends TaskListItem {
  allowed_transitions: TransitionOption[];
}
export interface TaskBoardColumn {
  status: TaskStatus;
  count: number;
  results: TaskBoardItem[];
}
export interface TaskBoard {
  columns: TaskBoardColumn[];
  done_since: ISODateTime;
}
export interface TaskCreate {
  title: string;
  description?: string;
  department_id: UUID;
  assignee_id?: UUID | null;
  co_assignee_ids?: UUID[];
  watcher_ids?: UUID[];
  reviewer_id?: UUID | null;
  requires_review?: boolean;
  priority: TaskPriority;
  deadline?: ISODateTime | null;
  complexity?: number | null;
  document_ids?: UUID[];
}
export interface TaskPatch {
  title?: string;
  description?: string;
  priority?: TaskPriority;
  deadline?: ISODateTime | null;
  deadline_change_reason?: string;
  complexity?: number | null;
  requires_review?: boolean;
  reviewer_id?: UUID | null;
  department_id?: UUID;
  expected_updated_at?: ISODateTime;
}
export interface TaskAssign {
  assignee_id: UUID;
  deadline?: ISODateTime;
  deadline_change_reason?: string;
  co_assignee_ids?: UUID[];
  comment?: string;
  expected_status?: TaskStatus;
}
export interface TaskTransition {
  action: TaskAction;
  reason?: string;
  comment?: string;
  quality_score?: number;
  expected_status?: TaskStatus;
}
export interface Comment {
  id: UUID;
  author: UserShort;
  body: string;
  created_at: ISODateTime;
  is_deleted: boolean;
  can_delete: boolean;
}
export interface TaskHistoryItem {
  id: UUID;
  event: TaskHistoryEvent;
  actor: UserShort | null;
  field?: string;
  old_value: HistoryValue;
  new_value: HistoryValue;
  reason: string;
  occurred_at?: ISODateTime;
  created_at: ISODateTime;
}

// ---- §7 категории ----
export interface Category {
  id: UUID;
  name: string;
  code: string;
  department: DepartmentShort | null;
  default_confidentiality: Confidentiality;
  is_active: boolean;
  sort_order: number;
  documents_count: number;
}
export interface CategoryCreate {
  name: string;
  code: string;
  department_id: UUID | null;
  default_confidentiality: Confidentiality;
  sort_order: number;
}
export interface CategoryPatch {
  name?: string;
  default_confidentiality?: Confidentiality;
  is_active?: boolean;
  sort_order?: number;
}
export interface CategoryGrant {
  id: UUID;
  user: UserShort | null;
  department: DepartmentShort | null;
  level: AccessLevel;
  granted_by: UserShort;
  created_at: ISODateTime;
}
export interface CategoryAccess {
  category_id: UUID;
  grants: CategoryGrant[];
}
export interface CategoryAccessPut {
  grants: ({ user_id: UUID; level: AccessLevel } | { department_id: UUID; level: AccessLevel })[];
}

// ---- §8 документы ----
export interface DocumentVersionBrief {
  id: UUID;
  version: number;
  original_filename: string;
  mime_type: string;
  size: number;
  created_at: ISODateTime;
}
export interface DocumentListItem {
  id: UUID;
  title: string;
  category: { id: UUID; name: string; code: string } | null;
  department: DepartmentShort | null;
  tags: string[];
  confidentiality: Confidentiality;
  owner: UserShort;
  current_version: DocumentVersionBrief;
  is_archived: boolean;
  my_access: AccessLevel;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}
export interface DocumentVersion extends DocumentVersionBrief {
  sha256: string;
  comment: string;
  uploaded_by: UserShort;
  is_current: boolean;
  can_preview: boolean;
}
export interface DocumentPermissions {
  can_download: boolean;
  can_edit: boolean;
  can_manage: boolean;
  can_change_confidentiality: boolean;
  can_view_history: boolean;
}
export interface DocumentDetail extends DocumentListItem {
  description: string;
  archived_at: ISODateTime | null;
  archived_by: UserShort | null;
  linked_tasks: { id: UUID; number: number; title: string; status: TaskStatus }[];
  versions: DocumentVersion[];
  can_preview: boolean;
  permissions: DocumentPermissions;
}
export interface DocumentPatch {
  title?: string;
  description?: string;
  tags?: string[];
  category_id?: UUID;
  expected_updated_at?: ISODateTime;
}
export interface DocumentGrant {
  id: UUID;
  user: UserShort;
  level: AccessLevel;
  granted_by: UserShort;
  created_at: ISODateTime;
}
export interface DocumentInherited {
  source: "owner" | "category" | "role";
  user?: UserShort | null;
  department?: DepartmentShort | null;
  description?: string;
  level: AccessLevel;
}
export interface DocumentAccess {
  document_id: UUID;
  confidentiality: Confidentiality;
  grants: DocumentGrant[];
  inherited: DocumentInherited[];
}
export interface DocumentAccessPut {
  confidentiality?: Confidentiality;
  grants?: { user_id: UUID; level: AccessLevel }[];
}

// ---- §9 календарь ----
export interface CalendarItem {
  id: UUID;
  kind: "event" | "task_deadline";
  title: string;
  start: string;
  end: string;
  all_day: boolean;
  event_type: EventType | null;
  department: DepartmentShort | null;
  is_overdue: boolean;
  task: { id: UUID; number: number; status: TaskStatus; priority: TaskPriority; assignee: UserShort | null } | null;
  color_key: string;
  can_edit: boolean;
}
export interface EventDetail {
  id: UUID;
  title: string;
  description: string;
  event_type: EventType;
  start_at: string;
  end_at: string;
  all_day: boolean;
  location: string | null;
  department: DepartmentShort | null;
  visibility: EventVisibility;
  organizer: UserShort;
  participants: UserShort[];
  remind_minutes_before: number | null;
  can_edit: boolean;
  created_at: ISODateTime;
}
export interface EventWrite {
  title: string;
  description?: string;
  event_type: EventType;
  start_at: string;
  end_at: string;
  all_day: boolean;
  location?: string | null;
  department_id?: UUID | null;
  visibility: EventVisibility;
  participant_ids?: UUID[];
  remind_minutes_before?: number | null;
}

// ---- §10 уведомления ----
export interface NotificationPayload {
  task_id?: UUID;
  task_number?: number;
  comment_id?: UUID;
  document_id?: UUID;
  version?: number;
  event_id?: UUID;
  start_at?: ISODateTime;
  shift_id?: UUID;
  date?: ISODate;
  swap_id?: UUID;
  overtime_id?: UUID;
  absence_id?: UUID;
  /** approval_* (§17): step_id ведёт на карточку согласования. */
  step_id?: UUID;
  instance_id?: UUID;
  approver?: boolean;
  status?: string;
}
export interface AppNotification {
  id: UUID;
  type: NotificationType;
  title: string;
  body: string;
  payload: NotificationPayload;
  is_read: boolean;
  read_at: ISODateTime | null;
  created_at: ISODateTime;
}
export interface NotificationsPage extends Paginated<AppNotification> {
  unread_count: number;
}
export type NotificationsReadRequest = { ids: UUID[] } | { all: true; before?: ISODateTime };
export interface NotificationsReadResponse {
  updated: number;
  unread_count: number;
}

// ---- §11 dashboard и отчёты ----
export interface DashboardResponse {
  scope: "organization" | "personal";
  period: Period;
  totals: {
    employees: number;
    active_tasks: number;
    overdue_tasks: number;
    on_review_tasks: number;
    completed_tasks: number;
    created_tasks: number;
  };
  departments: {
    department: DepartmentShort;
    active_tasks: number;
    overdue_tasks: number;
    completed_tasks: number;
    employees: number;
  }[];
  workload: {
    user: UserShort;
    active_tasks: number;
    overdue_tasks: number;
    critical_tasks: number;
    high_tasks: number;
    load_points: number;
    nearest_deadline: ISODateTime | null;
  }[];
  recent_activity: {
    id: UUID;
    event: TaskHistoryEvent | "document_uploaded";
    actor: UserShort | null;
    task: { id: UUID; number: number; title: string } | null;
    document: { id: UUID; title: string } | null;
    old_value: HistoryValue;
    new_value: HistoryValue;
    created_at: ISODateTime;
  }[];
}
export interface ReportOverview {
  period: Period;
  departments: DepartmentShort[];
  totals: {
    created: number;
    completed: number;
    open_now: number;
    overdue_now: number;
    became_overdue: number;
    avg_completion_hours: number | null;
    on_time_rate: number | null;
  };
  by_status: Record<TaskStatus, number>;
  by_priority: Record<TaskPriority, number>;
  trend: { date: ISODate; created: number; completed: number }[];
}
export interface ReportDepartmentRow {
  department: DepartmentShort;
  employees: number;
  created: number;
  completed: number;
  completion_rate: number | null;
  became_overdue: number;
  overdue_now: number;
  active_now: number;
  load_per_employee: number;
  avg_completion_hours: number | null;
}
export interface ReportDepartments {
  period: Period;
  results: ReportDepartmentRow[];
}
export interface ReportEmployeeRow {
  user: UserShort;
  completed_count: number;
  completed_weighted: number;
  on_review_now: number;
  active_now: number;
  overdue_now: number;
  became_overdue: number;
  avg_completion_hours: number | null;
  on_time_rate: number | null;
  avg_quality: number | null;
}
export interface ReportEmployees {
  period: Period;
  results: ReportEmployeeRow[];
}
export type ReportKind = "overview" | "departments" | "employees";

// ---- §12 аудит ----
export interface AuditEntry {
  id: UUID;
  actor: UserShort | null;
  actor_email: string;
  action: AuditAction;
  object_type: AuditObjectType;
  object_id: UUID | null;
  object_repr: string;
  target_user: UserShort | null;
  is_masked: boolean;
  changes: Record<string, unknown>;
  ip: string | null;
  user_agent: string;
  created_at: ISODateTime;
}

// ---- §13 поиск ----
export interface SearchResponse {
  tasks: {
    total: number;
    items: { id: UUID; number: number; title: string; status: TaskStatus; department: DepartmentShort }[];
  };
  documents: {
    total: number;
    items: { id: UUID; title: string; category: { id: UUID; name: string } | null }[];
  };
  users: { total: number; items: UserShort[] } | null;
}

// ---- §14 WS ----
export type WsEvent =
  | { type: "unread_count"; ts: string; data: { count: number } }
  | { type: "notification.created"; ts: string; data: AppNotification }
  | {
      type: "notification.read";
      ts: string;
      data: { ids?: UUID[]; all?: boolean; unread_count: number };
    }
  | {
      type: "task.changed";
      ts: string;
      data: { task_id: UUID; department_id: UUID; change: TaskChange };
    }
  | { type: "dashboard.invalidate"; ts: string; data: { department_ids: UUID[] } }
  | { type: "me.changed"; ts: string; data: Record<string, never> }
  | { type: "session.revoked"; ts: string; data: Record<string, never> }
  | { type: "pong"; ts: string };
