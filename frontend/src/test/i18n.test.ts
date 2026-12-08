import { describe, expect, it } from "vitest";
import { ru } from "@/i18n/ru";

const files = import.meta.glob("/src/**/*.{ts,tsx}", { query: "?raw", import: "default", eager: true }) as Record<string, string>;

describe("i18n", () => {
  it("все ключи t(\"…\") из исходников есть в словаре", () => {
    const missing: string[] = [];
    for (const [path, src] of Object.entries(files)) {
      if (path.includes("/test/") || path.endsWith(".test.ts") || path.endsWith(".test.tsx")) continue;
      for (const m of src.matchAll(/\bt\("([a-z_0-9.]+)"/g)) {
        if (!(m[1] in ru)) missing.push(`${path}: ${m[1]}`);
      }
    }
    expect(missing).toEqual([]);
  });

  it("динамические ключи справочников покрыты", () => {
    const groups: Record<string, string[]> = {
      status: ["new", "assigned", "in_progress", "on_review", "done", "paused", "rejected", "cancelled"],
      priority: ["low", "medium", "high", "critical"],
      action: ["start", "submit", "complete", "approve", "return", "pause", "resume", "reject", "cancel", "reopen"],
      bucket: ["overdue", "today", "week", "later", "none"],
      role: ["super_admin", "director", "deputy_director", "department_head", "employee", "observer"],
      level: ["view", "download", "edit", "manage"],
      conf: ["internal", "department", "confidential"],
    };
    const missing = Object.entries(groups).flatMap(([g, vals]) => vals.filter((v) => !(`${g}.${v}` in ru)).map((v) => `${g}.${v}`));
    expect(missing).toEqual([]);
  });
});
