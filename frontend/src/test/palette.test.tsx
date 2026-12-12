import { beforeEach, describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { Route, Routes, useLocation } from "react-router-dom";
import { CommandPalette } from "@/components/CommandPalette";
import { useUiStore } from "@/stores/ui";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, renderApp } from "./utils";

const Where = () => <p data-testid="where">{useLocation().pathname + useLocation().search}</p>;
const ui = (
  <>
    <CommandPalette />
    <Routes>
      <Route path="*" element={<Where />} />
    </Routes>
  </>
);
const me = (permissions: PermissionCode[]) => makeMe({ permissions });

beforeEach(() => {
  useUiStore.setState({ searchOpen: true });
  server.use(
    http.get(api("/search/"), ({ request }) => {
      const q = new URL(request.url).searchParams.get("q");
      if (q === "ничего")
        return HttpResponse.json({
          tasks: { total: 0, items: [] },
          documents: { total: 0, items: [] },
          users: null,
        });
      return HttpResponse.json({
        tasks: {
          total: 1,
          items: [
            {
              id: "t1",
              number: 7,
              title: "Сверка актов",
              status: "new",
              department: { id: "d1", name: "Бух", code: "acc" },
            },
          ],
        },
        documents: { total: 0, items: [] },
        users: null,
      });
    }),
  );
});

describe("CommandPalette", () => {
  it("без запроса показывает разделы по правам", () => {
    renderApp(ui, { me: me(["reports.view"]) });
    const list = screen.getByRole("listbox");
    expect(within(list).getByRole("option", { name: /Отчёты/ })).toBeInTheDocument();
    expect(within(list).queryByRole("option", { name: /Аудит/ })).toBeNull();
    expect(within(list).queryByRole("option", { name: /Сотрудники/ })).toBeNull();
  });

  it("фильтрует разделы и открывает по Enter", async () => {
    const user = userEvent.setup();
    renderApp(ui, { me: me([]) });
    await user.type(screen.getByRole("combobox"), "kanb");
    expect(screen.getAllByRole("option")).toHaveLength(1);
    await user.keyboard("{Enter}");
    expect(screen.getByTestId("where")).toHaveTextContent("/tasks/kanban");
    expect(useUiStore.getState().searchOpen).toBe(false);
  });

  it("стрелки перемещают выделение, aria-activedescendant следует за ним", async () => {
    const user = userEvent.setup();
    renderApp(ui, { me: me([]) });
    const input = screen.getByRole("combobox");
    const opts = screen.getAllByRole("option");
    expect(opts[0]).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getAllByRole("option")[2]).toHaveAttribute("aria-selected", "true");
    expect(input.getAttribute("aria-activedescendant")).toBe(screen.getAllByRole("option")[2].id);
    await user.keyboard("{End}");
    expect(screen.getAllByRole("option").at(-1)).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Home}{ArrowUp}");
    expect(screen.getAllByRole("option")[0]).toHaveAttribute("aria-selected", "true");
  });

  it("поиск по /search/: результаты ниже разделов, переход по клику", async () => {
    const user = userEvent.setup();
    renderApp(ui, { me: me([]) });
    await user.type(screen.getByRole("combobox"), "акт");
    const hit = await screen.findByRole("option", { name: /Сверка актов/ });
    await user.click(hit);
    expect(screen.getByTestId("where")).toHaveTextContent("/tasks/task/t1");
  });

  it("пустой результат и ошибка поиска", async () => {
    const user = userEvent.setup();
    renderApp(ui, { me: me([]) });
    await user.type(screen.getByRole("combobox"), "ничего");
    expect(await screen.findByText("Ничего не найдено")).toBeInTheDocument();
  });

  it("ошибка API показывается, разделы остаются", async () => {
    server.use(
      http.get(api("/search/"), () =>
        HttpResponse.json({ error: { code: "x", message: "x", details: {} } }, { status: 500 }),
      ),
    );
    const user = userEvent.setup();
    renderApp(ui, { me: me([]) });
    await user.type(screen.getByRole("combobox"), "задач");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getAllByRole("option").length).toBeGreaterThan(0);
  });

  it("Esc закрывает", async () => {
    renderApp(ui, { me: me([]) });
    await userEvent.keyboard("{Escape}");
    expect(useUiStore.getState().searchOpen).toBe(false);
  });
});
