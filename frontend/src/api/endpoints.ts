import type { AxiosProgressEvent } from "axios";
import { api, cleanParams } from "./client";
import { parseContentDisposition } from "./binary";
import type * as T from "./types";

type Params = Record<string, unknown>;
const get = async <R>(url: string, params?: Params): Promise<R> =>
  (await api.get<R>(url, { params: cleanParams(params) })).data;
const post = async <R>(url: string, body: unknown = {}, headers?: Record<string, string>): Promise<R> =>
  (await api.post<R>(url, body, { headers })).data;
const patch = async <R>(url: string, body: unknown): Promise<R> => (await api.patch<R>(url, body)).data;
const put = async <R>(url: string, body: unknown): Promise<R> => (await api.put<R>(url, body)).data;
const del = async (url: string, body?: unknown): Promise<void> => {
  await api.delete(url, body ? { data: body } : undefined);
};
const idem = (key?: string) => (key ? { "Idempotency-Key": key } : undefined);

// ---------- auth ----------
export const authApi = {
  login: (body: T.LoginRequest) => post<T.LoginResponse>("/auth/login/", body),
  logout: () => post<void>("/auth/logout/", {}),
  me: () => get<T.Me>("/auth/me/"),
  patchMe: (body: T.MePatch) => patch<T.Me>("/auth/me/", body),
  changePassword: (body: T.ChangePasswordRequest) => post<void>("/auth/change-password/", body),
  /** Всегда 202, даже если адреса нет в системе (§5.7a). */
  passwordReset: (body: T.PasswordResetRequest) => post<void>("/auth/password-reset/", body),
  passwordResetConfirm: (body: T.PasswordResetConfirmRequest) => post<void>("/auth/password-reset/confirm/", body),
  wsTicket: () => post<T.WsTicketResponse>("/auth/ws-ticket/", {}),
};

// ---------- организация ----------
export const orgApi = {
  get: () => get<T.Organization>("/organization/"),
  patch: (body: T.OrganizationPatch) => patch<T.Organization>("/organization/", body),
  holidays: (year?: number) => get<T.Holiday[]>("/organization/holidays/", { year }),
  putHolidays: (body: T.HolidaysPut) => put<T.Holiday[]>("/organization/holidays/", body),
};

export const rolesApi = {
  list: () => get<T.RolesResponse>("/roles/"),
  putPermissions: (code: T.RoleCode, permissions: T.PermissionCode[]) =>
    put<T.Role>(`/roles/${code}/permissions/`, { permissions }),
};

// ---------- отделы ----------
export const departmentsApi = {
  list: (params?: { is_active?: boolean }) => get<T.Department[]>("/departments/", params),
  get: (id: string) => get<T.DepartmentDetail>(`/departments/${id}/`),
  create: (body: T.DepartmentCreate) => post<T.Department>("/departments/", body),
  patch: (id: string, body: T.DepartmentPatch) => patch<T.Department>(`/departments/${id}/`, body),
};

// ---------- пользователи ----------
export const usersApi = {
  list: (params?: Params) => get<T.Paginated<T.UserListItem>>("/users/", params),
  lookup: (params: { search?: string; department?: string | string[]; ids?: string[]; limit?: number }) =>
    get<T.UserShort[]>("/users/lookup/", params),
  get: (id: string) => get<T.UserDetail>(`/users/${id}/`),
  create: (body: T.UserCreate) => post<T.UserDetail>("/users/", body),
  patch: (id: string, body: T.UserPatch) => patch<T.UserDetail>(`/users/${id}/`, body),
  setActive: (id: string, body: { is_active: boolean; reason?: string }) =>
    post<T.UserDetail>(`/users/${id}/set-active/`, body),
  resetPassword: (id: string, new_password: string) => post<void>(`/users/${id}/reset-password/`, { new_password }),
  /** Повторное приглашение; 409 already_accepted, если пароль уже задан (§5.7a). */
  invite: (id: string) => post<void>(`/users/${id}/invite/`, {}),
  putAccess: (id: string, body: T.UserAccessPut) => put<T.UserDetail>(`/users/${id}/access/`, body),
  stats: (id: string, params?: { date_from?: string; date_to?: string }) =>
    get<T.UserStats>(`/users/${id}/stats/`, params),
  activity: (id: string, params?: Params) => get<T.Paginated<T.UserActivityItem>>(`/users/${id}/activity/`, params),
  uploadAvatar: async (id: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return (await api.post<{ avatar_url: string }>(`/users/${id}/avatar/`, fd)).data;
  },
  deleteAvatar: (id: string) => del(`/users/${id}/avatar/`),
};

