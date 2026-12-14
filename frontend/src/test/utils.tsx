import type { ReactElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { Me } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { makeMe } from "./factories";

export function renderApp(ui: ReactElement, opts: { route?: string; path?: string; me?: Me | null } = {}) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  });
  if (opts.me !== null)
    useAuthStore.setState({ me: opts.me ?? makeMe(), access: "tok", status: "authenticated" });
  const route = opts.route ?? "/";
  const result = render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={opts.path ?? "*"} element={ui} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { qc, ...result };
}

export const api = (path: string) => `*/api/v1${path}`;

/** Pill Select: открыть капсулу и выбрать пункт по видимому названию. */
export async function pickOption(trigger: HTMLElement, label: string | RegExp) {
  await userEvent.click(trigger);
  await userEvent.click(await screen.findByRole("menuitemradio", { name: label }));
}
