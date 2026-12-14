import { useEffect, useRef, type ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { authApi } from "@/api/endpoints";
import { refreshAccess } from "@/api/client";
import { useAuthStore } from "@/stores/auth";
import type { PermissionCode } from "@/api/types";
import { ForbiddenPage } from "./ErrorPages";
import { ChangePasswordPage } from "@/features/auth/ChangePasswordPage";
import { AppShell } from "./AppShell";
import { t } from "@/i18n";

/** Bootstrap при загрузке: /auth/refresh/ -> /auth/me/. Пока идёт — сплэш. */
export function useBootstrap() {
  const status = useAuthStore((s) => s.status);
  const started = useRef(false);
  useEffect(() => {
    if (started.current || status !== "loading") return;
    started.current = true;
    (async () => {
      try {
        await refreshAccess();
        const me = await authApi.me();
        useAuthStore.getState().setMe(me);
      } catch {
        useAuthStore.getState().clear();
      }
    })();
  }, [status]);
}

export function Splash() {
  return (
    <div className="flex min-h-dvh items-center justify-center" role="status" aria-label={t("common.loading")}>
      <div className="flex flex-col items-center gap-3">
        <div className="flex size-12 animate-pulse items-center justify-center rounded-card bg-primary text-primary-foreground">
          <svg viewBox="0 0 32 32" className="size-7" aria-hidden>
            <path d="M9 16.5l4.5 4.5L23 11" stroke="currentColor" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <span className="text-sm text-muted-foreground">{t("common.loading")}</span>
      </div>
    </div>
  );
}

export function RequireAuth() {
  useBootstrap();
  const status = useAuthStore((s) => s.status);
  const me = useAuthStore((s) => s.me);
  const location = useLocation();
  if (status === "loading") return <Splash />;
  if (status === "anonymous" || !me) {
    const from = location.pathname + location.search;
    return <Navigate to="/login" replace state={from !== "/" ? { from } : undefined} />;
  }
  if (me.must_change_password) return <ChangePasswordPage forced />;
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}

/** scoped — достаточно права хотя бы в одном филиале (me.scoped_permissions). */
export function RequirePermission({ perm, scoped, children }: { perm: PermissionCode; scoped?: boolean; children: ReactNode }) {
  const allowed = useAuthStore(
    (s) => !!s.me && (s.me.permissions.includes(perm) || (!!scoped && !!s.me.scoped_permissions?.includes(perm))),
  );
  return allowed ? <>{children}</> : <ForbiddenPage />;
}
