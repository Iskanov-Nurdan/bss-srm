import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ChecklistItem, ChecklistRun } from "@/api/hr";
import type { PermissionCode } from "@/api/types";
import { OffboardingRunPage, OnboardingRunPage } from "@/features/hr/RunDetailPage";
import { OffboardingPage, OnboardingPage } from "@/features/hr/RunsPage";
import { makeMe, user } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

const toastMock = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast: toastMock }));

const item = (over: Partial<ChecklistItem> = {}): ChecklistItem => ({
  id: "it1",
  order: 1,
  title: "Вернуть имущество",
  assignee_kind: "hr",
  assignee_id: null,
  is_blocking: true,
  action: "assets",
  due_on: "2026-12-20",
  done_at: null,
  done_by_id: null,
  note: null,
  ...over,
});

const run = (over: Partial<ChecklistRun> = {}): ChecklistRun => ({
  id: "r1",
  kind: "offboarding",
  status: "active",
  user_id: "u7",
  user_name: "Сидоров Семён",
  starts_on: "2026-12-12",
  ends_on: "2026-12-31",
  handover_to_id: null,
  approval_status: "approved",
  approved_by_id: null,
  access_revoked_at: null,
  completed_at: null,
  note: null,
  progress: { done: 0, total: 2 },
  items: [item(), item({ id: "it2", order: 2, title: "Отозвать доступы", action: "revoke_access", is_blocking: false })],
  ...over,
});

const director = makeMe({
  permissions: ["hr.offboarding.view", "hr.offboarding.create", "hr.offboarding.update"] as PermissionCode[],
});
const errorBody = (code: string, message: string, details = {}) => ({ error: { code, message, details } });
const show = (body: ChecklistRun, me = director) => {
  server.use(http.get(api("/checklist-runs/r1/"), () => HttpResponse.json(body)));
  return renderApp(<OffboardingRunPage />, { route: "/hr/offboarding/r1", path: "/hr/offboarding/:id", me });
};

beforeEach(() => {
  toastMock.success.mockClear();
  toastMock.error.mockClear();
});

