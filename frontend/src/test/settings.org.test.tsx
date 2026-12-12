import { http, HttpResponse, delay } from "msw";
import { describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";
import SettingsPage from "@/features/settings/SettingsPage";
import { makeMe } from "./factories";
import { server } from "./server";
import { api, renderApp } from "./utils";

const org = {
  id: "o1",
  name: "ОсОО Пример",
  timezone: "Asia/Bishkek",
  working_days: [1, 2, 3, 4, 5],
  workday_start: "09:00:00",
  workday_end: "18:00:00",
  file_max_size_mb: 50,
  avatar_max_size_mb: 5,
  preview_max_size_mb: 20,
  allowed_extensions: ["pdf"],
  previewable_mime_types: ["application/pdf"],
};

describe("Настройки → Организация", () => {
  it("форма открывается после загрузки и показывает рабочие дни (страница не падает)", async () => {
    server.use(
      http.get(api("/organization/"), async () => {
        await delay(30);
        return HttpResponse.json(org);
      }),
      http.get(api("/organization/holidays/"), () => HttpResponse.json([])),
    );
    renderApp(<SettingsPage />, {
      route: "/settings?tab=organization",
      me: makeMe({ permissions: ["org.manage"] }),
    });
    expect(await screen.findByDisplayValue("ОсОО Пример")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Asia/Bishkek")).toBeInTheDocument();
    expect(screen.getByDisplayValue("09:00")).toBeInTheDocument();
    const boxes = screen.getAllByRole("checkbox");
    expect(boxes.filter((b) => (b as HTMLInputElement).checked)).toHaveLength(5);
  });
});
