import { describe, expect, it } from "vitest";
import { parseContentDisposition } from "@/api/binary";
import { fromInputDateTime, fromOrgTzToUtc, formatDateTime, toInputDateTime, toOrgTz } from "@/lib/dates";
import { detailsToFieldErrors } from "@/api/errors";
import { presetRange } from "@/lib/period";
import { t } from "@/i18n";

describe("Content-Disposition (RFC 5987)", () => {
  it("filename*=UTF-8''", () => {
    expect(parseContentDisposition("attachment; filename*=UTF-8''%D0%90%D0%BA%D1%82%20%D1%81%D0%B2%D0%B5%D1%80%D0%BA%D0%B8.pdf")).toBe("Акт сверки.pdf");
  });
  it("обычный filename и отсутствие заголовка", () => {
    expect(parseContentDisposition('attachment; filename="report.xlsx"')).toBe("report.xlsx");
    expect(parseContentDisposition(undefined)).toBeNull();
  });
});

describe("даты в поясе организации", () => {
  it("formatDateTime показывает время Asia/Bishkek (UTC+6)", () => {
    expect(formatDateTime("2026-12-07T09:00:00Z", "Asia/Bishkek")).toBe("07.12.2026 15:00");
  });
  it("fromOrgTzToUtc конвертирует локальное время организации в UTC", () => {
    expect(fromOrgTzToUtc("2026-12-07T15:00:00", "Asia/Bishkek")).toBe("2026-12-07T09:00:00Z");
  });
  it("toInputDateTime / fromInputDateTime — взаимно обратны", () => {
    const iso = "2026-12-20T12:00:00Z";
    const local = toInputDateTime(iso, "Asia/Bishkek");
    expect(local).toBe("2026-12-20T18:00");
    expect(fromInputDateTime(local, "Asia/Bishkek")).toBe(iso);
  });
  it("toOrgTz даёт «настенные» компоненты пояса", () => {
    const d = toOrgTz("2026-12-07T20:30:00Z", "Asia/Bishkek");
    expect(d.getDate()).toBe(8);
    expect(d.getHours()).toBe(2);
  });
  it("пресеты периода", () => {
    expect(presetRange("month", "2026-12-07")).toEqual({ date_from: "2026-12-01", date_to: "2026-12-31" });
    expect(presetRange("week", "2026-12-07")).toEqual({ date_from: "2026-12-07", date_to: "2026-12-13" });
    expect(presetRange("quarter", "2026-12-07")).toEqual({ date_from: "2026-10-01", date_to: "2026-12-31" });
  });
});

describe("ошибки и i18n", () => {
  it("details -> пары путь/сообщение", () => {
    expect(detailsToFieldErrors({ "grants.0.level": ["Неверно", "Ещё"], title: ["Обязательное поле."], retry_after: 5 })).toEqual([
      ["grants.0.level", "Неверно Ещё"],
      ["title", "Обязательное поле."],
    ]);
  });
  it("t() подставляет параметры", () => {
    expect(t("auth.throttled", { sec: 42 })).toContain("42");
  });
});
