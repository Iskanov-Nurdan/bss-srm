import { beforeEach, describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { AppShell } from "@/app/AppShell";
import { visibleWorkspaces, workspaceForPath } from "@/app/nav";
import { useUiStore } from "@/stores/ui";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, renderApp } from "./utils";

const ids = (p: PermissionCode[]) => visibleWorkspaces(p).map((w) => w.id);

describe("workspaces: модель", () => {
  it("пространство видно, только если в нём есть доступный пункт", () => {
    expect(ids([])).toEqual(["my", "work", "staff"]);
    expect(ids(["reports.view"])).toContain("analytics");
    expect(ids(["audit.view"])).toContain("analytics");
  });
  it("каждый пункт NAV попадает ровно в одно пространство", () => {
    const all = [
      "users.view",
      "companies.manage",
      "schedules.manage",
      "reports.view",
      "audit.view",
      "checkpoints.display",
      "checkpoints.manage",
      "overtime.approve",
      "absences.approve",
      "timesheet.view",
    ] as PermissionCode[];
    const seen = visibleWorkspaces(all).flatMap((w) => w.groups.flatMap((g) => g.items.map((i) => i.id)));
    expect(new Set(seen).size).toBe(seen.length);
  });
  it("маршрут определяет пространство; неизвестный — null", () => {
    expect(workspaceForPath("/tasks/all", [])).toBe("work");
    expect(workspaceForPath("/work/shifts", ["schedules.manage"])).toBe("staff");
    expect(workspaceForPath("/settings", [])).toBe("my");
    expect(workspaceForPath("/tasks/task/1", [])).toBeNull();
  });
});

beforeEach(() => {
  useUiStore.setState({ workspace: null, searchOpen: false, sidebarCollapsed: false });
  server.use(
    http.get(api("/tasks/count/"), () => HttpResponse.json({ count: 0 })),
    http.get(api("/notifications/"), () =>
      HttpResponse.json({ count: 0, next: null, previous: null, results: [], unread_count: 0 }),
    ),
  );
});

describe("workspaces: сайдбар", () => {
  it("показывает пункты текущего пространства и переключает через меню", async () => {
    const user = userEvent.setup();
    renderApp(<AppShell>x</AppShell>, { route: "/tasks/all", me: makeMe({ permissions: ["reports.view"] }) });
    const nav = screen.getByRole("navigation", { name: "Главное меню" });
    expect(within(nav).getByRole("link", { name: /Все задачи/ })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: /Отчёты/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: /Рабочее пространство: Работа/ }));
    await user.click(await screen.findByRole("menuitem", { name: /Аналитика/ }));
    expect(
      within(screen.getByRole("navigation", { name: "Главное меню" })).getByRole("link", { name: /Отчёты/ }),
    ).toBeInTheDocument();
    expect(useUiStore.getState().workspace).toBe("analytics");
  });
});
