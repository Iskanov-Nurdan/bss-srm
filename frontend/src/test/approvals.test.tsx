import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ApprovalCard, ApprovalItem } from "@/api/approvals";
import ApprovalsPage from "@/features/approvals/ApprovalsPage";
import ApprovalDetailPage from "@/features/approvals/ApprovalDetailPage";
import { user } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

const toastMock = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast: toastMock }));

const item = (over: Partial<ApprovalItem> = {}): ApprovalItem => ({
  id: "s1",
  instance_id: "i1",
  code: "refund_approval",
  title: "Возврат по платежу №12",
  object_type: "refund",
  object_id: "r1",
  department_id: null,
  step_key: "chief_accountant",
  step_status: "pending",
  instance_status: "running",
  initiator: user({ full_name: "Петрова Анна" }),
  due_at: "2026-12-20T10:00:00Z",
  is_overdue: false,
  created_at: "2026-12-10T09:00:00Z",
  my_decision: null,
  my_decided_at: null,
  ...over,
});

const card = (over: Partial<ApprovalCard> = {}): ApprovalCard => ({
  ...item(),
  context: { amount: "1500.50", currency: "KGS" },
  failure_reason: null,
  finished_at: null,
  permissions: { can_decide: true },
  steps: [
    {
      id: "s1",
      key: "chief_accountant",
      status: "pending",
      mode: "any",
      due_at: "2026-12-20T10:00:00Z",
      escalated_at: null,
      decided_at: null,
      assignees: [
        {
          user: user({ full_name: "Главный Бухгалтер" }),
          decision: null,
          comment: null,
          decided_at: null,
          is_escalation: false,
        },
      ],
    },
  ],
  history: [
    {
      id: "h1",
      event: "step_activated",
      step_id: "s1",
      actor: null,
      data: {},
      created_at: "2026-12-10T09:00:00Z",
    },
  ],
  ...over,
});

const errorBody = (code: string, message: string, details = {}) => ({ error: { code, message, details } });

beforeEach(() => {
  toastMock.success.mockClear();
  toastMock.error.mockClear();
});

