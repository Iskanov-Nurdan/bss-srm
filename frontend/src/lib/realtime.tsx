import { useEffect, useRef } from "react";
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { authApi } from "@/api/endpoints";
import type { WsEvent } from "@/api/types";
import { NotificationsSocket } from "./ws";
import { useAuthStore } from "@/stores/auth";
import { useUnreadStore } from "@/stores/ui";
import { t } from "@/i18n";

const FULL_INVALIDATION: string[] = ["tasks", "task", "notifications", "dashboard"];

export function invalidateAll(qc: QueryClient) {
  for (const k of FULL_INVALIDATION) void qc.invalidateQueries({ queryKey: [k] });
  void qc.invalidateQueries({ queryKey: ["reports"] });
}

/** Дебаунс/троттлинг инвалидации по событиям WS (§14.3). */
export function createEventHandler(qc: QueryClient, ctx: { currentTaskId: () => string | null; onTaskDeleted: () => void }) {
  const timers = new Map<string, ReturnType<typeof setTimeout>>();
  const debounce = (key: string, ms: number, fn: () => void) => {
    const prev = timers.get(key);
    if (prev) clearTimeout(prev);
    timers.set(
      key,
      setTimeout(() => {
        timers.delete(key);
        fn();
      }, ms),
    );
  };
  let lastDashboard = 0;
  let dashboardTimer: ReturnType<typeof setTimeout> | null = null;

  const handler = (ev: WsEvent) => {
    switch (ev.type) {
      case "unread_count":
        useUnreadStore.getState().set(ev.data.count);
        break;
      case "notification.created":
        useUnreadStore.getState().set(useUnreadStore.getState().count + 1);
        toast(ev.data.title, { description: ev.data.body });
        void qc.invalidateQueries({ queryKey: ["notifications"] });
        break;
      case "notification.read":
        useUnreadStore.getState().set(ev.data.unread_count);
        void qc.invalidateQueries({ queryKey: ["notifications"] });
        break;
      case "task.changed": {
        const { task_id, change } = ev.data;
        debounce(`task:${task_id}:${change}`, 300, () => {
          void qc.invalidateQueries({ queryKey: ["tasks"] });
          void qc.invalidateQueries({ queryKey: ["task", task_id], exact: true });
          if (change === "comment") void qc.invalidateQueries({ queryKey: ["task", task_id, "comments"] });
          else void qc.invalidateQueries({ queryKey: ["task", task_id, "history"] });
        });
        if (change === "deleted" && ctx.currentTaskId() === task_id) ctx.onTaskDeleted();
        break;
      }
      case "dashboard.invalidate": {
        const run = () => {
          lastDashboard = Date.now();
          void qc.invalidateQueries({ queryKey: ["dashboard"] });
          void qc.invalidateQueries({ queryKey: ["reports"] });
        };
        const since = Date.now() - lastDashboard;
        if (since >= 5000) run();
        else if (!dashboardTimer) {
          dashboardTimer = setTimeout(() => {
            dashboardTimer = null;
            run();
          }, 5000 - since);
        }
        break;
      }
      case "me.changed":
        void authApi.me().then((me) => useAuthStore.getState().setMe(me));
        break;
      default:
        break;
    }
  };
  const dispose = () => {
    timers.forEach(clearTimeout);
    timers.clear();
    if (dashboardTimer) clearTimeout(dashboardTimer);
  };
  return { handler, dispose };
}

/** Одно WS-соединение на вкладку, пока пользователь авторизован. */
export function Realtime({ onSessionRevoked }: { onSessionRevoked: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const pathRef = useRef(location.pathname);
  pathRef.current = location.pathname;
  const mustChange = useAuthStore((s) => s.me?.must_change_password);

  useEffect(() => {
    if (mustChange) return;
    const { handler, dispose } = createEventHandler(qc, {
      currentTaskId: () => /^\/tasks\/task\/([^/]+)/.exec(pathRef.current)?.[1] ?? null,
      onTaskDeleted: () => {
        toast(t("task.deleted_toast"));
        navigate("/tasks/all");
      },
    });
    const socket = new NotificationsSocket({
      fetchTicket: async () => (await authApi.wsTicket()).ticket,
      onEvent: handler,
      onSessionRevoked,
      onMeChanged: async () => {
        useAuthStore.getState().setMe(await authApi.me());
      },
      onReconnected: () => invalidateAll(qc),
    });
    socket.start();
    return () => {
      socket.stop();
      dispose();
    };
  }, [qc, navigate, onSessionRevoked, mustChange]);
  return null;
}
