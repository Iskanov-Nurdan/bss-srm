import axios, { AxiosError, type AxiosRequestConfig, type InternalAxiosRequestConfig } from "axios";
import { ApiError, parseBlobError, toApiError } from "./errors";
import type { RefreshResponse } from "./types";
import { useAuthStore } from "@/stores/auth";
import { toast } from "sonner";
import { t } from "@/i18n";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "/api/v1";

export const api = axios.create({
  baseURL: API_URL,
  withCredentials: true,
  timeout: 30_000,
  headers: { Accept: "application/json" },
});

/** Отдельный инстанс без перехватчиков: только для refresh/logout. */
const bare = axios.create({ baseURL: API_URL, withCredentials: true, timeout: 30_000 });

const CSRF_PATHS = ["/auth/refresh/", "/auth/logout/"];
/** На этих путях 401 не запускает refresh. */
const NO_REFRESH_PATHS = ["/auth/login/", "/auth/refresh/", "/auth/logout/"];
/** Что разрешено при must_change_password (контракт §1.4). */
const MUST_CHANGE_WHITELIST = [
  /^\/auth\/(refresh|logout|me|change-password|ws-ticket)\/$/,
  /^\/organization\/$/,
  /^\/health\/$/,
  /^\/users\/[^/]+\/avatar\/$/,
];

export function readCookie(name: string): string | null {
  const m = document.cookie.split("; ").find((c) => c.startsWith(name + "="));
  return m ? decodeURIComponent(m.slice(name.length + 1)) : null;
}

function pathOf(config: { url?: string }): string {
  return (config.url ?? "").split("?")[0];
}

// ---------------- межвкладочная синхронизация ----------------
type AuthMessage = { type: "access"; access: string; expires_at: string | null } | { type: "logout" };

let channel: BroadcastChannel | null = null;
function getChannel(): BroadcastChannel | null {
  if (channel) return channel;
  if (typeof BroadcastChannel === "undefined") return null;
  channel = new BroadcastChannel("crm-auth");
  return channel;
}

export function initAuthChannel(onLogout: () => void) {
  const ch = getChannel();
  if (!ch) return () => {};
  const handler = (ev: MessageEvent<AuthMessage>) => {
    const msg = ev.data;
    if (msg.type === "access") useAuthStore.getState().setAccess(msg.access, msg.expires_at);
    else if (msg.type === "logout") {
      useAuthStore.getState().clear();
      onLogout();
    }
  };
  ch.addEventListener("message", handler);
  return () => ch.removeEventListener("message", handler);
}

export function broadcastLogout() {
  getChannel()?.postMessage({ type: "logout" } satisfies AuthMessage);
}

// ---------------- refresh ----------------
let refreshPromise: Promise<string> | null = null;
let onSessionLost: (() => void) | null = null;

export function setSessionLostHandler(fn: () => void) {
  onSessionLost = fn;
}

function sessionLost() {
  useAuthStore.getState().clear();
  broadcastLogout();
  onSessionLost?.();
}

async function callRefresh(): Promise<RefreshResponse> {
  const csrf = readCookie("csrftoken");
  try {
    const res = await bare.post<RefreshResponse>(
      "/auth/refresh/",
      {},
      { headers: csrf ? { "X-CSRFToken": csrf } : {} },
    );
    return res.data;
  } catch (e) {
    const ae = e as AxiosError;
    throw toApiError(ae.response?.status ?? 0, ae.response?.data);
  }
}

async function refreshWithRetry(): Promise<string> {
  try {
    const r = await callRefresh();
    useAuthStore.getState().setAccess(r.access, r.access_expires_at);
    getChannel()?.postMessage({ type: "access", access: r.access, expires_at: r.access_expires_at } satisfies AuthMessage);
    return r.access;
  } catch (e) {
    if (e instanceof ApiError && e.code === "refresh_invalid") {
      // Одна повторная попытка внутри блокировки (grace-окно 20 с на сервере).
      const r = await callRefresh();
      useAuthStore.getState().setAccess(r.access, r.access_expires_at);
      getChannel()?.postMessage({ type: "access", access: r.access, expires_at: r.access_expires_at } satisfies AuthMessage);
      return r.access;
    }
    throw e;
  }
}

/**
 * Single-flight refresh. Между вкладками сериализуется Web Locks ("crm-refresh");
 * если, пока ждали блокировку, другая вкладка уже прислала свежий access
 * через BroadcastChannel, повторный запрос не делается.
 */
export function refreshAccess(): Promise<string> {
  if (refreshPromise) return refreshPromise;
  const staleToken = useAuthStore.getState().access;
  const run = async (): Promise<string> => {
    const current = useAuthStore.getState().access;
    if (current && current !== staleToken) return current;
    return refreshWithRetry();
  };
  const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
  const p = (locks ? locks.request("crm-refresh", run) : run())
    .catch((e: unknown) => {
      if (e instanceof ApiError && (e.code === "refresh_invalid" || e.code === "account_disabled")) {
        sessionLost();
      }
      throw e;
    })
    .finally(() => {
      refreshPromise = null;
    });
  refreshPromise = p;
  return p;
}

// ---------------- перехватчики ----------------
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const { access, me } = useAuthStore.getState();
  const path = pathOf(config);
  if (me?.must_change_password && !MUST_CHANGE_WHITELIST.some((re) => re.test(path))) {
    return Promise.reject(
      new ApiError(403, "password_change_required", "Сначала смените временный пароль."),
    );
  }
  if (access) config.headers.set("Authorization", `Bearer ${access}`);
  if (CSRF_PATHS.includes(path)) {
    const csrf = readCookie("csrftoken");
    if (csrf) config.headers.set("X-CSRFToken", csrf);
  }
  return config;
});

type RetriableConfig = AxiosRequestConfig & { _retried?: boolean };

api.interceptors.response.use(
  (r) => {
    // списки без пагинации: сервер сообщает, что показаны не все записи
    const limit = r.headers?.["x-truncated"];
    if (limit) toast.warning(t("common.truncated").replace("{limit}", String(limit)), { id: "truncated" });
    return r;
  },
  async (error: unknown) => {
    if (error instanceof ApiError) throw error;
    if (!axios.isAxiosError(error)) throw error;
    if (axios.isCancel(error)) throw error;

    const status = error.response?.status ?? 0;
    const data: unknown = error.response?.data;
    const apiError: ApiError = data instanceof Blob ? await parseBlobError(status, data) : toApiError(status, data);

    const config = error.config as RetriableConfig | undefined;
    if (
      config &&
      !config._retried &&
      status === 401 &&
      apiError.code === "token_invalid" &&
      !NO_REFRESH_PATHS.includes(pathOf(config))
    ) {
      config._retried = true;
      await refreshAccess();
      return api.request(config);
    }
    throw apiError;
  },
);

/** Удаляет пустые значения и склеивает массивы запятыми (§0.4). */
export function cleanParams(params: Record<string, unknown> | undefined): Record<string, string | number | boolean> {
  const out: Record<string, string | number | boolean> = {};
  if (!params) return out;
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) {
      if (v.length === 0) continue;
      out[k] = v.join(",");
    } else out[k] = v as string | number | boolean;
  }
  return out;
}
