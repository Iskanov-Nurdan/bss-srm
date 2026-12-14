import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ShiftImportDialog } from "@/features/workforce/ShiftImportDialog";
import { server } from "./server";
import { api, renderApp } from "./utils";

const org = {
  id: "o1",
  name: "O",
  timezone: "Asia/Bishkek",
  working_days: [1],
  workday_start: "09:00",
  workday_end: "18:00",
  file_max_size_mb: 50,
  avatar_max_size_mb: 5,
  preview_max_size_mb: 20,
  allowed_extensions: ["pdf", "xlsx"],
  previewable_mime_types: [],
};
const xlsx = () =>
  new File(["x"], "смены.xlsx", {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

function setup(responses: object[]) {
  const sent: string[] = [];
  server.use(
    http.get(api("/organization/"), () => HttpResponse.json(org)),
    http.post(api("/shifts/import/"), async ({ request }) => {
      // request.formData() в jsdom+undici не принимает File из jsdom - читаем multipart как текст
      const body = await request.text();
      sent.push(/name="dry_run"\r?\n\r?\n(\w+)/.exec(body)?.[1] ?? "?");
      return HttpResponse.json(responses[sent.length - 1]);
    }),
  );
  renderApp(<ShiftImportDialog open onOpenChange={() => {}} />);
  return sent;
}

const base = { total: 2, created: 0, updated: 0, unchanged: 0, errors: [] };

describe("ShiftImportDialog", () => {
  it("показывает ошибки проверки по строкам и не даёт загрузить", async () => {
    const sent = setup([
      {
        ...base,
        dry_run: true,
        applied: false,
        errors: [{ row: 3, field: "email", message: "Сотрудник не найден." }],
      },
    ]);
    await screen.findByText(/Перетащите файл/);
    const input = document.querySelector("input[type=file]") as HTMLInputElement;
    await userEvent.upload(input, xlsx());
    await userEvent.click(screen.getByRole("button", { name: "Проверить файл" }));
    expect(await screen.findByText(/Найдено ошибок: 1/)).toBeInTheDocument();
    const row = screen.getByText("Сотрудник не найден.").closest("tr")!;
    expect(within(row).getByText("3")).toBeInTheDocument();
    expect(within(row).getByText("Email")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Загрузить смены/ })).toBeNull();
    expect(sent).toEqual(["true"]);
  });

  it("после успешной проверки загружает смены (dry_run=false)", async () => {
    const sent = setup([
      { ...base, dry_run: true, applied: false, created: 1, updated: 1 },
      { ...base, dry_run: false, applied: true, created: 1, updated: 1 },
    ]);
    const input = document.querySelector("input[type=file]") as HTMLInputElement;
    await screen.findByText(/Перетащите файл/);
    await userEvent.upload(input, xlsx());
    await userEvent.click(screen.getByRole("button", { name: "Проверить файл" }));
    expect(await screen.findByText(/Будет создано: 1, изменено: 1/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Загрузить смены (2)" }));
    await vi.waitFor(() => expect(sent).toEqual(["true", "false"]));
  });
});
