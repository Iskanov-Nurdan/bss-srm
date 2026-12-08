import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";
import DocumentDetailPage from "@/features/documents/DocumentDetailPage";
import { makeDoc } from "./factories";
import { server } from "./server";
import { renderApp } from "./utils";

const base = "*/api/v1";
const org = { id: "o1", name: "O", timezone: "Asia/Bishkek", working_days: [1], workday_start: "09:00", workday_end: "18:00", file_max_size_mb: 50, avatar_max_size_mb: 5, preview_max_size_mb: 20, allowed_extensions: ["pdf"], previewable_mime_types: ["application/pdf"] };

function open(doc = makeDoc()) {
  server.use(http.get(`${base}/documents/doc1/`, () => HttpResponse.json(doc)), http.get(`${base}/organization/`, () => HttpResponse.json(org)));
  return renderApp(<DocumentDetailPage />, { route: "/documents/document/doc1", path: "/documents/document/:id" });
}

describe("DocumentDetailPage", () => {
  it("при my_access=view кнопки «Скачать» нет, предпросмотр есть", async () => {
    open(makeDoc({ my_access: "view" }));
    expect(await screen.findByRole("heading", { name: "Договор аренды" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Скачать" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Скачать версию/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Предпросмотр" })).toBeInTheDocument();
  });

  it("при праве скачивания кнопка «Скачать» показана", async () => {
    open(makeDoc({ my_access: "download", permissions: { ...makeDoc().permissions, can_download: true } }));
    expect(await screen.findByRole("button", { name: "Скачать" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Скачать версию 1" })).toBeInTheDocument();
  });

  it("значок «Конфиденциально» и вкладка «Доступ» только при manage", async () => {
    open(makeDoc({ confidentiality: "confidential" }));
    expect((await screen.findAllByText("Конфиденциально")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("tab", { name: "Доступ" })).toBeNull();
  });

  it("файл больше preview_max_size_mb — без предпросмотра", async () => {
    open(makeDoc({ current_version: { ...makeDoc().current_version, size: 25 * 1024 * 1024 } }));
    await screen.findByRole("heading", { name: "Договор аренды" });
    expect(screen.queryByRole("button", { name: "Предпросмотр" })).toBeNull();
  });
});
