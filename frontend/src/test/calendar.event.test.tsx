import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { EventDialog } from "@/features/calendar/EventDialog";
import { makeMe } from "./factories";
import { server } from "./server";
import { renderApp } from "./utils";

const base = "*/api/v1";

async function submitEmptyLocation() {
  let sent: Record<string, unknown> | null = null;
  server.use(
    http.get(`${base}/departments/`, () => HttpResponse.json([])),
    http.post(`${base}/calendar/events/`, async ({ request }) => {
      sent = (await request.json()) as Record<string, unknown>;
      return HttpResponse.json({ id: "e1" }, { status: 201 });
    }),
  );
  renderApp(<EventDialog open onOpenChange={() => {}} draft={{ start: "2026-12-10T10:00", end: "2026-12-10T11:00", all_day: false }} />, {
    me: makeMe({ permissions: ["calendar.create_events"] }),
  });
  await userEvent.type(await screen.findByLabelText(/Название/), "Планёрка");
  await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
  await waitFor(() => expect(sent).not.toBeNull());
  return sent as unknown as Record<string, unknown>;
}

describe("EventDialog (QA)", () => {
  it("отправляет название и время, остальные необязательные поля не ломают форму", async () => {
    const body = await submitEmptyLocation();
    expect(body.title).toBe("Планёрка");
    expect(body.visibility).toBe("participants");
  });

  // ДЕФЕКТ (TEST_REPORT.md, BUG-1): при пустом «Месте» фронт шлёт location: null, а backend отвечает
  // 400 «Это поле не может быть пустым». Тест фиксирует правильное поведение (пустая строка или отсутствие поля)
  // и помечен it.fails, пока дефект не исправлен; после исправления уберите .fails.
  it.fails("пустое «Место» не отправляется как null (backend отклоняет null)", async () => {
    const body = await submitEmptyLocation();
    expect(body.location).not.toBeNull();
  });
});
