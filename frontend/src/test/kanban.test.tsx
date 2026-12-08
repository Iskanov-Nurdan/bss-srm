import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import KanbanPage from "@/features/tasks/KanbanPage";
import { canDropTo, moveCard } from "@/features/tasks/kanban-utils";
import type { TaskBoard, TaskBoardItem } from "@/api/types";
import { makeTask } from "./factories";
import { server } from "./server";
import { renderApp } from "./utils";

const base = "*/api/v1";
const card = (over: Partial<TaskBoardItem> = {}): TaskBoardItem => ({
  ...makeTask(),
  allowed_transitions: [{ action: "submit", to_status: "on_review", requires_reason: false, accepts_quality_score: false }],
  ...over,
});
const board = (): TaskBoard => ({
  done_since: "2026-11-23T00:00:00Z",
  columns: [
    { status: "new", count: 0, results: [] },
    { status: "assigned", count: 0, results: [] },
    { status: "in_progress", count: 1, results: [card()] },
    { status: "on_review", count: 0, results: [] },
    { status: "done", count: 0, results: [] },
  ],
});

describe("kanban-utils", () => {
  it("canDropTo: допустима только колонка с to_status из allowed_transitions", () => {
    const c = card();
    expect(canDropTo(c, "on_review")).toBe(true);
    expect(canDropTo(c, "done")).toBe(false);
    expect(canDropTo(c, "in_progress")).toBe(false);
  });
  it("moveCard переносит карточку и правит счётчики", () => {
    const moved = moveCard(board(), "t1", "on_review");
    expect(moved.columns.find((c) => c.status === "in_progress")).toMatchObject({ count: 0, results: [] });
    expect(moved.columns.find((c) => c.status === "on_review")).toMatchObject({ count: 1 });
  });
});

describe("KanbanPage", () => {
  const dt = { setData: () => {}, effectAllowed: "" };

  it("drop в колонку без подходящего to_status не вызывает API", async () => {
    let transitions = 0;
    server.use(
      http.get(`${base}/tasks/board/`, () => HttpResponse.json(board())),
      http.post(`${base}/tasks/t1/transition/`, () => {
        transitions += 1;
        return HttpResponse.json(makeTask());
      }),
    );
    renderApp(<KanbanPage />, { route: "/tasks/kanban" });
    const el = await screen.findByTestId("card-t1");
    fireEvent.dragStart(el, { dataTransfer: dt });
    fireEvent.drop(screen.getByTestId("col-done"), { dataTransfer: dt });
    fireEvent.dragEnd(el);
    await new Promise((r) => setTimeout(r, 100));
    expect(transitions).toBe(0);
  });

  it("drop в допустимую колонку вызывает transition", async () => {
    let body: unknown;
    server.use(
      http.get(`${base}/tasks/board/`, () => HttpResponse.json(board())),
      http.post(`${base}/tasks/t1/transition/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(makeTask({ status: "on_review" }));
      }),
    );
    renderApp(<KanbanPage />, { route: "/tasks/kanban" });
    const el = await screen.findByTestId("card-t1");
    fireEvent.dragStart(el, { dataTransfer: dt });
    fireEvent.drop(screen.getByTestId("col-on_review"), { dataTransfer: dt });
    await waitFor(() => expect(body).toMatchObject({ action: "submit", expected_status: "in_progress" }));
  });

  it("подпись «Показано N из count» и кнопка «Показать ещё»", async () => {
    server.use(
      http.get(`${base}/tasks/board/`, () => HttpResponse.json({ ...board(), columns: board().columns.map((c) => (c.status === "in_progress" ? { ...c, count: 80 } : c)) })),
    );
    renderApp(<KanbanPage />, { route: "/tasks/kanban" });
    const col = await screen.findByTestId("col-in_progress");
    expect(within(col).getByText("Показано 1 из 80")).toBeInTheDocument();
    expect(within(col).getByRole("button", { name: "Показать ещё" })).toBeInTheDocument();
  });
});
