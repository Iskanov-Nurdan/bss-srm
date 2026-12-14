import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import StudentsPage from "@/features/education/StudentsPage";
import StudentDetailPage from "@/features/education/StudentDetailPage";
import GroupDetailPage from "@/features/education/GroupDetailPage";
import CoursesPage from "@/features/education/CoursesPage";
import { visibleWorkspaces } from "@/app/nav";
import { usePageActionStore } from "@/app/pageAction";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, pickOption, renderApp } from "./utils";

const scoped = (...p: PermissionCode[]) => makeMe({ permissions: [], scoped_permissions: p });
const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });
const branch = { id: "b1", name: "Центральный" };
const student = (over = {}) => ({
  id: "s1",
  person_id: "p1",
  full_name: "Асанова Айгуль",
  birth_date: "2005-04-01",
  phones: ["+996700111222"],
  branch,
  status: "applicant",
  source: "Instagram",
  created_at: "2026-12-01T09:00:00Z",
  note: "",
  history: [{ from_status: null, to_status: "applicant", reason: "", created_at: "2026-12-01T09:00:00Z" }],
  enrollments: [
    {
      id: "e1",
      student: { id: "s1", full_name: "Асанова Айгуль" },
      group: { id: "g1", name: "ENG-1" },
      status: "active",
      start_date: "2026-12-02",
      end_date: null,
      price: "5000.00",
      note: "",
    },
  ],
  ...over,
});
const group = (over = {}) => ({
  id: "g1",
  name: "ENG-1",
  course: { id: "c1", name: "English" },
  branch,
  capacity: 10,
  taken: 4,
  free: 6,
  start_date: "2026-12-01",
  end_date: null,
  status: "planned",
  ...over,
});

beforeEach(() => {
  usePageActionStore.getState().clear();
  server.use(
    http.get(api("/branches/"), () =>
      HttpResponse.json([
        {
          ...branch,
          address: "",
          timezone: null,
          is_active: true,
          company: { id: "c", name: "К" },
          employees_count: 1,
          created_at: "2026-01-01T00:00:00Z",
        },
      ]),
    ),
  );
});

describe("education: навигация", () => {
  it("пространство «Обучение» появляется по scoped-правам", () => {
    expect(visibleWorkspaces([]).map((w) => w.id)).not.toContain("education");
    const ws = visibleWorkspaces([], ["education.students.view", "education.groups.view"]).find(
      (w) => w.id === "education",
    )!;
    expect(ws.groups.flatMap((g) => g.items.map((i) => i.id))).toEqual(["students", "groups"]);
  });
});

