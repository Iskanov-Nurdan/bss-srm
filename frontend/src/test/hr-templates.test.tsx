import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { PermissionCode } from "@/api/types";
import TemplatesPage from "@/features/hr/TemplatesPage";
import { makeMe } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const me = makeMe({
  permissions: ["hr.onboarding.create", "hr.onboarding.update", "hr.offboarding.create"] as PermissionCode[],
});

describe("Шаблоны чек-листов", () => {
  it("новый шаблон: название пункта обязательно, порядок пунктов меняется", async () => {
    const sent: unknown[] = [];
    server.use(
      http.get(api("/checklist-templates/"), () => HttpResponse.json({ count: 0, next: null, previous: null, results: [] })),
      http.get(api("/departments/"), () => HttpResponse.json([])),
      http.post(api("/checklist-templates/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({}, { status: 201 });
      }),
    );
    renderApp(<TemplatesPage />, { route: "/hr/templates", path: "/hr/templates", me });
    await userEvent.click(await screen.findByRole("button", { name: "Добавить шаблон" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText(/Название шаблона/), "Приём IT");
    await userEvent.click(within(dialog).getByRole("button", { name: "Сохранить" }));
    expect(within(dialog).getByText("Обязательное поле")).toBeInTheDocument();
    expect(sent).toHaveLength(0);

    await userEvent.type(within(dialog).getByLabelText(/Что сделать/), "Первый");
    await userEvent.click(within(dialog).getByRole("button", { name: "Добавить пункт" }));
    await userEvent.type(within(dialog).getAllByLabelText(/Что сделать/)[1], "Второй");
    await userEvent.click(within(dialog).getByRole("button", { name: "Поднять пункт 2" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Сохранить" }));
    const item = (title: string) => ({ title, assignee_kind: "hr", is_blocking: false, action: "", due_offset_days: 0 });
    await waitFor(() =>
      expect(sent).toEqual([{ kind: "onboarding", title: "Приём IT", department_id: null, items: [item("Второй"), item("Первый")] }]),
    );
  });
});
