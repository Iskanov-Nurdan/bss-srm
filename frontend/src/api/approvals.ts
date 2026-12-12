/** Согласования (контракт §17, движок apps/workflow). Идентификатор в путях — step_id. */
import { api, cleanParams } from "./client";
import type { ISODateTime, Paginated, UserShort, UUID } from "./types";

const get = async <R>(url: string, params?: object): Promise<R> =>
  (await api.get<R>(url, { params: cleanParams(params as Record<string, unknown> | undefined) })).data;
const post = async <R>(url: string, body: unknown = {}): Promise<R> => (await api.post<R>(url, body)).data;

export type ApprovalTab = "pending" | "decided";
export type ApprovalDecisionKind = "approved" | "rejected" | "returned";
export type ApprovalStepStatus = "waiting" | "pending" | "approved" | "rejected" | "returned" | "skipped";
export type ApprovalInstanceStatus =
  "running" | "approved" | "rejected" | "returned" | "cancelled" | "failed";
export type ApprovalAction = "approve" | "reject" | "return";

export interface ApprovalItem {
  /** step_id: идентификатор шага экземпляра, по нему строится URL карточки. */
  id: UUID;
  instance_id: UUID;
  code: string;
  title: string;
  object_type: string;
  object_id: UUID;
  department_id: UUID | null;
  step_key: string;
  step_status: ApprovalStepStatus;
  instance_status: ApprovalInstanceStatus;
  initiator: UserShort;
  due_at: ISODateTime | null;
  is_overdue: boolean;
  created_at: ISODateTime;
  my_decision: ApprovalDecisionKind | null;
  my_decided_at: ISODateTime | null;
}

export interface ApprovalAssignee {
  user: UserShort;
  decision: ApprovalDecisionKind | null;
  comment: string | null;
  decided_at: ISODateTime | null;
  is_escalation: boolean;
}

export interface ApprovalStep {
  id: UUID;
  key: string;
  status: ApprovalStepStatus;
  mode: "any" | "all";
  due_at: ISODateTime | null;
  escalated_at: ISODateTime | null;
  decided_at: ISODateTime | null;
  assignees: ApprovalAssignee[];
}

export interface ApprovalHistoryEntry {
  id: UUID;
  event: string;
  step_id: UUID | null;
  actor: UserShort | null;
  data: Record<string, unknown>;
  created_at: ISODateTime;
}

export interface ApprovalCard extends ApprovalItem {
  context: Record<string, unknown>;
  failure_reason: string | null;
  finished_at: ISODateTime | null;
  permissions: { can_decide: boolean };
  steps: ApprovalStep[];
  history: ApprovalHistoryEntry[];
}

export interface ApprovalDecideBody {
  decision: ApprovalAction;
  comment?: string;
}

export const approvalsApi = {
  list: (params: { tab: ApprovalTab; page: number; page_size?: number }) =>
    get<Paginated<ApprovalItem>>("/approvals/", params),
  get: (stepId: UUID) => get<ApprovalCard>(`/approvals/${stepId}/`),
  decide: (stepId: UUID, body: ApprovalDecideBody) =>
    post<ApprovalCard>(`/approvals/${stepId}/decide/`, body),
};
