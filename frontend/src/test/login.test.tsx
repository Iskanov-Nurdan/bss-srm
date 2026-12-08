import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LoginPage } from "@/features/auth/LoginPage";
import { useAuthStore } from "@/stores/auth";
import { makeMe } from "./factories";
import { server } from "./server";
import { renderApp } from "./utils";

const url = "*/api/v1/auth/login/";

describe("LoginPage", () => {
  it("валидирует пустую форму", async () => {
    useAuthStore.setState({ me: null, access: null, status: "anonymous" });
    renderApp(<LoginPage />, { me: null });
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findAllByText("Обязательное поле")).toHaveLength(1 + 1);
  });

  it("успешный вход кладёт токен только в память и пользователя в store", async () => {
    useAuthStore.setState({ me: null, access: null, status: "anonymous" });
    server.use(http.post(url, () => HttpResponse.json({ access: "tok", access_expires_at: "2026-12-07T09:15:00Z", user: makeMe() })));
    renderApp(<LoginPage />, { me: null });
    await userEvent.type(screen.getByLabelText("Email"), "ivanov@corp.kg");
    await userEvent.type(screen.getByLabelText("Пароль"), "secret123");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    await waitFor(() => expect(useAuthStore.getState().access).toBe("tok"));
    expect(useAuthStore.getState().me?.email).toBe("ivanov@corp.kg");
  });

  it("401 invalid_credentials показывает сообщение", async () => {
    useAuthStore.setState({ me: null, access: null, status: "anonymous" });
    server.use(http.post(url, () => HttpResponse.json({ error: { code: "invalid_credentials", message: "x", details: {} } }, { status: 401 })));
    renderApp(<LoginPage />, { me: null });
    await userEvent.type(screen.getByLabelText("Email"), "a@b.kg");
    await userEvent.type(screen.getByLabelText("Пароль"), "bad");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Неверный email или пароль");
  });

  it("429 показывает retry_after", async () => {
    useAuthStore.setState({ me: null, access: null, status: "anonymous" });
    server.use(http.post(url, () => HttpResponse.json({ error: { code: "throttled", message: "x", details: { retry_after: 42 } } }, { status: 429 })));
    renderApp(<LoginPage />, { me: null });
    await userEvent.type(screen.getByLabelText("Email"), "a@b.kg");
    await userEvent.type(screen.getByLabelText("Пароль"), "bad");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("42");
  });
});
