import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import TaskDetailPage from "@/features/tasks/TaskDetailPage";
import { deadlineReasonError } from "@/features/tasks/schema";
import { makeTask } from "./factories";
import { server } from "./server";
import { renderApp } from "./utils";

const base = "*/api/v1";
const empty = { count: 0, next: null, previous: null, results: [] };

function mockTask(task = makeTask()) {
  server.use(
    http.get(`${base}/tasks/t1/`, () => HttpResponse.json(task)),
    http.get(`${base}/tasks/t1/comments/`, () => HttpResponse.json(empty)),
    http.get(`${base}/tasks/t1/history/`, () => HttpResponse.json(empty)),
  );
}
const open = () => renderApp(<TaskDetailPage />, { route: "/tasks/task/t1", path: "/tasks/task/:id" });

describe("TaskDetailPage: кнопки по allowed_transitions", () => {
  it("рисует только разрешённые действия, без лишних", async () => {
    mockTask();
    open();
    const group = await screen.findByRole("group", { name: "Действия с задачей" });
    expect(within(group).getByRole("button", { name: "Отправить на проверку" })).toBeInTheDocument();
    expect(within(group).getByRole("button", { name: "Приостановить" })).toBeInTheDocument();
    expect(within(group).queryByRole("button", { name: "Принять" })).toBeNull();
    expect(within(group).queryByRole("button", { name: /Назначить/ })).toBeNull(); // can_assign=false
    expect(within(group).queryByRole("button", { name: "Удалить" })).toBeNull(); // can_delete=false
  });

  it("действие без причины уходит сразу, с expected_status", async () => {
    mockTask();
    let body: unknown;
    server.use(
      http.post(`${base}/tasks/t1/transition/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(makeTask({ status: "on_review" }));
      }),
    );
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Отправить на проверку" }));
    await waitFor(() => expect(body).toEqual({ action: "submit", expected_status: "in_progress" }));
  });

  it("requires_reason: без причины запрос не отправляется, с причиной — отправляется", async () => {
    mockTask();
    let calls = 0;
    let body: { reason?: string } = {};
    server.use(
      http.post(`${base}/tasks/t1/transition/`, async ({ request }) => {
        calls += 1;
        body = (await request.json()) as { reason?: string };
        return HttpResponse.json(makeTask({ status: "paused" }));
      }),
    );
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Приостановить" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Приостановить" }));
    expect(await within(dialog).findByText("Обязательное поле")).toBeInTheDocument();
    expect(calls).toBe(0);
    await userEvent.type(within(dialog).getByLabelText(/Причина/), "Ждём документы");
    await userEvent.click(within(dialog).getByRole("button", { name: "Приостановить" }));
    await waitFor(() => expect(calls).toBe(1));
    expect(body.reason).toBe("Ждём документы");
  });

  it("approve: модалка оценки качества", async () => {
    mockTask(makeTask({ status: "on_review", allowed_transitions: [{ action: "approve", to_status: "done", requires_reason: false, accepts_quality_score: true }] }));
    let body: Record<string, unknown> = {};
    server.use(http.post(`${base}/tasks/t1/transition/`, async ({ request }) => { body = (await request.json()) as Record<string, unknown>; return HttpResponse.json(makeTask({ status: "done" })); }));
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Принять" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Оценка качества"), "5");
    await userEvent.click(within(dialog).getByRole("button", { name: "Принять" }));
    await waitFor(() => expect(body.quality_score).toBe(5));
  });

  it("поля проверки скрыты в форме, если can_edit_review_settings=false", async () => {
    mockTask(makeTask({ permissions: { ...makeTask().permissions, can_edit_review_settings: false } }));
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Редактировать" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByText("Требуется проверка")).toBeNull();
    expect(within(dialog).queryByText("Проверяющий")).toBeNull();
  });
});

describe("форма редактирования задачи: смена дедлайна", () => {
  it("deadlineReasonError: причина обязательна только при смене существующего дедлайна", () => {
    expect(deadlineReasonError(true, true, "")).toBeTruthy();
    expect(deadlineReasonError(true, true, "  ")).toBeTruthy();
    expect(deadlineReasonError(true, true, "Нужна")).toBeNull();
    expect(deadlineReasonError(true, false, "")).toBeNull();
    expect(deadlineReasonError(false, true, "")).toBeNull();
    expect(deadlineReasonError(true, true, "x".repeat(1001))).toBeTruthy();
  });

  it("без причины PATCH не отправляется; ошибки с точечными путями попадают в поля", async () => {
    mockTask();
    let patched: Record<string, unknown> | null = null;
    let attempt = 0;
    server.use(
      http.patch(`${base}/tasks/t1/`, async ({ request }) => {
        attempt += 1;
        patched = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({ error: { code: "validation_error", message: "Проверьте данные", details: { title: ["Серверная ошибка заголовка"] } } }, { status: 400 });
      }),
    );
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Редактировать" }));
    const dialog = await screen.findByRole("dialog");
    const deadline = within(dialog).getByLabelText(/Дедлайн/);
    await userEvent.clear(deadline);
    await userEvent.type(deadline, "2026-12-25T10:00");
    await userEvent.click(within(dialog).getByRole("button", { name: "Сохранить" }));
    expect(await within(dialog).findByText("Обязательное поле")).toBeInTheDocument();
    expect(attempt).toBe(0);
    await userEvent.type(within(dialog).getByLabelText(/Причина переноса срока/), "Сдвинули");
    await userEvent.click(within(dialog).getByRole("button", { name: "Сохранить" }));
    await waitFor(() => expect(attempt).toBe(1));
    expect(patched).toMatchObject({ deadline_change_reason: "Сдвинули", expected_updated_at: "2026-12-06T09:00:00Z" });
    expect(await within(dialog).findByText("Серверная ошибка заголовка")).toBeInTheDocument();
  });
});
