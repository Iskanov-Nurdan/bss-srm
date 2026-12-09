// Проверка адаптивной навигации: node e2e/responsive.mjs  (скриншоты -> docs/screenshots/responsive/)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { BASE, launch, newCtx, uiLogin, sleep } from "./lib.mjs";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs/screenshots/responsive");
fs.mkdirSync(OUT, { recursive: true });
const WIDTHS = [320, 375, 768, 1024, 1440];
const PAGES = [
  ["dashboard", "/dashboard", "Создать задачу"],
  ["tasks", "/tasks/all", "Создать задачу"],
  ["kanban", "/tasks/kanban", "Создать задачу"],
  ["task-detail", null, null],
  ["documents", "/documents", "Загрузить"],
  ["calendar", "/calendar", "Создать событие"],
  ["reports", "/reports", "Создать задачу"],
  ["employees", "/employees", "Добавить сотрудника"],
  ["departments", "/departments", "Создать отдел"],
  ["settings", "/settings", "Создать задачу"],
];
const roles = process.argv.slice(2).length ? process.argv.slice(2) : ["director@corp.kg", "emp1.it@corp.kg"];
const problems = [];
const log = (...a) => console.log(...a);

const browser = await launch();
for (const email of roles) {
  const tag = email.startsWith("director") ? "dir" : "emp";
  const { ctx, page } = await newCtx(browser);
  await uiLogin(page, email);
  // ссылка на карточку задачи
  await page.goto(BASE + "/tasks/all");
  await page.waitForSelector('a[href*="/tasks/task/"]', { timeout: 15000 }).catch(() => {});
  const taskHref = await page.locator('a[href*="/tasks/task/"]').first().getAttribute("href").catch(() => null);

  for (const w of WIDTHS) {
    await page.setViewportSize({ width: w, height: w < 768 ? 800 : 820 });
    for (const [name, url0, fabLabel] of PAGES) {
      const url = name === "task-detail" ? taskHref : url0;
      if (!url) continue;
      await page.goto(BASE + url);
      await page.waitForLoadState("domcontentloaded");
      await sleep(800);
      if (page.url().includes("/login")) {
        await sleep(3000);
        await uiLogin(page, email);
        await page.goto(BASE + url);
      }
      await page.waitForSelector("#main", { timeout: 15000 }).catch(() => {}); await page.waitForLoadState("networkidle").catch(() => {});
      await sleep(500);
      const id = `${w}-${name}-${tag}`;
      const r = await page.evaluate(() => {
        const de = document.documentElement;
        const nav = document.querySelector('nav[aria-label="Основная навигация"]');
        const navVisible = !!nav && getComputedStyle(nav).display !== "none";
        const main = document.getElementById("main");
        window.scrollTo(0, document.body.scrollHeight);
        const last = main?.lastElementChild;
        const lastBottom = last ? last.getBoundingClientRect().bottom : 0;
        const navTop = nav && navVisible ? nav.getBoundingClientRect().top : innerHeight;
        const scrolled = window.scrollY;
        window.scrollTo(0, 0);
        return {
          hscroll: de.scrollWidth > de.clientWidth + 1,
          sbw: innerWidth - de.clientWidth,
          sbStyle: getComputedStyle(de).scrollbarWidth,
          navVisible,
          overlap: lastBottom > navTop + 1,
          scrolled,
          sidebarW: document.querySelector("aside") ? Math.round(document.querySelector("aside").getBoundingClientRect().width) : 0,
          sidebarVisible: !!document.querySelector("aside") && getComputedStyle(document.querySelector("aside")).display !== "none",
          burger: !!document.querySelector('[aria-label="Открыть меню"]'),
          fab: [...document.querySelectorAll("button")].filter((b) => b.className.includes("fab-in") && getComputedStyle(b).display !== "none").map((b) => b.getAttribute("aria-label")),
        };
      });
      const issues = [];
      if (r.hscroll) issues.push("горизонтальная прокрутка страницы");
      if (r.sbw !== 0 || r.sbStyle !== "none") issues.push(`scrollbar виден (w=${r.sbw}, style=${r.sbStyle})`);
      if (w < 768) {
        if (!r.navVisible) issues.push("нет нижней панели");
        if (r.sidebarVisible) issues.push("виден сайдбар");
        if (r.burger) issues.push("есть кнопка ☰");
        if (r.overlap) issues.push("панель перекрывает контент");
      } else {
        if (r.navVisible) issues.push("нижняя панель на >=768");
        if (r.fab.length) issues.push("FAB на >=768");
        if (!r.sidebarVisible) issues.push("нет сайдбара");
        const exp = w < 1024 ? 84 : null;
        if (exp && r.sidebarW !== exp) issues.push(`сайдбар ${r.sidebarW}px вместо компактного ${exp}`);
      }
      // FAB: действие
      let fabInfo = "-";
      if (w < 768) {
        const fabs = r.fab;
        fabInfo = fabs.join(",") || "нет";
        if (fabLabel && w === 375 || fabLabel && w === 320) {
          if (fabLabel && !fabs.length) fabInfo = "нет";
        }
        if (fabs.length) {
          await page.locator("button.fab-in").click();
          await sleep(400);
          const dlg = page.getByRole("dialog");
          const ok = await dlg.count();
          const title = ok ? (await dlg.locator("h2").first().textContent().catch(() => "")) : "";
          fabInfo += ` -> ${title || "НЕТ ДИАЛОГА"}`;
          if (!ok) issues.push("FAB не открыл диалог");
          await page.keyboard.press("Escape");
          await sleep(250);
        } else if (["dashboard", "tasks", "kanban", "documents", "calendar", "employees", "departments"].includes(name) && tag === "dir") {
          issues.push("нет FAB у директора");
        }
      }
      if (w === 375 || w === 320 || w === 768 || w === 1024 || w === 1440) await page.screenshot({ path: path.join(OUT, `${id}.png`) });
      log(`${issues.length ? "FAIL" : "ok  "} ${id} fab=${fabInfo} ${issues.join("; ")}`);
      if (issues.length) problems.push(`${id}: ${issues.join("; ")}`);
    }
    // «Ещё»
    if (w < 768) {
      await page.goto(BASE + "/dashboard");
      await sleep(600);
      await page.getByRole("button", { name: "Ещё", exact: true }).click();
      await sleep(400);
      await page.screenshot({ path: path.join(OUT, `${w}-more-${tag}.png`) });
      const links = await page.getByRole("dialog").getByRole("link").allTextContents();
      log(`more ${w}-${tag}: ${links.map((x) => x.trim()).join(" | ")}`);
      await page.getByRole("dialog").getByRole("link", { name: /Настройки/ }).click();
      await sleep(600);
      const url = page.url();
      const cur = await page.getByRole("button", { name: "Ещё", exact: true }).getAttribute("aria-current");
      const open = await page.getByRole("dialog").count();
      log(`  -> ${url} Ещё aria-current=${cur} sheet closed=${open === 0}`);
      if (!url.endsWith("/settings") || cur !== "page" || open) problems.push(`${w}-${tag}: Ещё навигация`);
    }
  }
  await ctx.close();
}
await browser.close();
console.log(problems.length ? `\nПРОБЛЕМЫ (${problems.length}):\n` + problems.join("\n") : "\nВСЕ ПРОВЕРКИ ПРОЙДЕНЫ");
