import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { Position } from "@/api/hr";
import type { PermissionCode } from "@/api/types";
import PositionsPage from "@/features/hr/PositionsPage";
import { makeMe, user } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

const toastMock = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast: toastMock }));

const position: Position = {
  id: "p1",
  title: "Бухгалтер",
  company_id: null,
  department_id: "d1",
  headcount: 1,
  filled: 2,
  note: null,
  is_active: true,
};
const hrUser = makeMe({
  permissions: ["hr.positions.view", "hr.positions.create", "hr.positions.update", "hr.positions.archive"] as PermissionCode[],
  visible_department_ids: [],
});
const errorBody = (code: string, message: string) => ({ error: { code, message, details: {} } });
const show = (me = hrUser) => {
  server.use(
    http.get(api("/positions/"), () => HttpResponse.json({ count: 1, next: null, previous: null, results: [position] })),
    http.get(api("/departments/"), () => HttpResponse.json([{ id: "d1", name: "Бухгалтерия", code: "acc", is_active: true }])),
    http.get(api("/companies/"), () => HttpResponse.json([])),
    http.get(api("/users/lookup/"), () => HttpResponse.json([user({ id: "u7", full_name: "Сидоров Семён" })])),
  );
  return renderApp(<PositionsPage />, { route: "/hr/positions", path: "/hr/positions", me });
};

describe("Штатное расписание", () => {
  it("занятость, превышение штата и действия по правам", async () => {
    const { unmount } = show();
    expect(await screen.findByText("Занято 2 из 1")).toBeInTheDocument();
    expect(screen.getByText("Сверх штата")).toBeInTheDocument();
    // HR видит всю организацию, хотя visible_department_ids пуст
    expect(await screen.findByRole("option", { hidden: true, name: "Бухгалтерия" })).toBeInTheDocument();
    unmount();

    show(makeMe({ permissions: ["hr.positions.view"] as PermissionCode[] }));
    await screen.findByText("Занято 2 из 1");
    for (const name of ["Назначить", "Снять", "Изменить", "Удалить", "Добавить должность"])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  });

  it("назначение с превышением штата предупреждает", async () => {
    const sent: unknown[] = [];
    server.use(
      http.post(api("/positions/p1/assign/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({ ...position, filled: 3, warnings: ["over_headcount"] });
      }),
    );
    show();
    await userEvent.click(await screen.findByRole("button", { name: "Назначить" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByRole("combobox", { name: /Сотрудник/ }), "Сид");
    await userEvent.click(await within(dialog).findByRole("option", { name: /Сидоров/ }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Назначить" }));
    await waitFor(() => expect(sent).toEqual([{ user_id: "u7" }]));
    await waitFor(() =>
      expect(toastMock.success).toHaveBeenCalledWith("Сотрудник назначен, но штатные единицы превышены"),
    );
  });

  it("занятую должность удалить нельзя: ошибка остаётся в диалоге", async () => {
    server.use(
      http.delete(api("/positions/p1/"), () =>
        HttpResponse.json(errorBody("position_in_use", "На должности есть сотрудники."), { status: 409 }),
      ),
    );
    show();
    await userEvent.click(await screen.findByRole("button", { name: "Удалить" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Удалить" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("На должности есть сотрудники.");
  });
});
