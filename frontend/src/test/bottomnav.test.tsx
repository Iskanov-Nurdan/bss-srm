import { describe, expect, it, beforeEach } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { Upload } from "lucide-react";
import { BottomNav } from "@/app/BottomNav";
import { Fab, useFabAction } from "@/app/Fab";
import { usePageAction, usePageActionStore } from "@/app/pageAction";
import { useUiStore } from "@/stores/ui";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, renderApp } from "./utils";

beforeEach(() => {
  server.use(http.get(api("/tasks/"), () => HttpResponse.json({ count: 0, next: null, previous: null, results: [] })));
  usePageActionStore.getState().clear();
  useUiStore.setState({ taskDialogOpen: false });
});

const me = (perms: PermissionCode[]) => makeMe({ permissions: perms });

describe("BottomNav", () => {
  it("подсвечивает пункт по маршруту, включая вложенные", () => {
    renderApp(<BottomNav />, { route: "/tasks/task/123", me: me(["tasks.create"]) });
    const nav = screen.getByRole("navigation", { name: "Основная навигация" });
    expect(within(nav).getByRole("link", { name: "Задачи" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Главная" })).not.toHaveAttribute("aria-current");
    expect(within(nav).getByRole("button", { name: "Ещё" })).not.toHaveAttribute("aria-current");
  });

  it("раздел из «Ещё» подсвечивает «Ещё»", () => {
    renderApp(<BottomNav />, { route: "/settings", me: me([]) });
    const nav = screen.getByRole("navigation", { name: "Основная навигация" });
    expect(within(nav).getByRole("button", { name: "Ещё" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).queryAllByRole("link").filter((l) => l.getAttribute("aria-current"))).toHaveLength(0);
  });

  it("«Ещё» открывает sheet с остальными разделами; пункты скрываются по правам", async () => {
    const user = userEvent.setup();
    renderApp(<BottomNav />, { route: "/dashboard", me: me(["reports.view"]) });
    await user.click(screen.getByRole("button", { name: "Ещё" }));
    const sheet = await screen.findByRole("dialog");
    for (const name of ["Kanban", "Просрочено", "Отделы", "Отчёты", "Уведомления", "Настройки"]) {
      expect(within(sheet).getByRole("link", { name: new RegExp(name) })).toBeInTheDocument();
    }
    expect(within(sheet).queryByRole("link", { name: /Аудит/ })).toBeNull();
    expect(within(sheet).queryByRole("link", { name: /Сотрудники/ })).toBeNull();
    expect(within(sheet).getByRole("button", { name: "Выйти" })).toBeInTheDocument();
  });

  it("директор видит Аудит и Сотрудники в «Ещё»", async () => {
    const user = userEvent.setup();
    renderApp(<BottomNav />, { route: "/dashboard", me: me(["audit.view", "users.view", "reports.view"]) });
    await user.click(screen.getByRole("button", { name: "Ещё" }));
    const sheet = await screen.findByRole("dialog");
    expect(within(sheet).getByRole("link", { name: /Аудит/ })).toBeInTheDocument();
    expect(within(sheet).getByRole("link", { name: /Сотрудники/ })).toBeInTheDocument();
  });
});

function FabHost() {
  const action = useFabAction();
  return <Fab action={action} />;
}
function PageWithAction({ onClick }: { onClick: () => void }) {
  usePageAction({ icon: Upload, label: "Загрузить документ", onClick });
  return <FabHost />;
}
function PageNoAction() {
  usePageAction(null);
  return <FabHost />;
}

describe("FAB", () => {
  it("по умолчанию — «Создать задачу» при наличии права, открывает диалог", async () => {
    const user = userEvent.setup();
    renderApp(<FabHost />, { me: me(["tasks.create"]) });
    await user.click(screen.getByRole("button", { name: "Создать задачу" }));
    expect(useUiStore.getState().taskDialogOpen).toBe(true);
  });

  it("не рендерится без права создавать задачи", () => {
    renderApp(<FabHost />, { me: me([]) });
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("вызывает действие страницы", async () => {
    const user = userEvent.setup();
    let called = 0;
    renderApp(<PageWithAction onClick={() => called++} />, { me: me(["tasks.create"]) });
    await user.click(screen.getByRole("button", { name: "Загрузить документ" }));
    expect(called).toBe(1);
    expect(useUiStore.getState().taskDialogOpen).toBe(false);
  });

  it("страница без действия (null) скрывает FAB, при уходе регистрация снимается", () => {
    const { unmount } = renderApp(<PageNoAction />, { me: me(["tasks.create"]) });
    expect(screen.queryByRole("button")).toBeNull();
    unmount();
    expect(usePageActionStore.getState().action).toBeUndefined();
    renderApp(<FabHost />, { me: me(["tasks.create"]) });
    expect(screen.getByRole("button", { name: "Создать задачу" })).toBeInTheDocument();
  });
});
