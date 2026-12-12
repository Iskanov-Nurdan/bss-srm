import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import LessonsPage from "@/features/lessons/LessonsPage";
import LessonDetailPage from "@/features/lessons/LessonDetailPage";
import { usePageActionStore } from "@/app/pageAction";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, renderApp } from "./utils";

const scoped = (...p: PermissionCode[]) => makeMe({ permissions: [], scoped_permissions: p });
const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });
const lesson = (over = {}) => ({
  id: "l1",
  group: { id: "g1", name: "ENG-1" },
  schedule_id: null,
  starts_at: "2026-01-12T12:00:00Z",
  ends_at: "2026-01-12T13:30:00Z",
  room: null,
  teacher: { id: "t1", full_name: "Ким Анна" },
  substitute_for: null,
  topic: "Past Simple",
  status: "planned",
  cancel_reason: null,
  rescheduled_from_id: null,
  held_at: null,
  ...over,
});
const detail = (me = scoped("education.lessons.view", "education.lessons.update")) =>
  renderApp(<LessonDetailPage />, { route: "/education/lessons/lesson/l1", path: "/education/lessons/lesson/:id", me });

beforeEach(() => usePageActionStore.getState().clear());

describe("Список занятий", () => {
  it("по умолчанию запрашивает ограниченный период; без права создавать действия нет", async () => {
    let query = new URLSearchParams();
    server.use(
      http.get(api("/lessons/"), ({ request }) => {
        query = new URL(request.url).searchParams;
        return HttpResponse.json(page([lesson()]));
      }),
    );
    renderApp(<LessonsPage />, { me: scoped("education.lessons.view") });
    expect((await screen.findAllByText("ENG-1")).length).toBeGreaterThan(0);
    expect(query.get("date_from")).toMatch(/^\d{4}-\d\d-\d\d$/);
    expect(query.get("date_to")! > query.get("date_from")!).toBe(true);
    expect(screen.queryByRole("button", { name: "Добавить занятие" })).toBeNull();
    expect(usePageActionStore.getState().action).toBeFalsy();
  });
});

describe("Карточка занятия", () => {
  it("начавшееся запланированное: проведение отправляет тему", async () => {
    let body: unknown;
    server.use(
      http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson())),
      http.post(api("/lessons/l1/hold/"), async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(lesson({ status: "held" }));
      }),
    );
    detail();
    await userEvent.click(await screen.findByRole("button", { name: "Провести занятие" }));
    await userEvent.click(screen.getAllByRole("button", { name: "Провести занятие" }).at(-1)!);
    await waitFor(() => expect(body).toEqual({ topic: "Past Simple" }));
  });

  it("отмена без причины не отправляется", async () => {
    let calls = 0;
    server.use(
      http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson())),
      http.post(api("/lessons/l1/cancel/"), () => (calls++, HttpResponse.json(lesson({ status: "cancelled" })))),
    );
    detail();
    await userEvent.click(await screen.findByRole("button", { name: "Отменить занятие" }));
    await userEvent.click(screen.getAllByRole("button", { name: "Отменить занятие" }).at(-1)!);
    expect(await screen.findByText("Обязательное поле")).toBeInTheDocument();
    expect(calls).toBe(0);
  });

  it("будущее занятие нельзя провести; отменённое не имеет действий", async () => {
    server.use(http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson({ starts_at: "2999-01-01T10:00:00Z", ends_at: "2999-01-01T11:00:00Z" }))));
    const first = detail();
    await screen.findByRole("button", { name: "Перенести" });
    expect(screen.queryByRole("button", { name: "Провести занятие" })).toBeNull();
    first.unmount();
    server.use(http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson({ status: "cancelled", cancel_reason: "Болезнь" }))));
    detail();
    expect(await screen.findByText("Болезнь")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Перенести" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Изменить тему" })).toBeNull();
  });
});
