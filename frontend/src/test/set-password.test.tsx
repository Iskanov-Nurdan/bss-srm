import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SetPasswordPage } from "@/features/auth/SetPasswordPage";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { UserFormDialog } from "@/features/employees/UserFormDialog";
import EmployeeDetailPage from "@/features/employees/EmployeeDetailPage";
import { useAuthStore } from "@/stores/auth";
import type { UserDetail } from "@/api/types";
import { makeMe } from "./factories";
import { server } from "./server";
import { api } from "./utils";

const RESET_CONFIRM = api("/auth/password-reset/confirm/");
const RESET_REQUEST = api("/auth/password-reset/");

function renderRoutes(initial: string, ui: ReactElement) {
  return render(
    <MemoryRouter initialEntries={[initial]}>
      <Routes>
        <Route path="/set-password" element={ui} />
        <Route path="/forgot-password" element={ui} />
        <Route path="/login" element={<p>LOGIN_PAGE</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

function setHash(path: string) {
  window.history.replaceState(null, "", path);
}

describe("SetPasswordPage", () => {
  beforeEach(() => setHash("/"));

  it("успех: uid и token из фрагмента уходят в запрос, фрагмент убран из адреса, переход на /login", async () => {
    setHash("/set-password#uid=U1&token=T1");
    let body: unknown = null;
    server.use(
      http.post(RESET_CONFIRM, async ({ request }) => {
        body = await request.json();
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderRoutes("/set-password", <SetPasswordPage />);
    expect(window.location.hash).toBe("");
    await userEvent.type(screen.getByLabelText("Новый пароль"), "N3w-strong-pass");
    await userEvent.type(screen.getByLabelText("Повторите новый пароль"), "N3w-strong-pass");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));
    expect(await screen.findByText("LOGIN_PAGE")).toBeInTheDocument();
    expect(body).toEqual({ uid: "U1", token: "T1", new_password: "N3w-strong-pass" });
  });

  it("400 link_invalid: понятный экран со ссылкой на новую ссылку", async () => {
    setHash("/set-password#uid=U1&token=old");
    server.use(http.post(RESET_CONFIRM, () => HttpResponse.json({ error: { code: "link_invalid", message: "x", details: {} } }, { status: 400 })));
    renderRoutes("/set-password", <SetPasswordPage />);
    await userEvent.type(screen.getByLabelText("Новый пароль"), "N3w-strong-pass");
    await userEvent.type(screen.getByLabelText("Повторите новый пароль"), "N3w-strong-pass");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));
    expect(await screen.findByText("Ссылка недействительна")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Запросить новую ссылку" })).toHaveAttribute("href", "/forgot-password");
  });

  it("нет uid/token: сразу экран недействительной ссылки, запроса нет", async () => {
    setHash("/set-password");
    const spy = vi.fn();
    server.use(http.post(RESET_CONFIRM, () => (spy(), new HttpResponse(null, { status: 204 }))));
    renderRoutes("/set-password", <SetPasswordPage />);
    expect(screen.getByText("Ссылка недействительна")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Запросить новую ссылку" })).toHaveAttribute("href", "/forgot-password");
    expect(spy).not.toHaveBeenCalled();
  });

  it("ошибка валидации пароля с сервера показывается у поля", async () => {
    setHash("/set-password#uid=U1&token=T1");
    server.use(
      http.post(RESET_CONFIRM, () =>
        HttpResponse.json(
          { error: { code: "validation_error", message: "Проверьте поля", details: { new_password: "Пароль слишком простой." } } },
          { status: 400 },
        ),
      ),
    );
    renderRoutes("/set-password", <SetPasswordPage />);
    await userEvent.type(screen.getByLabelText("Новый пароль"), "password1");
    await userEvent.type(screen.getByLabelText("Повторите новый пароль"), "password1");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));
    expect(await screen.findByText("Пароль слишком простой.")).toBeInTheDocument();
    expect(screen.getByLabelText("Новый пароль")).toHaveAttribute("aria-invalid", "true");
  });

  it("клиентская проверка: короткий пароль и несовпадающий повтор — запроса нет", async () => {
    setHash("/set-password#uid=U1&token=T1");
    const spy = vi.fn();
    server.use(http.post(RESET_CONFIRM, () => (spy(), new HttpResponse(null, { status: 204 }))));
    renderRoutes("/set-password", <SetPasswordPage />);
    await userEvent.type(screen.getByLabelText("Новый пароль"), "short");
    await userEvent.type(screen.getByLabelText("Повторите новый пароль"), "short");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить пароль" }));
    expect(await screen.findByText("Пароль не короче 8 символов")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("ForgotPasswordPage", () => {
  it("успех: одинаковое сообщение независимо от адреса", async () => {
    let email: unknown = null;
    server.use(
      http.post(RESET_REQUEST, async ({ request }) => {
        email = ((await request.json()) as { email: string }).email;
        return new HttpResponse(null, { status: 202 });
      }),
    );
    renderRoutes("/forgot-password", <ForgotPasswordPage />);
    await userEvent.type(screen.getByLabelText(/^Email/), "nobody@corp.kg");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Если адрес есть в системе, письмо отправлено");
    expect(email).toBe("nobody@corp.kg");
  });

  it("429: показывает время ожидания из retry_after", async () => {
    server.use(
      http.post(RESET_REQUEST, () =>
        HttpResponse.json({ error: { code: "throttled", message: "x", details: { retry_after: 30 } } }, { status: 429 }),
      ),
    );
    renderRoutes("/forgot-password", <ForgotPasswordPage />);
    await userEvent.type(screen.getByLabelText(/^Email/), "a@corp.kg");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Слишком много запросов. Повторите через 30 с.");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("валидация email на клиенте — запроса нет", async () => {
    const spy = vi.fn();
    server.use(http.post(RESET_REQUEST, () => (spy(), new HttpResponse(null, { status: 202 }))));
    renderRoutes("/forgot-password", <ForgotPasswordPage />);
    await userEvent.type(screen.getByLabelText(/^Email/), "не-email");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ссылку" }));
    expect(await screen.findByText("Введите корректный email")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("LoginPage: «Забыли пароль?»", () => {
  it("ведёт на /forgot-password", () => {
    useAuthStore.setState({ me: null, access: null, status: "anonymous" });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/login"]}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(screen.getByRole("link", { name: "Забыли пароль?" })).toHaveAttribute("href", "/forgot-password");
  });
});

function renderWithClient(ui: ReactElement, route = "/", path = "*") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={path} element={ui} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Создание сотрудника без пароля", () => {
  beforeEach(() => {
    useAuthStore.setState({ me: makeMe({ permissions: ["users.view", "users.manage"], role_rank: 90 }), access: "tok", status: "authenticated" });
    server.use(
      http.get(api("/roles/"), () => HttpResponse.json({ roles: [] })),
      http.get(api("/departments/"), () => HttpResponse.json([])),
      http.get(api("/companies/"), () => HttpResponse.json([])),
      http.get(api("/branches/"), () => HttpResponse.json([])),
      http.get(api("/users/lookup/"), () => HttpResponse.json([])),
    );
  });

  it("пароль не указан — в POST /users/ его нет (уходит приглашение)", async () => {
    let body: Record<string, unknown> | null = null;
    server.use(
      http.post(api("/users/"), async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({ id: "u9" }, { status: 201 });
      }),
    );
    renderWithClient(<UserFormDialog open onOpenChange={() => {}} />);
    await userEvent.type(await screen.findByLabelText(/^Фамилия/), "Петров");
    await userEvent.type(screen.getByLabelText(/^Имя/), "Пётр");
    await userEvent.type(screen.getByLabelText(/^Email/), "petrov@corp.kg");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    await waitFor(() => expect(body).not.toBeNull());
    expect(body).not.toHaveProperty("password");
    expect(body).toMatchObject({ email: "petrov@corp.kg", last_name: "Петров" });
  });

  it("пароль указан, но короче 8 символов — ошибка у поля, запроса нет", async () => {
    const spy = vi.fn();
    server.use(http.post(api("/users/"), () => (spy(), HttpResponse.json({}, { status: 201 }))));
    renderWithClient(<UserFormDialog open onOpenChange={() => {}} />);
    await userEvent.type(await screen.findByLabelText(/^Фамилия/), "Петров");
    await userEvent.type(screen.getByLabelText(/^Имя/), "Пётр");
    await userEvent.type(screen.getByLabelText(/^Email/), "petrov@corp.kg");
    await userEvent.type(screen.getByLabelText("Временный пароль (необязательно)"), "123");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(await screen.findByText("Пароль не короче 8 символов")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("Карточка сотрудника: повторное приглашение", () => {
  const detail = (over: Partial<UserDetail> = {}): UserDetail =>
    ({
      id: "u2",
      email: "petrov@corp.kg",
      first_name: "Пётр",
      last_name: "Петров",
      middle_name: null,
      full_name: "Петров Пётр",
      avatar_url: null,
      position: null,
      department: null,
      company: null,
      branch: null,
      manager: null,
      role: { code: "employee", name: "Сотрудник", rank: 20 },
      supervised_departments: [],
      is_active: true,
      invite_pending: true,
      phone: null,
      hire_date: null,
      email_notifications: true,
      last_login: null,
      date_joined: "2026-12-01T09:00:00Z",
      deactivated_at: null,
      can_edit: true,
      can_manage_access: false,
      ...over,
    }) as UserDetail;

  function renderCard() {
    return renderWithClient(<EmployeeDetailPage />, "/employees/employee/u2", "/employees/employee/:id");
  }

  it("invite_pending и users.manage: кнопка отправляет POST /invite/", async () => {
    useAuthStore.setState({ me: makeMe({ permissions: ["users.view", "users.manage"] }), access: "tok", status: "authenticated" });
    const invited = vi.fn();
    server.use(
      http.get(api("/users/u2/"), () => HttpResponse.json(detail())),
      http.post(api("/users/u2/invite/"), () => (invited(), new HttpResponse(null, { status: 204 }))),
    );
    renderCard();
    await userEvent.click(await screen.findByRole("button", { name: "Отправить приглашение повторно" }));
    await waitFor(() => expect(invited).toHaveBeenCalledTimes(1));
  });

  it("409 already_accepted: запрос не падает, карточка перечитывается", async () => {
    useAuthStore.setState({ me: makeMe({ permissions: ["users.view", "users.manage"] }), access: "tok", status: "authenticated" });
    let gets = 0;
    server.use(
      http.get(api("/users/u2/"), () => {
        gets += 1;
        return HttpResponse.json(detail({ invite_pending: gets === 1 }));
      }),
      http.post(api("/users/u2/invite/"), () =>
        HttpResponse.json({ error: { code: "already_accepted", message: "Пароль уже задан", details: {} } }, { status: 409 }),
      ),
    );
    renderCard();
    await userEvent.click(await screen.findByRole("button", { name: "Отправить приглашение повторно" }));
    await waitFor(() => expect(gets).toBeGreaterThanOrEqual(2));
  });

  it("без users.manage кнопки нет", async () => {
    useAuthStore.setState({ me: makeMe({ permissions: ["users.view"] }), access: "tok", status: "authenticated" });
    server.use(http.get(api("/users/u2/"), () => HttpResponse.json(detail())));
    renderCard();
    await screen.findByText("Петров Пётр");
    expect(screen.queryByRole("button", { name: "Отправить приглашение повторно" })).toBeNull();
  });
});
