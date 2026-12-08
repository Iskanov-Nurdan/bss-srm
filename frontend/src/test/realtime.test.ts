import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { WsEvent } from "@/api/types";
import { createEventHandler, invalidateAll } from "@/lib/realtime";
import { useUnreadStore } from "@/stores/ui";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("обработка WS-событий", () => {
  it("task.changed: дебаунс 300 мс, comment -> комментарии, иначе история", async () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries");
    const { handler } = createEventHandler(qc, { currentTaskId: () => null, onTaskDeleted: () => {} });
    handler({ type: "task.changed", ts: "", data: { task_id: "t1", department_id: "d1", change: "comment" } });
    handler({ type: "task.changed", ts: "", data: { task_id: "t1", department_id: "d1", change: "comment" } });
    expect(spy).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(300);
    const keys = spy.mock.calls.map((c) => JSON.stringify(c[0]?.queryKey));
    expect(keys).toContain(JSON.stringify(["tasks"]));
    expect(keys).toContain(JSON.stringify(["task", "t1", "comments"]));
    expect(keys).not.toContain(JSON.stringify(["task", "t1", "history"]));
    expect(keys.filter((k) => k === JSON.stringify(["tasks"]))).toHaveLength(1);
  });

  it("task.changed deleted при открытой задаче вызывает onTaskDeleted", () => {
    const qc = new QueryClient();
    const onTaskDeleted = vi.fn();
    const { handler } = createEventHandler(qc, { currentTaskId: () => "t1", onTaskDeleted });
    handler({ type: "task.changed", ts: "", data: { task_id: "t1", department_id: "d1", change: "deleted" } });
    expect(onTaskDeleted).toHaveBeenCalledTimes(1);
  });

  it("dashboard.invalidate: не чаще раза в 5 секунд", async () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries");
    const { handler } = createEventHandler(qc, { currentTaskId: () => null, onTaskDeleted: () => {} });
    const ev: WsEvent = { type: "dashboard.invalidate", ts: "", data: { department_ids: [] } };
    handler(ev);
    handler(ev);
    handler(ev);
    expect(spy.mock.calls.filter((c) => JSON.stringify(c[0]?.queryKey) === '["dashboard"]')).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(5000);
    expect(spy.mock.calls.filter((c) => JSON.stringify(c[0]?.queryKey) === '["dashboard"]')).toHaveLength(2);
  });

  it("unread_count и notification.read обновляют счётчик", () => {
    const { handler } = createEventHandler(new QueryClient(), { currentTaskId: () => null, onTaskDeleted: () => {} });
    handler({ type: "unread_count", ts: "", data: { count: 7 } });
    expect(useUnreadStore.getState().count).toBe(7);
    handler({ type: "notification.read", ts: "", data: { all: true, unread_count: 0 } });
    expect(useUnreadStore.getState().count).toBe(0);
  });

  it("после переподключения полностью инвалидируются tasks/task/notifications/dashboard", () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries");
    invalidateAll(qc);
    const keys = spy.mock.calls.map((c) => (c[0]?.queryKey as string[])[0]);
    expect(keys).toEqual(expect.arrayContaining(["tasks", "task", "notifications", "dashboard"]));
  });
});