describe("Увольнения", () => {
  it("список: сотрудник, дата ухода, согласование; кнопка запуска по праву", async () => {
    server.use(
      http.get(api("/checklist-runs/"), () =>
        HttpResponse.json({ count: 1, next: null, previous: null, results: [run({ approval_status: "pending" })] }),
      ),
    );
    const { unmount } = renderApp(<OffboardingPage />, { route: "/hr/offboarding", path: "/hr/offboarding", me: director });
    expect(await screen.findByRole("link", { name: "Сидоров Семён" })).toHaveAttribute("href", "/hr/offboarding/r1");
    expect(screen.getByText("Ждёт согласования")).toBeInTheDocument();
    expect(screen.getByText("31.12.2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Начать увольнение" })).toBeInTheDocument();
    unmount();

    renderApp(<OffboardingPage />, {
      route: "/hr/offboarding",
      path: "/hr/offboarding",
      me: makeMe({ permissions: ["hr.offboarding.view"] as PermissionCode[] }),
    });
    await screen.findByRole("link", { name: "Сидоров Семён" });
    expect(screen.queryByRole("button", { name: "Начать увольнение" })).not.toBeInTheDocument();
  });

  it("отзыв доступа требует подтверждения с именем", async () => {
    let calls = 0;
    server.use(
      http.post(api("/checklist-runs/r1/revoke-access/"), () => {
        calls += 1;
        return HttpResponse.json(run({ access_revoked_at: "2026-12-12T10:00:00Z" }));
      }),
    );
    show(run());
    await userEvent.click(await screen.findByRole("button", { name: "Отозвать доступ" }));
    const dialog = await screen.findByRole("dialog");
    const confirm = within(dialog).getByRole("button", { name: "Отозвать доступ" });
    expect(confirm).toBeDisabled();
    expect(calls).toBe(0);
    await userEvent.click(within(dialog).getByRole("checkbox", { name: /Сидоров Семён/ }));
    await userEvent.click(confirm);
    await waitFor(() => expect(calls).toBe(1));
    await waitFor(() => expect(toastMock.success).toHaveBeenCalledWith("Доступ отозван"));
  });

  it("ошибка завершения остаётся в диалоге вместе со списком пунктов", async () => {
    server.use(
      http.post(api("/checklist-runs/r1/complete/"), () =>
        HttpResponse.json(errorBody("assets_not_returned", "Имущество не возвращено.", { items: ["Вернуть ноутбук"] }), {
          status: 409,
        }),
      ),
    );
    show(run());
    await userEvent.click(await screen.findByRole("button", { name: "Завершить" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("checkbox"));
    await userEvent.click(within(dialog).getByRole("button", { name: "Завершить" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert).toHaveTextContent("Имущество не возвращено.");
    expect(alert).toHaveTextContent("Вернуть ноутбук");
  });

  it("до согласования нет отзыва и завершения; системный пункт нельзя отметить", async () => {
    show(run({ approval_status: "pending" }));
    expect(await screen.findByText(/ждёт решения директора/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Отозвать доступ" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Завершить" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Отметить выполненным" })).toHaveLength(1);
  });

  it("своё увольнение вести нельзя", async () => {
    show(run({ user_id: director.id }));
    await screen.findByRole("heading", { name: "Увольнение: Сидоров Семён" });
    expect(screen.queryByRole("button", { name: "Отозвать доступ" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Отменить чек-лист" })).not.toBeInTheDocument();
  });

  it("запуск: дата обязательна, уже запущенный чек-лист даёт ссылку", async () => {
    const sent: unknown[] = [];
    server.use(
      http.get(api("/checklist-runs/"), () => HttpResponse.json({ count: 0, next: null, previous: null, results: [] })),
      http.get(api("/checklist-templates/"), () => HttpResponse.json({ count: 0, next: null, previous: null, results: [] })),
      http.get(api("/users/lookup/"), () => HttpResponse.json([user({ id: "u7", full_name: "Сидоров Семён" })])),
      http.post(api("/checklist-runs/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(errorBody("checklist_exists", "Чек-лист уже запущен.", { run_id: "r9" }), { status: 409 });
      }),
    );
    renderApp(<OffboardingPage />, { route: "/hr/offboarding", path: "/hr/offboarding", me: director });
    await userEvent.click(await screen.findByRole("button", { name: "Начать увольнение" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Начать увольнение" }));
    expect(within(dialog).getAllByText("Обязательное поле")).toHaveLength(2);
    expect(sent).toHaveLength(0);

    await userEvent.type(within(dialog).getByRole("combobox", { name: /Сотрудник/ }), "Сид");
    await userEvent.click(await within(dialog).findByRole("option", { name: /Сидоров/ }));
    await userEvent.type(within(dialog).getByLabelText(/Последний рабочий день/), "2099-01-31");
    await userEvent.click(within(dialog).getByRole("button", { name: "Начать увольнение" }));
    expect(await within(dialog).findByRole("link", { name: "Открыть существующий чек-лист" })).toHaveAttribute(
      "href",
      "/hr/offboarding/r9",
    );
    expect(sent).toEqual([{ kind: "offboarding", user_id: "u7", ends_on: "2099-01-31" }]);
  });
});

describe("Приём", () => {
  const onboarding = run({
    kind: "onboarding",
    user_id: "u1",
    ends_on: null,
    approval_status: null,
    items: [item({ action: null, assignee_kind: "employee", title: "Пройти вводное обучение" })],
  });
  const employee = makeMe({ permissions: ["hr.onboarding.view"] as PermissionCode[] });

  it("сотрудник видит свой чек-лист без действий", async () => {
    server.use(
      http.get(api("/checklist-runs/"), ({ request }) => {
        expect(new URL(request.url).searchParams.get("kind")).toBe("onboarding");
        return HttpResponse.json({ count: 1, next: null, previous: null, results: [onboarding] });
      }),
    );
    const { unmount } = renderApp(<OnboardingPage />, { route: "/hr/onboarding", path: "/hr/onboarding", me: employee });
    expect(await screen.findByRole("heading", { name: "Моя адаптация" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Начать приём" })).not.toBeInTheDocument();
    unmount();

    server.use(http.get(api("/checklist-runs/r1/"), () => HttpResponse.json(onboarding)));
    renderApp(<OnboardingRunPage />, { route: "/hr/onboarding/r1", path: "/hr/onboarding/:id", me: employee });
    expect(await screen.findByText("Пройти вводное обучение")).toBeInTheDocument();
    for (const name of ["Завершить", "Изменить", "Отметить выполненным", "Отозвать доступ"])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  });

  it("HR закрывает пункт с примечанием", async () => {
    const sent: unknown[] = [];
    server.use(
      http.get(api("/checklist-runs/r1/"), () => HttpResponse.json(onboarding)),
      http.post(api("/checklist-runs/r1/items/it1/complete/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(onboarding);
      }),
    );
    const hrUser = makeMe({ id: "u5", permissions: ["hr.onboarding.view", "hr.onboarding.update"] as PermissionCode[] });
    renderApp(<OnboardingRunPage />, { route: "/hr/onboarding/r1", path: "/hr/onboarding/:id", me: hrUser });
    await userEvent.click(await screen.findByRole("button", { name: "Отметить выполненным" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Примечание"), "Готово");
    await userEvent.click(within(dialog).getByRole("button", { name: "Отметить выполненным" }));
    await waitFor(() => expect(sent).toEqual([{ note: "Готово" }]));
  });
});