// ---------- задачи ----------
export const tasksApi = {
  list: (params?: Params) => get<T.Paginated<T.TaskListItem>>("/tasks/", params),
  count: async (params: Params) => (await get<T.Paginated<T.TaskListItem>>("/tasks/", { ...params, page_size: 1 })).count,
  board: (params?: Params) => get<T.TaskBoard>("/tasks/board/", params),
  create: (body: T.TaskCreate, key: string) => post<T.TaskDetail>("/tasks/", body, idem(key)),
  get: (id: string) => get<T.TaskDetail>(`/tasks/${id}/`),
  patch: (id: string, body: T.TaskPatch) => patch<T.TaskDetail>(`/tasks/${id}/`, body),
  remove: (id: string) => del(`/tasks/${id}/`),
  assign: (id: string, body: T.TaskAssign) => post<T.TaskDetail>(`/tasks/${id}/assign/`, body),
  transition: (id: string, body: T.TaskTransition) => post<T.TaskDetail>(`/tasks/${id}/transition/`, body),
  comments: (id: string, params?: Params) => get<T.Paginated<T.Comment>>(`/tasks/${id}/comments/`, params),
  addComment: (id: string, body: string, key?: string) => post<T.Comment>(`/tasks/${id}/comments/`, { body }, idem(key)),
  deleteComment: (id: string, cid: string) => del(`/tasks/${id}/comments/${cid}/`),
  history: (id: string, params?: Params) => get<T.Paginated<T.TaskHistoryItem>>(`/tasks/${id}/history/`, params),
  uploadAttachment: async (id: string, file: File, onProgress?: (p: number) => void, key?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    return (
      await api.post<T.Attachment>(`/tasks/${id}/attachments/`, fd, {
        headers: idem(key),
        timeout: 0,
        onUploadProgress: (e: AxiosProgressEvent) => e.total && onProgress?.(e.loaded / e.total),
      })
    ).data;
  },
  deleteAttachment: (id: string, aid: string) => del(`/tasks/${id}/attachments/${aid}/`),
  addWatchers: (id: string, user_ids: string[]) => post<{ watchers: T.UserShort[] }>(`/tasks/${id}/watchers/`, { user_ids }),
  removeWatcher: (id: string, uid: string) => del(`/tasks/${id}/watchers/${uid}/`),
  linkDocument: (id: string, document_id: string) =>
    post<{ linked_documents: T.LinkedDocument[] }>(`/tasks/${id}/documents/`, { document_id }),
  unlinkDocument: (id: string, did: string) => del(`/tasks/${id}/documents/${did}/`),
};

// ---------- категории и документы ----------
export const categoriesApi = {
  list: (params?: Params) => get<T.Category[]>("/document-categories/", params),
  create: (body: T.CategoryCreate) => post<T.Category>("/document-categories/", body),
  patch: (id: string, body: T.CategoryPatch) => patch<T.Category>(`/document-categories/${id}/`, body),
  access: (id: string) => get<T.CategoryAccess>(`/document-categories/${id}/access/`),
  putAccess: (id: string, body: T.CategoryAccessPut) => put<T.CategoryAccess>(`/document-categories/${id}/access/`, body),
};

