import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import { ApiError, isApiError } from "@/api/errors";
import { authApi, filesApi } from "@/api/endpoints";
import { useAuthStore } from "@/stores/auth";
import { makeMe } from "./factories";
import { server } from "./server";

const url = (p: string) => `*/api/v1${p}`;
const err = (status: number, code: string, message = "x", details = {}) => HttpResponse.json({ error: { code, message, details } }, { status });

beforeEach(() => {
  useAuthStore.setState({ access: "old", accessExpiresAt: null, me: makeMe(), status: "authenticated" });
});

describe("refresh access-токена", () => {
  it("три параллельных запроса с 401 token_invalid приводят к одному refresh", async () => {
    let refreshes = 0;
    server.use(
      http.post(url("/auth/refresh/"), () => {
        refreshes += 1;
        return HttpResponse.json({ access: "new", access_expires_at: "2026-12-07T09:15:00Z" });
      }),
      http.get(url("/tasks/"), ({ request }) =>
        request.headers.get("Authorization") === "Bearer new" ? HttpResponse.json({ count: 0, next: null, previous: null, results: [] }) : err(401, "token_invalid"),
      ),
    );
    const results = await Promise.all([api.get("/tasks/"), api.get("/tasks/"), api.get("/tasks/")]);
    expect(results.map((r) => r.status)).toEqual([200, 200, 200]);
    expect(refreshes).toBe(1);
    expect(useAuthStore.getState().access).toBe("new");
  });

  it("refresh_invalid -> повтор -> успех не разлогинивает", async () => {
    let calls = 0;
    server.use(
      http.post(url("/auth/refresh/"), () => {
        calls += 1;
        return calls === 1 ? err(401, "refresh_invalid") : HttpResponse.json({ access: "fresh", access_expires_at: "2026-12-07T09:15:00Z" });
      }),
      http.get(url("/auth/me/"), ({ request }) => (request.headers.get("Authorization") === "Bearer fresh" ? HttpResponse.json(makeMe()) : err(401, "token_invalid"))),
    );
    const me = await authApi.me();
    expect(me.id).toBe("u1");
    expect(calls).toBe(2);
    expect(useAuthStore.getState().status).toBe("authenticated");
  });

  it("повторный refresh_invalid разлогинивает", async () => {
    server.use(
      http.post(url("/auth/refresh/"), () => err(401, "refresh_invalid")),
      http.get(url("/tasks/"), () => err(401, "token_invalid")),
    );
    await expect(api.get("/tasks/")).rejects.toMatchObject({ code: "refresh_invalid" });
    expect(useAuthStore.getState().status).toBe("anonymous");
    expect(useAuthStore.getState().access).toBeNull();
  });

  it("account_disabled при refresh разлогинивает сразу, без повтора", async () => {
    let calls = 0;
    server.use(
      http.post(url("/auth/refresh/"), () => {
        calls += 1;
        return err(401, "account_disabled");
      }),
      http.get(url("/tasks/"), () => err(401, "token_invalid")),
    );
    await expect(api.get("/tasks/")).rejects.toMatchObject({ code: "account_disabled" });
    expect(calls).toBe(1);
    expect(useAuthStore.getState().status).toBe("anonymous");
  });

  it("access не пишется в localStorage/sessionStorage", async () => {
    server.use(http.post(url("/auth/refresh/"), () => HttpResponse.json({ access: "secret-token", access_expires_at: "x" })), http.get(url("/tasks/"), ({ request }) => (request.headers.get("Authorization") === "Bearer secret-token" ? HttpResponse.json({}) : err(401, "token_invalid"))));
    await api.get("/tasks/");
    expect(JSON.stringify({ ...localStorage })).not.toContain("secret-token");
    expect(JSON.stringify({ ...sessionStorage })).not.toContain("secret-token");
  });
});

describe("нормализация ошибок", () => {
  it("формат §0.2 -> ApiError с details", async () => {
    server.use(http.post(url("/tasks/"), () => err(400, "validation_error", "Проверьте данные", { "grants.0.level": ["Неверно"] })));
    const e = await api.post("/tasks/", {}).catch((x: unknown) => x);
    expect(isApiError(e)).toBe(true);
    expect(e).toMatchObject({ status: 400, code: "validation_error", details: { "grants.0.level": ["Неверно"] } });
  });

  it("HTML вместо JSON -> code network", async () => {
    server.use(http.get(url("/tasks/"), () => new HttpResponse("<html>oops</html>", { status: 200, headers: { "Content-Type": "text/html" } })));
    // успешный не-JSON ответ не является ошибкой; ошибка с HTML — network
    server.use(http.get(url("/departments/"), () => new HttpResponse("<html>Bad</html>", { status: 500, headers: { "Content-Type": "text/html" } })));
    const e = await api.get("/departments/").catch((x: unknown) => x);
    expect(e).toBeInstanceOf(ApiError);
    expect(e).toMatchObject({ code: "network" });
  });

  it("502/503/504 -> service_unavailable", async () => {
    server.use(http.get(url("/departments/"), () => new HttpResponse("<html>bad gateway</html>", { status: 502 })));
    const e = await api.get("/departments/").catch((x: unknown) => x);
    expect(e).toMatchObject({ code: "service_unavailable", status: 502 });
  });

  it("429 throttled содержит retry_after", async () => {
    server.use(http.post(url("/auth/login/"), () => err(429, "throttled", "Слишком много", { retry_after: 42 })));
    const e = (await authApi.login({ email: "a@b.c", password: "x" }).catch((x: unknown) => x)) as ApiError;
    expect(e.retryAfter).toBe(42);
  });

  it("ошибка бинарного эндпоинта (blob) читается как JSON §0.2", async () => {
    server.use(http.get(url("/documents/d1/download/"), () => HttpResponse.json({ error: { code: "permission_denied", message: "Нет права скачивать", details: {} } }, { status: 403 })));
    const e = await filesApi.documentFile("d1").catch((x: unknown) => x);
    expect(e).toMatchObject({ status: 403, code: "permission_denied", message: "Нет права скачивать" });
  });

  it("при must_change_password запросы вне белого списка не отправляются", async () => {
    useAuthStore.setState({ me: makeMe({ must_change_password: true }) });
    const spy = vi.fn();
    server.use(http.get(url("/tasks/"), () => { spy(); return HttpResponse.json({}); }), http.get(url("/organization/"), () => HttpResponse.json({ ok: 1 })));
    await expect(api.get("/tasks/")).rejects.toMatchObject({ code: "password_change_required" });
    expect(spy).not.toHaveBeenCalled();
    await expect(api.get("/organization/")).resolves.toBeTruthy();
  });
});
