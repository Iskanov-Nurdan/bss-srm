import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import LessonsPage from "@/features/lessons/LessonsPage";
import LessonDetailPage from "@/features/lessons/LessonDetailPage";
import GroupGradesPage from "@/features/lessons/GroupGradesPage";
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

describe("Посещаемость", () => {
  const sheet = {
    lesson: lesson(),
    records: [
      { enrollment_id: "e1", student: { id: "s1", full_name: "Асанова Айгуль" }, status: "late", note: "пробки" },
      { enrollment_id: "e2", student: { id: "s2", full_name: "Беков Нур" }, status: null, note: "" },
      { enrollment_id: "e3", student: { id: "s3", full_name: "Ли Дана" }, status: null, note: "" },
    ],
  };
  const me = () => scoped("education.lessons.view", "education.attendance.view", "education.attendance.update");

  it("отправляет только изменённые отметки и не затирает сохранённые", async () => {
    let body: unknown;
    server.use(
      http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson())),
      http.get(api("/lessons/l1/attendance/"), () => HttpResponse.json(sheet)),
      http.put(api("/lessons/l1/attendance/"), async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(sheet);
      }),
    );
    detail(me());
    await screen.findByText("Отмечено 1 из 3");
    await userEvent.click(within(screen.getByRole("radiogroup", { name: "Беков Нур" })).getByRole("radio", { name: "Не был" }));
    await userEvent.click(screen.getByRole("button", { name: "Остальные присутствуют" }));
    await userEvent.click(screen.getByRole("button", { name: "Сохранить посещаемость" }));
    await waitFor(() =>
      expect(body).toEqual({
        records: [
          { enrollment_id: "e2", status: "absent", note: "" },
          { enrollment_id: "e3", status: "present", note: "" },
        ],
      }),
    );
  });

  it("без права изменения отметки только читаются", async () => {
    server.use(
      http.get(api("/lessons/l1/"), () => HttpResponse.json(lesson())),
      http.get(api("/lessons/l1/attendance/"), () => HttpResponse.json(sheet)),
    );
    detail(scoped("education.lessons.view", "education.attendance.view"));
    await screen.findByText("Отмечено 1 из 3");
    expect(screen.getAllByRole("radio").every((r) => (r as HTMLButtonElement).disabled)).toBe(true);
    expect(screen.queryByRole("button", { name: "Сохранить посещаемость" })).toBeNull();
  });
});

describe("Оценки группы", () => {
  it("исправление требует причину и отправляет lock_version", async () => {
    let body: unknown;
    server.use(
      http.get(api("/groups/g1/"), () => HttpResponse.json({ id: "g1", name: "ENG-1" })),
      http.get(api("/groups/g1/students/"), () =>
        HttpResponse.json([{ id: "e1", student: { id: "s1", full_name: "Асанова Айгуль" }, status: "active" }]),
      ),
      http.get(api("/assessments/"), () => HttpResponse.json(page([{ id: "a1", title: "Тест 1", max_score: "100.000", status: "draft" }]))),
      http.get(api("/assessments/a1/grades/"), () =>
        HttpResponse.json({ assessment: {}, grades: [{ id: "gr1", enrollment_id: "e1", score: "70.000", mark: "", comment: "", lock_version: 2 }] }),
      ),
      http.put(api("/assessments/a1/grades/"), async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({});
      }),
    );
    renderApp(<GroupGradesPage />, {
      route: "/education/groups/group/g1/grades",
      path: "/education/groups/group/:id/grades",
      me: scoped("education.grades.view", "education.grades.create", "education.grades.update"),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Исправить" }));
    const score = screen.getByLabelText(/Балл/);
    await userEvent.clear(score);
    await userEvent.type(score, "85");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(await screen.findByText("Обязательное поле")).toBeInTheDocument();
    expect(body).toBeUndefined();
    await userEvent.type(screen.getByLabelText(/Причина/), "Пересчёт");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    await waitFor(() => expect(body).toEqual({ grades: [{ enrollment_id: "e1", score: "85", mark: "", comment: "", lock_version: 2, reason: "Пересчёт" }] }));
  });
});
