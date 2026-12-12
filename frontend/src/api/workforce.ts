/** Типы и клиент API рабочего времени (контракт §16). */
import { api, cleanParams } from "./client";
import { binary } from "./endpoints";
import type { ISODate, ISODateTime, UserShort, UUID } from "./types";

const get = async <R>(url: string, params?: object): Promise<R> =>
  (await api.get<R>(url, { params: cleanParams(params as Record<string, unknown> | undefined) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;
const del = async <R>(url: string): Promise<R> => (await api.delete<R>(url)).data;

// ---------- §16.1 ----------
export interface Company {
  id: UUID;
  name: string;
  legal_name: string;
  inn: string;
  is_active: boolean;
  branches_count: number;
  created_at: ISODateTime;
}
export interface BranchShort {
  id: UUID;
  name: string;
}
export interface Branch extends BranchShort {
  address: string;
  timezone: string | null;
  is_active: boolean;
  company: { id: UUID; name: string };
  employees_count: number | null;
  created_at: ISODateTime;
}
export interface CompanyWrite {
  name: string;
  legal_name?: string;
  inn?: string;
  is_active?: boolean;
}
export interface BranchWrite {
  company_id: UUID;
  name: string;
  address?: string;
  timezone?: string | null;
  is_active?: boolean;
}

// ---------- §16.2 ----------
export interface Checkpoint {
  id: UUID;
  name: string;
  branch: BranchShort;
  latitude: number | null;
  longitude: number | null;
  radius_m: number;
  is_active: boolean;
  created_at: ISODateTime;
}
export interface CheckpointWrite {
  branch_id: UUID;
  name: string;
  latitude?: number | null;
  longitude?: number | null;
  radius_m?: number;
  is_active?: boolean;
}
export interface Kiosk {
  id: UUID;
  name: string;
  last_seen_at: ISODateTime | null;
  created_at: ISODateTime;
}
/** Ключ приходит только в ответе на создание, повторно его получить нельзя. */
export interface KioskCreated extends Kiosk {
  key: string;
}

// ---------- §16.3 ----------
export type ScheduleKind = "weekly" | "cycle";
export interface WorkSchedule {
  id: UUID;
  name: string;
  kind: ScheduleKind;
  weekdays: number[];
  cycle_pattern: boolean[];
  start_time: string;
  end_time: string;
  overnight: boolean;
  break_minutes: number;
  grace_minutes: number;
  is_active: boolean;
  assignments_count: number | null;
  created_at: ISODateTime;
}
export interface ScheduleWrite {
  name: string;
  kind: ScheduleKind;
  weekdays?: number[];
  cycle_pattern?: boolean[];
  start_time: string;
  end_time: string;
  break_minutes?: number;
  grace_minutes?: number;
  is_active?: boolean;
}
export interface ScheduleAssignment {
  id: UUID;
  user: UserShort;
  schedule: { id: UUID; name: string };
  branch: BranchShort | null;
  valid_from: ISODate;
  valid_to: ISODate | null;
  cycle_anchor: ISODate;
}
export interface AssignmentCreate {
  user_id: UUID;
  schedule_id: UUID;
  branch_id?: UUID | null;
  valid_from: ISODate;
  valid_to?: ISODate | null;
  cycle_anchor?: ISODate | null;
}

// ---------- §16.4 ----------
export type ShiftStatus = "planned" | "cancelled";
export type ShiftSource = "schedule" | "manual" | "swap";
export interface Shift {
  id: UUID;
  user: UserShort;
  branch: BranchShort | null;
  date: ISODate;
  start_at: ISODateTime;
  end_at: ISODateTime;
  break_minutes: number;
  grace_minutes: number;
  status: ShiftStatus;
  source: ShiftSource;
  schedule: { id: UUID; name: string } | null;
  note: string;
  can_edit: boolean;
}
export interface ShiftBrief {
  id: UUID;
  date: ISODate;
  start_at: ISODateTime;
  end_at: ISODateTime;
  status: ShiftStatus;
}
export interface ShiftWrite {
  user_id?: UUID;
  branch_id?: UUID | null;
  date: ISODate;
  start_at: ISODateTime;
  end_at: ISODateTime;
  break_minutes?: number;
  grace_minutes?: number;
  note?: string;
}

// ---------- §16.5 ----------
export type MarkKind = "in" | "out";
export interface AttendanceMark {
  id: UUID;
  kind: MarkKind;
  at: ISODateTime;
  method: "qr" | "telegram" | "manual";
  checkpoint: { id: UUID; name: string } | null;
  created_by: UserShort | null;
  note: string;
}
export interface TodayStatus {
  date: ISODate;
  shift: Shift | null;
  marks: AttendanceMark[];
  next_kind: MarkKind;
  day: TimesheetDayCell | null;
}

// ---------- §16.6 ----------
export const DAY_STATUSES = [
  "scheduled",
  "present",
  "late",
  "absent",
  "day_off",
  "holiday",
  "incomplete",
  "sick",
  "vacation",
  "excused",
  "unpaid",
  "trip",
] as const;
export type DayStatus = (typeof DAY_STATUSES)[number];
export const MANUAL_DAY_STATUSES: DayStatus[] = [
  "present",
  "absent",
  "day_off",
  "sick",
  "vacation",
  "excused",
  "unpaid",
  "trip",
];
export interface TimesheetDayCell {
  date: ISODate;
  status: DayStatus;
  planned_minutes: number;
  worked_minutes: number;
  late_minutes: number;
  early_leave_minutes: number;
  overtime_minutes: number;
  actual_overtime_minutes: number;
  first_in: ISODateTime | null;
  last_out: ISODateTime | null;
  is_adjusted: boolean;
  adjust_reason: string;
}
export interface TimesheetTotals {
  planned_minutes: number;
  worked_minutes: number;
  late_minutes: number;
  overtime_minutes: number;
  days_present: number;
  days_late: number;
  days_absent: number;
}
export interface TimesheetRow {
  user: UserShort;
  days: Record<ISODate, TimesheetDayCell>;
  can_adjust: boolean;
  totals: TimesheetTotals;
}
export interface Timesheet {
  month: string;
  dates: ISODate[];
  holidays: ISODate[];
  period: { status: "open" | "closed"; closed_at: ISODateTime | null; closed_by: UserShort | null };
  can_close: boolean;
  rows: TimesheetRow[];
}
export interface TimesheetDayDetail {
  user: UserShort;
  date: ISODate;
  day: TimesheetDayCell | null;
  adjusted_by: UserShort | null;
  adjusted_at: ISODateTime | null;
  shift: Shift | null;
  marks: AttendanceMark[];
  overtime: OvertimeRequest[];
  period_closed: boolean;
  can_adjust: boolean;
}
export interface AdjustBody {
  status?: DayStatus;
  worked_minutes?: number;
  late_minutes?: number;
  early_leave_minutes?: number;
  reason?: string;
  reset?: boolean;
}

// ---------- §16.7 ----------
export type RequestStatus = "pending" | "approved" | "rejected" | "cancelled";
export interface OvertimeRequest {
  id: UUID;
  user: UserShort;
  date: ISODate;
  minutes: number;
  reason: string;
  status: RequestStatus;
  decided_by: UserShort | null;
  decided_at: ISODateTime | null;
  decision_comment: string;
  created_at: ISODateTime;
  can_decide: boolean;
  can_cancel: boolean;
}

// ---------- §16.10 ----------
export const ABSENCE_KINDS = ["vacation", "sick", "day_off", "unpaid", "trip"] as const;
export type AbsenceKind = (typeof ABSENCE_KINDS)[number];
export interface AbsenceRequest {
  id: UUID;
  user: UserShort;
  kind: AbsenceKind;
  start_date: ISODate;
  end_date: ISODate;
  days: number;
  comment: string;
  status: RequestStatus;
  created_by: UserShort | null;
  decided_by: UserShort | null;
  decided_at: ISODateTime | null;
  decision_comment: string;
  created_at: ISODateTime;
  can_decide: boolean;
  can_cancel: boolean;
}
export interface AbsenceCreate {
  kind: AbsenceKind;
  start_date: ISODate;
  end_date: ISODate;
  comment?: string;
  user_id?: UUID;
}
export interface VacationBalance {
  year: number;
  entitled_days: number;
  is_default: boolean;
  used_days: number;
  pending_days: number;
  remaining_days: number;
}
export interface VacationBalanceRow extends VacationBalance {
  user: UserShort;
}
export interface AbsenceListParams {
  scope: Scope;
  status?: string;
  kind?: string;
  from?: ISODate;
  to?: ISODate;
  department?: string;
  user?: string;
}

// ---------- §16.8 ----------
export type SwapStatus = "pending_peer" | "pending_manager" | "approved" | "rejected" | "cancelled";
export interface ShiftSwap {
  id: UUID;
  requester: UserShort;
  requester_shift: ShiftBrief;
  target_user: UserShort;
  target_shift: ShiftBrief | null;
  status: SwapStatus;
  comment: string;
  manager: UserShort | null;
  decision_comment: string;
  created_at: ISODateTime;
  can_respond: boolean;
  can_decide: boolean;
  can_cancel: boolean;
}
export interface SwapCreate {
  requester_shift_id: UUID;
  target_user_id: UUID;
  target_shift_id?: UUID | null;
  comment?: string;
}

export type Scope = "mine" | "approvals";
export interface UserFilter {
  user?: string;
  department?: string;
  branch?: string;
}

export interface ShiftImportError {
  row: number;
  field: "" | "email" | "date" | "start" | "end" | "break" | "branch" | "note";
  message: string;
}
export interface ShiftImportResult {
  dry_run: boolean;
  applied: boolean;
  total: number;
  created: number;
  updated: number;
  unchanged: number;
  errors: ShiftImportError[];
}

export const workforceApi = {
  companies: (params?: { is_active?: boolean }) => get<Company[]>("/companies/", params),
  createCompany: (body: CompanyWrite) => post<Company>("/companies/", body),
  patchCompany: (id: UUID, body: Partial<CompanyWrite>) => patch<Company>(`/companies/${id}/`, body),
  branches: (params?: { is_active?: boolean; company?: UUID }) => get<Branch[]>("/branches/", params),
  createBranch: (body: BranchWrite) => post<Branch>("/branches/", body),
  patchBranch: (id: UUID, body: Partial<BranchWrite>) => patch<Branch>(`/branches/${id}/`, body),

  checkpoints: (params?: { is_active?: boolean; branch?: UUID }) =>
    get<Checkpoint[]>("/checkpoints/", params),
  createCheckpoint: (body: CheckpointWrite) => post<Checkpoint>("/checkpoints/", body),
  patchCheckpoint: (id: UUID, body: Partial<CheckpointWrite>) =>
    patch<Checkpoint>(`/checkpoints/${id}/`, body),
  rotateCheckpoint: (id: UUID) => post<Checkpoint>(`/checkpoints/${id}/rotate-secret/`),
  kiosks: (checkpointId: UUID) => get<Kiosk[]>(`/checkpoints/${checkpointId}/kiosks/`),
  addKiosk: (checkpointId: UUID, name: string) =>
    post<KioskCreated>(`/checkpoints/${checkpointId}/kiosks/`, { name }),
  revokeKiosk: (checkpointId: UUID, kioskId: UUID) =>
    del<void>(`/checkpoints/${checkpointId}/kiosks/${kioskId}/`),

  schedules: (params?: { is_active?: boolean }) => get<WorkSchedule[]>("/schedules/", params),
  createSchedule: (body: ScheduleWrite) => post<WorkSchedule>("/schedules/", body),
  patchSchedule: (id: UUID, body: Partial<ScheduleWrite>) => patch<WorkSchedule>(`/schedules/${id}/`, body),
  assignments: (params?: UserFilter & { schedule?: UUID; current?: boolean }) =>
    get<ScheduleAssignment[]>("/schedule-assignments/", params),
  assign: (body: AssignmentCreate) => post<ScheduleAssignment>("/schedule-assignments/", body),
  endAssignment: (id: UUID, valid_to: ISODate | null) =>
    patch<ScheduleAssignment | "">(`/schedule-assignments/${id}/`, { valid_to }),

  shifts: (params: UserFilter & { start: ISODate; end: ISODate; include_cancelled?: boolean }) =>
    get<Shift[]>("/shifts/", params),
  createShift: (body: ShiftWrite) => post<Shift>("/shifts/", body),
  patchShift: (id: UUID, body: Partial<ShiftWrite>) => patch<Shift>(`/shifts/${id}/`, body),
  cancelShift: (id: UUID, reason?: string) => post<Shift>(`/shifts/${id}/cancel/`, { reason }),
  generateShifts: (body: { start: ISODate; end: ISODate; user_ids?: UUID[]; department_id?: UUID | null }) =>
    post<{ created: number; skipped: number }>("/shifts/generate/", body),

  scan: (body: { checkpoint_id: UUID; token: string }) =>
    post<{ mark: AttendanceMark; today: TodayStatus }>("/attendance/scan/", body),
  today: () => get<TodayStatus>("/attendance/today/"),
  manualMark: (body: { user_id: UUID; kind: MarkKind; at: ISODateTime; note: string }) =>
    post<AttendanceMark>("/attendance/manual/", body),

  timesheet: (params: UserFilter & { month: string }) => get<Timesheet>("/timesheet/", params),
  timesheetExport: (params: UserFilter & { month: string }) =>
    binary("/timesheet/export/", { ...params }, 60_000),
  shiftsExport: (params: UserFilter & { start: ISODate; end: ISODate }) =>
    binary("/shifts/export/", { ...params }, 60_000),
  shiftsTemplate: () => binary("/shifts/import/template/"),
  importShifts: async (file: File, dryRun: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("dry_run", dryRun ? "true" : "false");
    return (await api.post<ShiftImportResult>("/shifts/import/", fd, { timeout: 120_000 })).data;
  },
  timesheetDay: (userId: UUID, date: ISODate) => get<TimesheetDayDetail>(`/timesheet/${userId}/${date}/`),
  adjustDay: (userId: UUID, date: ISODate, body: AdjustBody) =>
    patch<{ date: ISODate; day: TimesheetDayCell | null }>(`/timesheet/${userId}/${date}/`, body),
  recompute: (month: string) => post<{ recomputed_days: number }>("/timesheet/recompute/", { month }),
  closePeriod: (month: string) =>
    post<{ month: string; status: string }>(`/timesheet/periods/${month}/close/`),
  reopenPeriod: (month: string) =>
    post<{ month: string; status: string }>(`/timesheet/periods/${month}/reopen/`),

  overtime: (params: { scope: Scope; status?: string }) => get<OvertimeRequest[]>("/overtime/", params),
  requestOvertime: (body: { date: ISODate; minutes: number; reason: string }) =>
    post<OvertimeRequest>("/overtime/", body),
  decideOvertime: (id: UUID, body: { approve: boolean; comment?: string }) =>
    post<OvertimeRequest>(`/overtime/${id}/decide/`, body),
  cancelOvertime: (id: UUID) => post<OvertimeRequest>(`/overtime/${id}/cancel/`),

  swaps: (params: { scope: Scope; status?: string }) => get<ShiftSwap[]>("/shift-swaps/", params),
  createSwap: (body: SwapCreate) => post<ShiftSwap>("/shift-swaps/", body),
  respondSwap: (id: UUID, accept: boolean) => post<ShiftSwap>(`/shift-swaps/${id}/respond/`, { accept }),
  decideSwap: (id: UUID, body: { approve: boolean; comment?: string }) =>
    post<ShiftSwap>(`/shift-swaps/${id}/decide/`, body),
  cancelSwap: (id: UUID) => post<ShiftSwap>(`/shift-swaps/${id}/cancel/`),

  absences: (params: AbsenceListParams) => get<AbsenceRequest[]>("/absences/", params),
  createAbsence: (body: AbsenceCreate) => post<AbsenceRequest>("/absences/", body),
  decideAbsence: (id: UUID, body: { approve: boolean; comment?: string }) =>
    post<AbsenceRequest>(`/absences/${id}/decide/`, body),
  cancelAbsence: (id: UUID, body: { comment?: string } = {}) =>
    post<AbsenceRequest>(`/absences/${id}/cancel/`, body),
  vacationBalance: (params?: { year?: number; user?: string }) =>
    get<VacationBalance>("/absences/balance/", params),
  vacationBalances: (params: { year: number; department?: string }) =>
    get<VacationBalanceRow[]>("/absences/balances/", params),
  setEntitlement: async (userId: UUID, year: number, entitled_days: number) =>
    (await api.put<VacationBalance>(`/absences/balances/${userId}/${year}/`, { entitled_days })).data,
};
