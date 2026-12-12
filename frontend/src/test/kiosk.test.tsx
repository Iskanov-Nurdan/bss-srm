import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import KioskPage from "@/features/workforce/KioskPage";
import CheckpointsPage from "@/features/workforce/CheckpointsPage";
import { makeMe } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

const qrBody = {
  checkpoint: { id: "c1", name: "Главный вход" },
  path: "/checkin?c=c1&t=ABCDEFGHIJKLMNOP",
  expires_in: 45,
  server_time: "2026-12-12T08:00:00Z",
};

beforeEach(() => {
  localStorage.removeItem("crm-kiosk-key");
  window.history.replaceState(null, "", "/kiosk");
});

describe("Экран у входа", () => {
  it("без ключа не обращается к серверу и просит подключение", async () => {
    renderApp(<KioskPage />);
    expect(await screen.findByText("Экран не подключён")).toBeInTheDocument();
  });

  it("берёт ключ из ссылки, убирает его из адреса и показывает QR", async () => {
    const auth: (string | null)[] = [];
    server.use(
      http.get(api("/kiosk/qr/"), ({ request }) => {
        auth.push(request.headers.get("Authorization"));
        return HttpResponse.json(qrBody);
      }),
    );
    window.history.replaceState(null, "", "/kiosk#secret-key");
    renderApp(<KioskPage />);
    expect(await screen.findByText("Главный вход")).toBeInTheDocument();
    expect(screen.getByRole("img")).toBeInTheDocument();
    expect(auth[0]).toBe("Kiosk secret-key");
    expect(window.location.hash).toBe("");
    expect(localStorage.getItem("crm-kiosk-key")).toBe("secret-key");
  });

  it("после отключения не показывает QR", async () => {
    localStorage.setItem("crm-kiosk-key", "old");
    server.use(
      http.get(api("/kiosk/qr/"), () =>
        HttpResponse.json({ error: { code: "kiosk_invalid", message: "x", details: {} } }, { status: 401 }),
      ),
    );
    renderApp(<KioskPage />);
    expect(await screen.findByText("Экран не подключён")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});

describe("Управление экранами", () => {
  it("показывает ссылку с ключом один раз после подключения", async () => {
    const names: unknown[] = [];
    server.use(
      http.get(api("/branches/"), () => HttpResponse.json([])),
      http.get(api("/checkpoints/"), () =>
        HttpResponse.json([
          {
            id: "c1",
            name: "Главный вход",
            branch: { id: "b1", name: "Центр" },
            latitude: null,
            longitude: null,
            radius_m: 150,
            is_active: true,
            created_at: "2026-12-12T08:00:00Z",
          },
        ]),
      ),
      http.get(api("/checkpoints/c1/kiosks/"), () => HttpResponse.json([])),
      http.post(api("/checkpoints/c1/kiosks/"), async ({ request }) => {
        names.push(await request.json());
        return HttpResponse.json(
          { id: "k1", name: "Планшет", last_seen_at: null, created_at: "2026-12-12T08:00:00Z", key: "KEY123" },
          { status: 201 },
        );
      }),
    );
    renderApp(<CheckpointsPage />, { me: makeMe() });
    await userEvent.click(await screen.findByRole("button", { name: "Экраны" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByRole("textbox"), "Планшет");
    await userEvent.click(within(dialog).getByRole("button", { name: "Подключить экран" }));
    expect(await within(dialog).findByText(/\/kiosk#KEY123$/)).toBeInTheDocument();
    expect(names).toEqual([{ name: "Планшет" }]);
  });
});