export const documentsApi = {
  list: (params?: Params) => get<T.Paginated<T.DocumentListItem>>("/documents/", params),
  get: (id: string) => get<T.DocumentDetail>(`/documents/${id}/`),
  upload: async (fd: FormData, onProgress?: (p: number) => void, key?: string) =>
    (
      await api.post<T.DocumentDetail>("/documents/upload/", fd, {
        headers: idem(key),
        timeout: 0,
        onUploadProgress: (e: AxiosProgressEvent) => e.total && onProgress?.(e.loaded / e.total),
      })
    ).data,
  patch: (id: string, body: T.DocumentPatch) => patch<T.DocumentDetail>(`/documents/${id}/`, body),
  remove: (id: string, reason?: string) => del(`/documents/${id}/`, reason ? { reason } : undefined),
  uploadVersion: async (id: string, file: File, comment: string, onProgress?: (p: number) => void) => {
    const fd = new FormData();
    fd.append("file", file);
    if (comment) fd.append("comment", comment);
    return (
      await api.post<T.DocumentVersion>(`/documents/${id}/versions/`, fd, {
        timeout: 0,
        onUploadProgress: (e: AxiosProgressEvent) => e.total && onProgress?.(e.loaded / e.total),
      })
    ).data;
  },
  access: (id: string) => get<T.DocumentAccess>(`/documents/${id}/access/`),
  putAccess: (id: string, body: T.DocumentAccessPut) => put<T.DocumentAccess>(`/documents/${id}/access/`, body),
  archive: (id: string, archived: boolean) => post<T.DocumentDetail>(`/documents/${id}/archive/`, { archived }),
};

// ---------- календарь ----------
export const calendarApi = {
  items: (params: Params) => get<T.CalendarItem[]>("/calendar/events/", params),
  get: (id: string) => get<T.EventDetail>(`/calendar/events/${id}/`),
  create: (body: T.EventWrite, key?: string) => post<T.EventDetail>("/calendar/events/", body, idem(key)),
  patch: (id: string, body: Partial<T.EventWrite>) => patch<T.EventDetail>(`/calendar/events/${id}/`, body),
  remove: (id: string) => del(`/calendar/events/${id}/`),
};

// ---------- уведомления ----------
export const notificationsApi = {
  list: (params?: Params) => get<T.NotificationsPage>("/notifications/", params),
  read: (body: T.NotificationsReadRequest) => post<T.NotificationsReadResponse>("/notifications/read/", body),
};

// ---------- dashboard / отчёты / аудит / поиск ----------
export const dashboardApi = {
  get: (params?: Params) => get<T.DashboardResponse>("/dashboard/", params),
};

export const reportsApi = {
  overview: (params?: Params) => get<T.ReportOverview>("/reports/overview/", params),
  departments: (params?: Params) => get<T.ReportDepartments>("/reports/departments/", params),
  employees: (params?: Params) => get<T.ReportEmployees>("/reports/employees/", params),
};

export const auditApi = {
  list: (params?: Params) => get<T.Paginated<T.AuditEntry>>("/audit/", params),
};

export const searchApi = {
  search: (q: string, limit = 5) => get<T.SearchResponse>("/search/", { q, limit }),
};

// ---------- бинарные ответы ----------
export interface BinaryResult {
  blob: Blob;
  filename: string | null;
  contentType: string;
}

export async function binary(url: string, params?: Params, timeout = 0): Promise<BinaryResult> {
  const res = await api.get<Blob>(url, { params: cleanParams(params), responseType: "blob", timeout });
  const contentType = String(res.headers["content-type"] ?? res.data.type ?? "application/octet-stream");
  return {
    blob: res.data,
    filename: parseContentDisposition(res.headers["content-disposition"] as string | undefined),
    contentType,
  };
}

export const filesApi = {
  documentFile: (id: string, opts: { version?: string; inline?: boolean } = {}) =>
    binary(`/documents/${id}/download/`, { version: opts.version, inline: opts.inline ? true : undefined }),
  attachmentFile: (taskId: string, attId: string, inline = false) =>
    binary(`/tasks/${taskId}/attachments/${attId}/download/`, { inline: inline ? true : undefined }),
  reportExport: (report: T.ReportKind, params: Params) => binary(`/reports/${report}/export/`, params, 60_000),
};