describe("Мои согласования: список", () => {
  it("показывает ждущие решения и переключает вкладку на мои решения", async () => {
    const tabs: string[] = [];
    server.use(
      http.get(api("/approvals/"), ({ request }) => {
        const tab = new URL(request.url).searchParams.get("tab") ?? "pending";
        tabs.push(tab);
        if (tab === "decided") {
          return HttpResponse.json({
            count: 1,
            next: null,
            previous: null,
            results: [
              item({
                id: "s9",
                title: "Скидка по зачислению",
                my_decision: "approved",
                step_status: "approved",
                instance_status: "approved",
                my_decided_at: "2026-12-09T08:00:00Z",
              }),
            ],
          });
        }
        return HttpResponse.json({
          count: 1,
          next: null,
          previous: null,
          results: [item({ is_overdue: true })],
        });
      }),
    );
    renderApp(<ApprovalsPage />, { route: "/approvals", path: "/approvals" });
    expect((await screen.findAllByText("Возврат по платежу №12")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Просрочено").length).toBeGreaterThan(0);

    await userEvent.click(screen.getByRole("tab", { name: "Мои решения" }));
    expect((await screen.findAllByText("Скидка по зачислению")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Согласовано").length).toBeGreaterThan(0);
    expect(tabs).toContain("pending");
    expect(tabs).toContain("decided");
  });

  it("пустое состояние и ошибка загрузки", async () => {
    server.use(
      http.get(api("/approvals/"), () =>
        HttpResponse.json({ count: 0, next: null, previous: null, results: [] }),
      ),
    );
    const { unmount } = renderApp(<ApprovalsPage />, { route: "/approvals", path: "/approvals" });
    expect(await screen.findByText("Нет согласований, ждущих вашего решения")).toBeInTheDocument();
    unmount();

    server.use(
      http.get(api("/approvals/"), () =>
        HttpResponse.json(errorBody("server_error", "boom"), { status: 500 }),
      ),
    );
    renderApp(<ApprovalsPage />, { route: "/approvals", path: "/approvals" });
    expect(await screen.findByRole("button", { name: "Повторить" })).toBeInTheDocument();
  });
});

describe("Мои согласования: карточка и решения", () => {
  it("возврат без комментария не отправляется, с комментарием — отправляется", async () => {
    const sent: unknown[] = [];
    server.use(
      http.get(api("/approvals/s1/"), () => HttpResponse.json(card())),
      http.post(api("/approvals/s1/decide/"), async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          card({
            permissions: { can_decide: false },
            my_decision: "rejected",
            instance_status: "rejected",
            step_status: "rejected",
          }),
        );
      }),
    );
    renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    expect(await screen.findByRole("heading", { name: "Шаги согласования" })).toBeInTheDocument();
    expect(screen.getByText("Главный Бухгалтер")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Отклонить" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Отклонить согласование" }));
    expect(within(dialog).getByText("Укажите комментарий — он обязателен")).toBeInTheDocument();
    expect(sent).toHaveLength(0);

    await userEvent.type(within(dialog).getByLabelText(/Комментарий/), "Нет основания");
    await userEvent.click(within(dialog).getByRole("button", { name: "Отклонить согласование" }));
    await waitFor(() => expect(sent).toEqual([{ decision: "reject", comment: "Нет основания" }]));
    await waitFor(() => expect(toastMock.success).toHaveBeenCalledWith("Решение сохранено"));
  });

  it("при 409 показывает «Решение уже принято» и обновляет карточку", async () => {
    let getCount = 0;
    server.use(
      http.get(api("/approvals/s1/"), () => {
        getCount += 1;
        return HttpResponse.json(getCount === 1 ? card() : card({ permissions: { can_decide: false } }));
      }),
      http.post(api("/approvals/s1/decide/"), () =>
        HttpResponse.json(errorBody("invalid_state", "Шаг уже закрыт"), { status: 409 }),
      ),
    );
    renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    await userEvent.click(await screen.findByRole("button", { name: "Согласовать" }));
    await waitFor(() => expect(toastMock.error).toHaveBeenCalledWith("Решение уже принято"));
    await waitFor(() => expect(getCount).toBeGreaterThanOrEqual(2));
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Согласовать" })).not.toBeInTheDocument(),
    );
  });

  it("увольнение показывается понятно и не ведёт на объект", async () => {
    server.use(
      http.get(api("/approvals/s1/"), () =>
        HttpResponse.json(
          card({
            code: "offboarding_approval",
            title: "Увольнение: Иванов Иван",
            object_type: "checklist_run",
            context: { user_id: "u-secret", ends_on: "2026-12-31" },
          }),
        ),
      ),
    );
    renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    expect(await screen.findByRole("heading", { name: "Увольнение: Иванов Иван" })).toBeInTheDocument();
    expect(screen.getByText(/Согласование увольнения/)).toBeInTheDocument();
    expect(screen.getByText("31.12.2026")).toBeInTheDocument();
    expect(screen.getByText("Шаг начат")).toBeInTheDocument();
    expect(screen.queryByText("u-secret")).not.toBeInTheDocument();
    expect(screen.getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(["/approvals"]);
  });

  it("скрывает кнопки решений, если нет права can_decide", async () => {
    server.use(
      http.get(api("/approvals/s1/"), () => HttpResponse.json(card({ permissions: { can_decide: false } }))),
    );
    renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    expect(await screen.findByRole("heading", { name: "Шаги согласования" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Согласовать" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Отклонить" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Вернуть" })).not.toBeInTheDocument();
  });

  it("404 и 403 при открытии карточки показывают понятное состояние", async () => {
    server.use(
      http.get(api("/approvals/s1/"), () => HttpResponse.json(errorBody("not_found", "x"), { status: 404 })),
    );
    const { unmount } = renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    expect(await screen.findByText("Согласование не найдено")).toBeInTheDocument();
    unmount();

    server.use(
      http.get(api("/approvals/s1/"), () => HttpResponse.json(errorBody("forbidden", "x"), { status: 403 })),
    );
    renderApp(<ApprovalDetailPage />, { route: "/approvals/s1", path: "/approvals/:id" });
    expect(await screen.findByText("Нет доступа к этому согласованию")).toBeInTheDocument();
  });
});
