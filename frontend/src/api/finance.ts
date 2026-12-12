import { api, cleanParams } from "./client";
import { parseContentDisposition, saveBlob } from "./binary";
import type { ISODate, ISODateTime, Paginated, UUID } from "./types";

// Контракт §18. Деньги — строкой с двумя знаками (KGS).
export const INVOICE_STATUSES = ["draft", "issued", "partially_paid", "paid", "overdue", "void"] as const;
export type InvoiceStatus = (typeof INVOICE_STATUSES)[number];
export type PaymentStatus = "pending" | "posted" | "cancelled" | "reversed";
export const PAYMENT_METHODS = ["cash", "card", "bank", "qr", "other"] as const;
export type PaymentMethod = (typeof PAYMENT_METHODS)[number];

export interface FinAccount {
  id: UUID;
  company_id: UUID;
  branch_id: UUID | null;
  kind: "bank" | "cash" | "wallet";
  name: string;
  is_active: boolean;
}
export interface Invoice {
  id: UUID;
  number: string | null;
  company_id: UUID;
  branch_id: UUID | null;
  direction: "outgoing" | "incoming";
  person_id: UUID | null;
  person_name: string | null;
  party_name: string | null;
  student_id: UUID | null;
  issued_on: ISODate | null;
  due_on: ISODate;
  total: string;
  paid_total: string;
  balance_due: string;
  status: InvoiceStatus;
  created_at: ISODateTime;
}
export interface Payment {
  id: UUID;
  number: string;
  company_id: UUID;
  direction: "incoming" | "outgoing";
  method: PaymentMethod;
  amount: string;
  allocated: string;
  unallocated: string;
  paid_at: ISODateTime;
  status: PaymentStatus;
}
export interface StudentBalance {
  student_id: UUID;
  currency: string;
  charged: string;
  paid: string;
  debt: string;
  overdue_debt: string;
  refunded: string;
  invoices: Invoice[];
}
export interface Allocation {
  invoice_id: UUID;
  amount: string;
}
export interface PaymentCreate {
  account_id: UUID;
  direction: "incoming";
  method: PaymentMethod;
  amount: string;
  payer_id: UUID;
  external_ref?: string;
  comment?: string;
}

type Params = Record<string, unknown>;
const get = async <R>(url: string, params?: Params): Promise<R> =>
  (await api.get<R>(url, { params: cleanParams(params) })).data;
const post = async <R>(url: string, body: unknown = {}, key?: string): Promise<R> =>
  (await api.post<R>(url, body, key ? { headers: { "Idempotency-Key": key } } : undefined)).data;

export const financeApi = {
  accounts: (p?: Params) => get<Paginated<FinAccount>>("/fin-accounts/", p),
  invoices: (p?: Params) => get<Paginated<Invoice>>("/invoices/", p),
  balance: (studentId: UUID) => get<StudentBalance>(`/students/${studentId}/balance/`),
  chargeSchedule: (enrollmentId: UUID, b: { installments: number; first_due_on: ISODate }) =>
    post<Invoice[]>(`/enrollments/${enrollmentId}/charge-schedule/`, b),
  payments: (p?: Params) => get<Paginated<Payment>>("/payments/", p),
  createPayment: (b: PaymentCreate, key: string) => post<Payment>("/payments/", b, key),
  postPayment: (id: UUID, allocations: Allocation[]) =>
    post<Payment>(`/payments/${id}/post/`, { allocations }),
  allocatePayment: (id: UUID, allocations: Allocation[]) =>
    post<Payment>(`/payments/${id}/allocate/`, { allocations }),
  cancelPayment: (id: UUID) => post<Payment>(`/payments/${id}/cancel/`),
  downloadInvoice: async (id: UUID) => {
    const res = await api.get<Blob>(`/invoices/${id}/pdf/`, { responseType: "blob" });
    saveBlob(
      res.data,
      parseContentDisposition(res.headers["content-disposition"] as string | undefined) ?? "invoice.pdf",
    );
  },
};
