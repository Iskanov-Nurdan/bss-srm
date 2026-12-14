/** Кадры (контракт §21): чек-листы приёма и увольнения, штатное расписание. */
import { api, cleanParams } from "./client";
import type { ISODateTime, Paginated, UUID } from "./types";

const get = async <R>(url: string, params?: object): Promise<R> =>
  (await api.get<R>(url, { params: cleanParams(params as Record<string, unknown> | undefined) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;

export type ChecklistKind = "onboarding" | "offboarding";
export type RunStatus = "active" | "done" | "cancelled";
export type ItemAction = "revoke_access" | "handover_tasks" | "assets";
export type AssigneeKind = "hr" | "manager" | "it" | "employee";

export interface ChecklistItem {
  id: UUID;
  order: number;
  title: string;
  assignee_kind: AssigneeKind;
  assignee_id: UUID | null;
  is_blocking: boolean;
  action: ItemAction | null;
  due_on: string | null;
  done_at: ISODateTime | null;
  done_by_id: UUID | null;
  note: string | null;
}

export interface ChecklistRun {
  id: UUID;
  kind: ChecklistKind;
  status: RunStatus;
  user_id: UUID;
  user_name: string;
  starts_on: string;
  ends_on: string | null;
  handover_to_id: UUID | null;
  approval_status: "pending" | "approved" | null;
  approved_by_id: UUID | null;
  access_revoked_at: ISODateTime | null;
  completed_at: ISODateTime | null;
  note: string | null;
  progress: { done: number; total: number };
  items: ChecklistItem[];
}

export interface ChecklistRunCreate {
  kind: ChecklistKind;
  user_id: UUID;
  template_id?: UUID;
  starts_on?: string;
  ends_on?: string;
  handover_to_id?: UUID;
  note?: string;
}
export interface ChecklistRunPatch {
  note?: string;
  ends_on?: string;
  handover_to_id?: UUID | null;
}

export interface ChecklistTemplateItem {
  order?: number;
  title: string;
  assignee_kind: AssigneeKind;
  is_blocking: boolean;
  action: ItemAction | null;
  due_offset_days: number;
}
export interface ChecklistTemplate {
  id: UUID;
  kind: ChecklistKind;
  title: string;
  department_id: UUID | null;
  is_active: boolean;
  items: ChecklistTemplateItem[];
}

export interface Position {
  id: UUID;
  title: string;
  company_id: UUID | null;
  department_id: UUID | null;
  headcount: number;
  filled: number;
  note: string | null;
  is_active: boolean;
}
export interface PositionWrite {
  title: string;
  company_id?: UUID;
  department_id?: UUID;
  headcount: number;
  note: string;
  is_active?: boolean;
}

export interface TemplateWrite {
  kind?: ChecklistKind;
  title: string;
  department_id: UUID | null;
  is_active?: boolean;
  items: ChecklistTemplateItem[];
}

export const hrApi = {
  positions: (params: { department_id?: UUID; is_active?: boolean; page?: number; page_size?: number }) =>
    get<Paginated<Position>>("/positions/", params),
  createPosition: (body: PositionWrite) => post<Position>("/positions/", body),
  patchPosition: (id: UUID, body: Partial<PositionWrite>) => patch<Position>(`/positions/${id}/`, body),
  archivePosition: async (id: UUID) => {
    await api.delete(`/positions/${id}/`);
  },
  assignPosition: (id: UUID, user_id: UUID) =>
    post<Position & { warnings?: string[] }>(`/positions/${id}/assign/`, { user_id }),
  unassignPosition: (id: UUID, user_id: UUID) => post<Position>(`/positions/${id}/unassign/`, { user_id }),
  runs: (params: { kind: ChecklistKind; status?: RunStatus; page?: number; page_size?: number }) =>
    get<Paginated<ChecklistRun>>("/checklist-runs/", params),
  run: (id: UUID) => get<ChecklistRun>(`/checklist-runs/${id}/`),
  startRun: (body: ChecklistRunCreate) => post<ChecklistRun>("/checklist-runs/", body),
  patchRun: (id: UUID, body: ChecklistRunPatch) => patch<ChecklistRun>(`/checklist-runs/${id}/`, body),
  completeItem: (id: UUID, itemId: UUID, note?: string) =>
    post<ChecklistRun>(`/checklist-runs/${id}/items/${itemId}/complete/`, note ? { note } : {}),
  complete: (id: UUID) => post<ChecklistRun>(`/checklist-runs/${id}/complete/`),
  cancel: (id: UUID) => post<ChecklistRun>(`/checklist-runs/${id}/cancel/`),
  revokeAccess: (id: UUID) => post<ChecklistRun>(`/checklist-runs/${id}/revoke-access/`),
  templates: (params: { kind?: ChecklistKind; page?: number; page_size?: number }) =>
    get<Paginated<ChecklistTemplate>>("/checklist-templates/", params),
  createTemplate: (body: TemplateWrite) => post<ChecklistTemplate>("/checklist-templates/", body),
  patchTemplate: (id: UUID, body: TemplateWrite) => patch<ChecklistTemplate>(`/checklist-templates/${id}/`, body),
  archiveTemplate: async (id: UUID) => {
    await api.delete(`/checklist-templates/${id}/`);
  },
};