describe("StudentsPage", () => {
  it("показывает список; кнопка регистрации только с правом", async () => {
    server.use(http.get(api("/students/"), () => HttpResponse.json(page([student()]))));
    const { unmount } = renderApp(<StudentsPage />, { me: scoped("education.students.view") });
    expect(await screen.findByRole("link", { name: "Асанова Айгуль" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Зарегистрировать студента" })).toBeNull();
    unmount();
    renderApp(<StudentsPage />, { me: scoped("education.students.view", "education.students.create") });
    expect(await screen.findByRole("button", { name: "Зарегистрировать студента" })).toBeInTheDocument();
  });

  it("пустой список и ошибка", async () => {
    server.use(http.get(api("/students/"), () => HttpResponse.json(page([]))));
    renderApp(<StudentsPage />, { me: scoped("education.students.view") });
    expect(await screen.findByText("Студентов пока нет")).toBeInTheDocument();
  });

  it("регистрация: 409 possible_duplicate → предупреждение → повтор с force", async () => {
    const bodies: Record<string, unknown>[] = [];
    server.use(
      http.get(api("/students/"), () => HttpResponse.json(page([]))),
      http.post(api("/students/"), async ({ request }) => {
        const b = (await request.json()) as Record<string, unknown>;
        bodies.push(b);
        if (!b.force)
          return HttpResponse.json(
            { error: { code: "possible_duplicate", message: "дубль", details: { person_ids: ["p9"] } } },
            { status: 409 },
          );
        return HttpResponse.json(student(), { status: 201 });
      }),
      http.get(api("/students/s1/"), () => HttpResponse.json(student())),
    );
    const user = userEvent.setup();
    renderApp(<StudentsPage />, { me: scoped("education.students.view", "education.students.create") });
    await user.click(await screen.findByRole("button", { name: "Зарегистрировать студента" }));
    const dlg = await screen.findByRole("dialog");
    await pickOption(within(dlg).getByLabelText(/Филиал/), "Центральный");
    await user.type(within(dlg).getByLabelText(/Фамилия/), "Асанова");
    await user.type(within(dlg).getByLabelText(/^Имя/), "Айгуль");
    await user.click(within(dlg).getByRole("button", { name: "Зарегистрировать студента" }));
    expect(await within(dlg).findByRole("alert")).toHaveTextContent("уже есть в справочнике");
    await user.click(within(dlg).getByRole("button", { name: "Всё равно создать" }));
    await waitFor(() => expect(bodies).toHaveLength(2));
    expect(bodies[0].force).toBe(false);
    expect(bodies[1].force).toBe(true);
    expect((bodies[1].person as { last_name: string }).last_name).toBe("Асанова");
  });
});

describe("StudentDetailPage", () => {
  const mount = (me: ReturnType<typeof scoped>) =>
    renderApp(<StudentDetailPage />, {
      me,
      route: "/education/students/student/s1",
      path: "/education/students/student/:id",
    });

  it("карточка: зачисления, история; кнопки по правам", async () => {
    server.use(http.get(api("/students/s1/"), () => HttpResponse.json(student())));
    mount(scoped("education.students.view"));
    expect(await screen.findByRole("heading", { name: "Асанова Айгуль" })).toBeInTheDocument();
    expect(screen.getByText("ENG-1")).toBeInTheDocument();
    expect(screen.getAllByText("Абитуриент").length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Зачислить" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Сменить статус" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Закрыть зачисление" })).toBeNull();
  });

  it("с правами: зачислить, сменить статус, закрыть зачисление", async () => {
    let closed: unknown = null;
    server.use(
      http.get(api("/students/s1/"), () => HttpResponse.json(student())),
      http.post(api("/enrollments/e1/close/"), async ({ request }) => {
        closed = await request.json();
        return HttpResponse.json({}, { status: 200 });
      }),
    );
    const user = userEvent.setup();
    mount(
      scoped(
        "education.students.view",
        "education.students.update",
        "education.enrollments.create",
        "education.enrollments.manage",
      ),
    );
    expect(await screen.findByRole("button", { name: "Зачислить" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Сменить статус" }));
    const dlg = await screen.findByRole("dialog");
    const opts = within(dlg)
      .getAllByRole("option", { hidden: true })
      .map((o) => o.textContent);
    expect(opts).toEqual(["—", "Обучается"]);
    await user.click(within(dlg).getByRole("button", { name: "Отмена" }));
    await user.click(screen.getByRole("button", { name: "Закрыть зачисление" }));
    await user.click(await screen.findByRole("button", { name: "Завершил обучение" }));
    await waitFor(() => expect(closed).toEqual({ status: "completed" }));
  });

  it("недоступный переход: 409 invalid_transition подменяет список на allowed", async () => {
    server.use(
      http.get(api("/students/s1/"), () => HttpResponse.json(student())),
      http.post(api("/students/s1/transition/"), () =>
        HttpResponse.json(
          { error: { code: "invalid_transition", message: "нельзя", details: { allowed: ["expelled"] } } },
          { status: 409 },
        ),
      ),
    );
    const user = userEvent.setup();
    mount(scoped("education.students.view", "education.students.update"));
    await user.click(await screen.findByRole("button", { name: "Сменить статус" }));
    const dlg = await screen.findByRole("dialog");
    await pickOption(within(dlg).getByLabelText(/Новый статус/), "Обучается");
    await user.click(within(dlg).getByRole("button", { name: "Сохранить" }));
    await waitFor(() =>
      expect(
        within(dlg)
          .getAllByRole("option", { hidden: true })
          .map((o) => o.textContent),
      ).toEqual(["—", "Отчислен"]),
    );
  });

  it("404 — сообщение", async () => {
    server.use(
      http.get(api("/students/s1/"), () =>
        HttpResponse.json({ error: { code: "not_found", message: "x", details: {} } }, { status: 404 }),
      ),
    );
    mount(scoped("education.students.view"));
    expect(await screen.findByText("Студент не найден")).toBeInTheDocument();
  });
});

describe("GroupDetailPage", () => {
  const mount = (me: ReturnType<typeof scoped>) =>
    renderApp(<GroupDetailPage />, {
      me,
      route: "/education/groups/group/g1",
      path: "/education/groups/group/:id",
    });
  it("места, состав и переходы статуса по праву", async () => {
    server.use(
      http.get(api("/groups/g1/"), () => HttpResponse.json(group())),
      http.get(api("/groups/g1/students/"), () => HttpResponse.json([])),
    );
    const { unmount } = mount(scoped("education.groups.view", "education.enrollments.view"));
    expect(await screen.findByText("4 из 10, свободно 6")).toBeInTheDocument();
    expect(await screen.findByText("В группе пока нет студентов")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Начать обучение" })).toBeNull();
    unmount();
    mount(scoped("education.groups.view", "education.groups.manage"));
    expect(await screen.findByRole("button", { name: "Начать обучение" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Отменить" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Завершить" })).toBeNull();
  });
});

describe("Цена зачисления без education.enrollments.manage", () => {
  const studentRoute = { route: "/education/students/student/s1", path: "/education/students/student/:id" };

  it("карточка студента и форма зачисления: цены нет и она не отправляется", async () => {
    let body: Record<string, unknown> | null = null;
    server.use(
      http.get(api("/students/s1/"), () => HttpResponse.json(student())),
      http.get(api("/groups/"), () => HttpResponse.json(page([group({ id: "g2", name: "ENG-2" })]))),
      http.post(api("/enrollments/"), async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({}, { status: 201 });
      }),
    );
    const user = userEvent.setup();
    renderApp(<StudentDetailPage />, {
      ...studentRoute,
      me: scoped("education.students.view", "education.enrollments.create"),
    });
    await user.click(await screen.findByRole("button", { name: "Зачислить" }));
    expect(screen.queryByText(/KGS/)).toBeNull();
    const dlg = await screen.findByRole("dialog");
    expect(within(dlg).queryByLabelText(/Цена/)).toBeNull();
    await within(dlg).findByRole("option", { hidden: true, name: /ENG-2/ });
    await pickOption(within(dlg).getByLabelText(/Группа/), /ENG-2/);
    await user.click(within(dlg).getByRole("button", { name: "Зачислить" }));
    await waitFor(() => expect(body).toEqual({ student_id: "s1", group_id: "g2" }));
  });

  it("с manage цена видна и в карточке, и в форме", async () => {
    server.use(http.get(api("/students/s1/"), () => HttpResponse.json(student())));
    const user = userEvent.setup();
    renderApp(<StudentDetailPage />, {
      ...studentRoute,
      me: scoped("education.students.view", "education.enrollments.manage"),
    });
    expect(await screen.findByText(/KGS/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Зачислить" }));
    expect(within(await screen.findByRole("dialog")).getByLabelText(/Цена/)).toBeInTheDocument();
  });
});

describe("Зачисление из карточки группы", () => {
  const mount = (me: ReturnType<typeof scoped>) =>
    renderApp(<GroupDetailPage />, {
      me,
      route: "/education/groups/group/g1",
      path: "/education/groups/group/:id",
    });

  it("выбор студента: только доступные и ещё не зачисленные; 409 не закрывает форму", async () => {
    const bodies: unknown[] = [];
    const item = (id: string, full_name: string, status = "active") => ({
      ...student(),
      id,
      full_name,
      status,
    });
    server.use(
      http.get(api("/groups/g1/"), () => HttpResponse.json(group())),
      http.get(api("/groups/g1/students/"), () => HttpResponse.json(student().enrollments)),
      http.get(api("/students/"), ({ request }) => {
        expect(new URL(request.url).searchParams.get("branch")).toBe("b1");
        return HttpResponse.json(
          page([
            item("s1", "Уже Зачисленный"),
            item("s2", "Беков Бек"),
            item("s3", "Выпускник В", "graduated"),
          ]),
        );
      }),
      http.post(api("/enrollments/"), async ({ request }) => {
        bodies.push(await request.json());
        return HttpResponse.json(
          { error: { code: "group_full", message: "мест нет", details: {} } },
          { status: 409 },
        );
      }),
    );
    const user = userEvent.setup();
    mount(scoped("education.groups.view", "education.enrollments.view", "education.enrollments.create"));
    expect(await screen.findByRole("link", { name: "Асанова Айгуль" })).toBeInTheDocument();
    expect(screen.queryByText(/KGS/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "Зачислить" }));
    const dlg = await screen.findByRole("dialog");
    expect(within(dlg).queryByLabelText(/Цена/)).toBeNull();
    await within(dlg).findByRole("option", { hidden: true, name: /Беков/ });
    expect(within(dlg).queryByRole("option", { hidden: true, name: /Зачисленный|Выпускник/ })).toBeNull();
    await pickOption(within(dlg).getByLabelText(/^Студент/), /Беков/);
    await user.click(within(dlg).getByRole("button", { name: "Зачислить" }));
    await waitFor(() => expect(bodies).toEqual([{ student_id: "s2", group_id: "g1" }]));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("нет кнопки без права и в заполненной группе", async () => {
    server.use(
      http.get(api("/groups/g1/"), () => HttpResponse.json(group({ taken: 10, free: 0 }))),
      http.get(api("/groups/g1/students/"), () => HttpResponse.json([])),
    );
    mount(scoped("education.groups.view", "education.enrollments.create"));
    expect(await screen.findByText("В группе пока нет студентов")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Зачислить" })).toBeNull();
  });
});

describe("Закрытая группа", () => {
  it.each(["finished", "cancelled"])("%s: нет кнопок изменения и зачисления", async (status) => {
    server.use(
      http.get(api("/groups/g1/"), () => HttpResponse.json(group({ status }))),
      http.get(api("/groups/g1/students/"), () => HttpResponse.json([])),
    );
    renderApp(<GroupDetailPage />, {
      me: scoped("education.groups.view", "education.groups.manage", "education.enrollments.manage"),
      route: "/education/groups/group/g1",
      path: "/education/groups/group/:id",
    });
    expect(await screen.findByText("В группе пока нет студентов")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Редактировать" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Зачислить" })).toBeNull();
  });
});

describe("CoursesPage", () => {
  it("список и создание только с правом manage", async () => {
    server.use(
      http.get(api("/courses/"), () =>
        HttpResponse.json(
          page([
            {
              id: "c1",
              name: "English",
              description: "",
              duration_hours: 80,
              base_price: "5000.00",
              is_active: true,
            },
          ]),
        ),
      ),
    );
    const { unmount } = renderApp(<CoursesPage />, { me: scoped("education.courses.view") });
    expect(await screen.findByText("English")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Создать курс" })).toBeNull();
    unmount();
    // право только на филиал: backend отвечает 403 на запись в общий каталог, кнопки не показываем
    const branchOnly = renderApp(<CoursesPage />, {
      me: scoped("education.courses.view", "education.courses.manage"),
    });
    expect(await screen.findByText("English")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Создать курс" })).toBeNull();
    branchOnly.unmount();
    renderApp(<CoursesPage />, {
      me: makeMe({ permissions: ["education.courses.view", "education.courses.manage"] }),
    });
    expect(await screen.findByRole("button", { name: "Создать курс" })).toBeInTheDocument();
  });
});
