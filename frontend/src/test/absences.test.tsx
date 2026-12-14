import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { AbsenceRequest } from "@/api/workforce";
import MyAbsencesPage from "@/features/workforce/MyAbsencesPage";
import AbsencesPage from "@/features/workforce/AbsencesPage";
import { makeMe, user } from "./factories";
import { server } from "./server";
import { api, pickOption, renderApp } from "./utils";

const balance = {
  year: 2026,
  entitled_days: 28,
  is_default: true,
  used_days: 10,
  pending_days: 5,
  remaining_days: 18,
};

const absence = (over: Partial<AbsenceRequest> = {}): AbsenceRequest => ({
  id: "a1",
  user: user(),
  kind: "vacation",
  start_date: "2026-07-01",
  end_date: "2026-07-05",
  days: 5,
  comment: "На море",
  status: "pending",
  created_by: null,
  decided_by: null,
  decided_at: null,
  decision_comment: "",
  created_at: "2026-06-01T10:00:00Z",
  can_decide: false,
  can_cancel: true,
  ...over,
});

describe("Мои отсутствия", () => {
  it("показывает остаток отпуска и отправляет заявку", async () => {
    const sent: unknown[] = [];
    server.use(
      http.get(api("/absences/balance/"), () => HttpResponse.json(balance)),
      http.get(api("/absences/"), () => HttpResponse.json([absence()])),
      http.post(api("/absences/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(absence({ id: "a2", kind: "sick" }), { status: 201 });
      }),
    );
    renderApp(<MyAbsencesPage />, { route: "/me/absences" });
    expect(await screen.findByText("Отпуск за 2026 год")).toBeInTheDocument();
    const remaining = screen.getAllByText("Осталось")[0].closest("div")!;
    expect(within(remaining).getByText("18")).toBeInTheDocument();
    expect((await screen.findAllByText("На море")).length).toBeGreaterThan(0);

    await userEvent.click(screen.getAllByRole("button", { name: "Новая заявка" })[0]);
    const dialog = await screen.findByRole("dialog");
    await pickOption(within(dialog).getByLabelText(/Тип/), "Больничный");
    const start = within(dialog).getByLabelText(/^С/);
    const end = within(dialog).getByLabelText(/^По/);
    await userEvent.clear(start);
    await userEvent.type(start, "2026-07-10");
    await userEvent.clear(end);
    await userEvent.type(end, "2026-07-12");
    expect(within(dialog).getByText("Календарных дней: 3")).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Отправить на согласование" }));
    await vi.waitFor(() =>
      expect(sent).toEqual([{ kind: "sick", start_date: "2026-07-10", end_date: "2026-07-12", comment: "" }]),
    );
    await vi.waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("показывает ошибку сервера у поля", async () => {
    server.use(
      http.get(api("/absences/balance/"), () => HttpResponse.json(balance)),
      http.get(api("/absences/"), () => HttpResponse.json([])),
      http.post(api("/absences/"), () =>
        HttpResponse.json(
          {
            error: {
              code: "validation_error",
              message: "Ошибка",
              details: { end_date: ["Недостаточно дней отпуска: доступно 13, в заявке 20."] },
            },
          },
          { status: 400 },
        ),
      ),
    );
    renderApp(<MyAbsencesPage />, { route: "/me/absences" });
    expect(await screen.findByText("Заявок нет")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: "Новая заявка" })[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Отправить на согласование" }));
    expect(await within(dialog).findByText(/Недостаточно дней отпуска/)).toBeInTheDocument();
  });
});

describe("Отсутствия (руководитель)", () => {
  it("отказ требует причину и отправляет решение", async () => {
    const decided: unknown[] = [];
    server.use(
      http.get(api("/absences/"), () =>
        HttpResponse.json([
          absence({ can_decide: true, can_cancel: false, user: user({ full_name: "Петров Пётр" }) }),
        ]),
      ),
      http.post(api("/absences/a1/decide/"), async ({ request }) => {
        decided.push(await request.json());
        return HttpResponse.json(absence({ status: "rejected" }));
      }),
    );
    renderApp(<AbsencesPage />, {
      route: "/work/absences",
      me: makeMe({ permissions: ["absences.approve"], role_rank: 40 }),
    });
    const reject = (await screen.findAllByRole("button", { name: "Отклонить" }))[0];
    await userEvent.click(reject);
    const dialog = await screen.findByRole("dialog");
    const submit = within(dialog).getByRole("button", { name: "Отклонить" });
    await userEvent.click(submit);
    expect(within(dialog).getByRole("alert")).toBeInTheDocument();
    expect(decided).toHaveLength(0);
    await userEvent.type(within(dialog).getByLabelText(/Причина отказа/), "Сдача проекта");
    await userEvent.click(submit);
    await vi.waitFor(() => expect(decided).toEqual([{ approve: false, comment: "Сдача проекта" }]));
  });
});
