import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const BASE = process.env.E2E_BASE || "http://localhost:5173";
export const PASS = process.env.E2E_PASSWORD || "Demo-Pass-12345";
const here = path.dirname(fileURLToPath(import.meta.url));
export const SHOTS = path.resolve(here, "../../docs/screenshots/test");
fs.mkdirSync(SHOTS, { recursive: true });
const CHROME = process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";

export async function launch() {
  return chromium.launch({ executablePath: CHROME, headless: true });
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** Новый контекст с накоплением ошибок консоли/сети. */
export async function newCtx(browser, { mobile = false, storageState } = {}) {
  const ctx = await browser.newContext({
    viewport: mobile ? { width: 375, height: 800 } : { width: 1366, height: 820 },
    isMobile: mobile,
    deviceScaleFactor: 1,
    locale: "ru-RU",
    acceptDownloads: true,
    storageState,
  });
  const page = await ctx.newPage();
  page.errors = [];
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    // известный дефект: inline-скрипт темы в index.html блокируется CSP (см. TEST_REPORT, баг INFRA/FRONTEND)
    if (/Content Security Policy directive/.test(m.text()) || /^\s*Note that 'script-src'/.test(m.text())) page.csp = (page.csp || 0) + 1;
    else page.errors.push(`console: ${m.text()}`);
  });
  page.on("pageerror", (e) => page.errors.push(`pageerror: ${e.message}`));
  page.on("response", (r) => {
    if (r.status() >= 500) page.errors.push(`http ${r.status()} ${r.url()}`);
  });
  return { ctx, page };
}

export async function uiLogin(page, email) {
  await page.goto(BASE + "/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill(PASS);
  await page.getByRole("button", { name: /войти/i }).click();
  await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 15000 });
}

export async function shot(page, name) {
  await page.screenshot({ path: path.join(SHOTS, name + ".png"), fullPage: false });
}

/** API с access-токеном (вне браузера) для подготовки данных и проверок. */
export async function apiLogin(email) {
  for (let i = 0; i < 6; i++) {
    const r = await fetch(BASE + "/api/v1/auth/login/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: PASS }),
    });
    if (r.status === 429) { await sleep(7000); continue; }
    if (!r.ok) throw new Error(`login ${email}: ${r.status}`);
    const j = await r.json();
    return j.access;
  }
  throw new Error("login throttled");
}

export async function api(token, method, url, body, extra = {}) {
  const headers = { Authorization: `Bearer ${token}`, ...extra };
  let b = body;
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    b = JSON.stringify(body);
  }
  const r = await fetch(BASE + "/api/v1" + url, { method, headers, body: b });
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.arrayBuffer();
  return { status: r.status, data, headers: r.headers };
}

/** Pill Select (components/ui/select.tsx): открыть капсулу по её локатору и выбрать пункт меню по названию. */
export async function pickOption(page, trigger, label) {
  await trigger.click();
  const item = page.getByRole("menuitemradio", { name: label, exact: typeof label === "string" });
  await item.click();
  await page.getByRole("menu").waitFor({ state: "hidden", timeout: 5000 }).catch(() => {});
}
/** Названия опций Pill Select (из скрытого нативного select рядом с кнопкой). */
export const selectOptionsOf = (trigger) => trigger.locator("xpath=..").locator("select option");
