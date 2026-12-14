// E2E на живом dev-стеке (nginx :8088). Запуск: node run.mjs [фильтр-по-имени]
import fs from "node:fs";
import path from "node:path";
import { launch, newCtx, uiLogin, shot, apiLogin, api, sleep, BASE, SHOTS, pickOption, selectOptionsOf } from "./lib.mjs";
import { writeFixtures } from "./fixtures/make.mjs";

const fx = writeFixtures();
const filter = process.argv[2];
const results = [];
const STAMP = Date.now().toString().slice(-6);
const state = {};

async function scenario(name, fn) {
  if (filter && !name.includes(filter)) return;
  const t0 = Date.now();
  try {
    const note = await fn();
    results.push({ name, ok: true, note: note || "", ms: Date.now() - t0 });
    console.log("PASS", name, note || "");
  } catch (e) {
    results.push({ name, ok: false, note: String(e.message).split("\n")[0].slice(0, 300), ms: Date.now() - t0 });
    console.log("FAIL", name, "-", String(e.message).split("\n").slice(0, 4).join(" | "));
  }
}
const assert = (c, m) => { if (!c) throw new Error(m); };
const dt = (d) => { const p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`; };

const browser = await launch();
const sessions = {}; // email -> {ctx,page,token}
async function session(email) {
  if (sessions[email]) return sessions[email];
  const { ctx, page } = await newCtx(browser);
  for (let i = 0; i < 5; i++) {
    try { await uiLogin(page, email); break; } catch (e) { if (i === 4) throw e; await sleep(8000); }
  }
  sessions[email] = { ctx, page };
  return sessions[email];
}
const tokens = {};
async function token(email) { return (tokens[email] ??= await apiLogin(email)); }
const users = {};
async function user(email) { return (users[email] ??= (await api(await token(email), "GET", "/auth/me/")).data); }

// ---------------------------------------------------------------- 1. входы по ролям
const ROLE_MENU = {
  "director@corp.kg": { has: ["Отчёты", "Аудит", "Сотрудники", "Настройки"], role: "director" },
  "head.it@corp.kg": { has: ["Отчёты", "Сотрудники"], not: ["Аудит"], role: "head" },
  "emp1.it@corp.kg": { has: ["Мои задачи", "Документы"], not: ["Аудит", "Отчёты"], role: "emp" },
  "observer@corp.kg": { has: ["Все задачи"], not: ["Аудит"], role: "observer" },
};
for (const [email, spec] of Object.entries(ROLE_MENU)) {
  await scenario(`login:${spec.role}`, async () => {
    const { page } = await session(email);
    await page.goto(BASE + "/dashboard");
    await page.waitForSelector("nav", { timeout: 10000 });
    await sleep(1200);
    const nav = await page.locator("nav").first().innerText();
    for (const h of spec.has) assert(nav.includes(h), `в меню нет «${h}»`);
    for (const h of spec.not || []) assert(!nav.includes(h), `в меню не должно быть «${h}»`);
    await shot(page, `desktop-${spec.role}-dashboard`);
    return "меню: " + nav.split("\n").filter(Boolean).slice(0, 12).join(",");
  });
}

await scenario("login:wrong-password-and-route-guard", async () => {
  const { ctx, page } = await newCtx(browser);
  await page.goto(BASE + "/login");
  await page.getByLabel("Email").fill("director@corp.kg");
  await page.getByLabel("Пароль").fill("wrong-pass");
  await page.getByRole("button", { name: /войти/i }).click();
  await page.waitForSelector("[role=alert], [data-sonner-toast]", { timeout: 8000 });
  assert(page.url().includes("/login"), "остались на /login");
  await shot(page, "desktop-login-error");
  await ctx.close();
  // сотрудник по прямой ссылке на /audit и /reports
  const e = await session("emp1.it@corp.kg");
  for (const p of ["/audit", "/reports"]) {
    await e.page.goto(BASE + p); await sleep(1200);
    const txt = await e.page.locator("body").innerText();
    assert(/нет доступа|403|не найден|недоступ/i.test(txt) || !e.page.url().endsWith(p), `${p} открылся сотруднику: ${txt.slice(0, 80)}`);
  }
});

// ---------------------------------------------------------------- 2. задача: UI-цикл
await scenario("task:create-assign-start-review-return-complete", async () => {
  const head = await session("head.it@corp.kg");
  const emp = await session("emp1.it@corp.kg");
  const empMe = await user("emp1.it@corp.kg");
  const title = `E2E задача ${STAMP}`;
  const p = head.page;
  await p.goto(BASE + "/tasks/all");
  await p.getByRole("button", { name: /^Задача$/ }).first().click();
  const dlg = p.getByRole("dialog");
  await dlg.getByLabel("Название").fill(title);
  await pickOption(p, dlg.getByLabel("Отдел"), "IT");
  const picker = dlg.getByLabel("Исполнитель");
  await picker.click();
  await picker.fill(empMe.last_name.slice(0, 4));
  await p.getByRole("listbox").getByRole("option").first().click();
  await dlg.getByLabel("Дедлайн").fill(dt(new Date(Date.now() + 3 * 864e5)));
  const rr = dlg.getByLabel("Требуется проверка");
  if (!(await rr.isChecked())) await rr.check();
  await shot(p, "desktop-task-create-dialog");
  await dlg.getByRole("button", { name: "Создать задачу" }).click();
  await p.waitForURL(/\/tasks\/task\//, { timeout: 10000 });
  state.taskUrl = p.url();
  state.taskId = state.taskUrl.split("/").pop();
  await p.getByText(title).first().waitFor();
  // проверка через API: статус assigned, requires_review
  const tk = await token("head.it@corp.kg");
  let d = (await api(tk, "GET", `/tasks/${state.taskId}/`)).data;
  assert(d.status === "assigned", "статус " + d.status);
  if (!d.requires_review) {
    // включаем проверку (PATCH) — сценарий требует цикл проверки
    const r = await api(tk, "PATCH", `/tasks/${state.taskId}/`, { requires_review: true });
    assert(r.status === 200, "PATCH requires_review " + r.status);
  }
  // исполнитель: взять в работу
  const e = emp.page;
  await e.goto(state.taskUrl);
  await e.getByRole("button", { name: "Взять в работу" }).click();
  await e.getByText(/В работе/).first().waitFor({ timeout: 8000 });
  // исполнитель не видит «Завершить» при требуемой проверке
  const completeBtn = await e.getByRole("button", { name: /^Завершить$/ }).count();
  assert(completeBtn === 0, "исполнителю показана кнопка «Завершить» при requires_review");
  await e.getByRole("button", { name: "Отправить на проверку" }).click();
  await e.getByText(/На проверке/).first().waitFor({ timeout: 8000 });
  await shot(e, "desktop-task-on-review-employee");
  // начальник: вернуть с причиной
  await p.goto(state.taskUrl);
  await p.getByRole("button", { name: "Вернуть на доработку" }).click();
  const rd = p.getByRole("dialog");
  await rd.getByRole("textbox").first().fill("Нет акта сверки (E2E)");
  await rd.getByRole("button", { name: /Вернуть/ }).last().click();
  await rd.waitFor({ state: "hidden", timeout: 8000 });
  for (let i = 0; i < 10; i++) { await sleep(400); if ((await api(tk, "GET", `/tasks/${state.taskId}/`)).data.status === "in_progress") break; }
  // исполнитель снова сдаёт, начальник принимает
  await e.goto(state.taskUrl);
  await e.getByRole("button", { name: "Отправить на проверку" }).click();
  await e.getByText(/На проверке/).first().waitFor({ timeout: 8000 });
  await p.goto(state.taskUrl);
  await p.getByRole("button", { name: "Принять" }).click();
  const ad = p.getByRole("dialog");
  if (await ad.count()) {
    await pickOption(p, ad.getByLabel("Оценка качества"), "5").catch(() => {});
    await ad.getByRole("button", { name: /Принять/ }).last().click();
    await ad.waitFor({ state: "hidden", timeout: 8000 });
  }
  for (let i = 0; i < 10; i++) { await sleep(400); if ((await api(tk, "GET", `/tasks/${state.taskId}/`)).data.status === "done") break; }
  d = (await api(tk, "GET", `/tasks/${state.taskId}/`)).data;
  assert(d.status === "done", "итоговый статус " + d.status);
  // история
  await p.goto(state.taskUrl + "?tab=history"); await sleep(1200);
  const hist = await p.locator("main").innerText();
  assert(hist.includes("Нет акта сверки"), "в истории нет причины возврата");
  await shot(p, "desktop-task-history");
  return "done; история содержит причину возврата";
});

await scenario("task:comment-and-ws-notification", async () => {
  assert(state.taskId, "нет задачи из предыдущего сценария");
  const emp = await session("emp1.it@corp.kg");
  const head = await session("head.it@corp.kg");
  const text = `Комментарий E2E ${STAMP}`;
  await emp.page.goto(BASE + "/dashboard"); await sleep(1500);
  const unreadBefore = await (await api(await token("emp1.it@corp.kg"), "GET", "/notifications/")).data.unread_count;
  await head.page.goto(state.taskUrl + "?tab=comments");
  await head.page.getByPlaceholder("Напишите комментарий…").fill(text);
  await head.page.getByRole("button", { name: "Отправить" }).click();
  await head.page.getByText(text).first().waitFor({ timeout: 8000 });
  // WS: исполнитель на dashboard без перезагрузки получает уведомление (счётчик колокольчика)
  let got = false;
  for (let i = 0; i < 12 && !got; i++) {
    await sleep(500);
    const label = await emp.page.getByRole("button", { name: /Уведомления/ }).first().getAttribute("aria-label");
    const m = /(\d+)/.exec(label || "");
    got = m && Number(m[1]) > unreadBefore;
  }
  assert(got, "счётчик непрочитанных не вырос по WebSocket без перезагрузки");
  await emp.page.getByRole("button", { name: /Уведомления/ }).first().click();
  await sleep(600);
  await shot(emp.page, "desktop-notifications-ws");
  await emp.page.keyboard.press("Escape");
  return "WS-уведомление получено";
});

// ---------------------------------------------------------------- 3. Kanban drag
await scenario("kanban:drag-assigned-to-in_progress", async () => {
  const hTok = await token("head.it@corp.kg");
  const empMe = await user("emp1.it@corp.kg");
  const dep = (await user("head.it@corp.kg")).department.id;
  const title = `E2E kanban ${STAMP}`;
  const c = await api(hTok, "POST", "/tasks/", { title, department_id: dep, assignee_id: empMe.id, deadline: new Date(Date.now() + 4 * 864e5).toISOString(), requires_review: false }, { "Idempotency-Key": crypto.randomUUID() });
  assert(c.status === 201, "create " + c.status);
  state.kanbanId = c.data.id;
  const e = await session("emp1.it@corp.kg");
  await e.page.goto(BASE + "/tasks/kanban");
  const card = e.page.locator("[draggable=true]", { hasText: title }).first();
  await card.waitFor({ timeout: 10000 });
  const target = e.page.getByRole("region", { name: "В работе" }).or(e.page.locator("[aria-label='В работе']")).first();
  // карточка может быть ниже сгиба (колонка «Назначена» растёт от прогона к прогону), а высокая колонка-цель после прокрутки
  // частично за экраном: HTML5-drag Playwright с прокруткой ненадёжен -> карточку в зону видимости, бросок — в видимую часть колонки.
  await e.page.waitForLoadState("networkidle").catch(() => {});
  await card.scrollIntoViewIfNeeded();
  const tb = await target.boundingBox();
  await card.dragTo(target, { targetPosition: { x: tb.width / 2, y: Math.max(60, 60 - tb.y) } });
  await sleep(1500);
  const d = (await api(await token("emp1.it@corp.kg"), "GET", `/tasks/${c.data.id}/`)).data;
  assert(d.status === "in_progress", "после drag статус " + d.status);
  await shot(e.page, "desktop-kanban-after-drag");
  return "drag → in_progress";
});

// ---------------------------------------------------------------- 4. документы
await scenario("documents:upload-version-preview-download", async () => {
  const head = await session("head.it@corp.kg");
  const p = head.page;
  await p.goto(BASE + "/documents");
  await p.getByRole("button", { name: /Загрузить/ }).first().click();
  const dlg = p.getByRole("dialog");
  await dlg.locator("input[type=file]").setInputFiles(path.join(fx, "e2e-doc-v1.pdf"));
  await dlg.getByLabel("Название").fill(`E2E документ ${STAMP}`);
  const sel = dlg.getByLabel("Категория");
  await selectOptionsOf(sel).nth(1).waitFor({ state: "attached", timeout: 8000 });
  const opts = (await selectOptionsOf(sel).allTextContents()).map((o) => o.trim());
  const want = opts.find((o) => /Инструкц|IT/i.test(o));
  assert(want, "нет категории IT: " + opts.join(","));
  await pickOption(p, sel, want);
  await dlg.getByRole("button", { name: /Загрузить/ }).last().click();
  await p.waitForURL(/\/documents\/document\//, { timeout: 15000 });
  state.docUrl = p.url();
  state.docId = p.url().split("/").pop();
  // версия 2
  await p.getByRole("button", { name: "Новая версия" }).click();
  const vd = p.getByRole("dialog");
  await vd.locator("input[type=file]").setInputFiles(path.join(fx, "e2e-doc-v2.pdf"));
  await vd.getByLabel(/Комментарий/).fill("v2 E2E");
  await vd.getByRole("button", { name: /Загрузить|Сохранить/ }).last().click();
  await p.getByText("Версия загружена").first().waitFor({ timeout: 10000 }).catch(() => {});
  await p.goto(state.docUrl + "?tab=versions"); await sleep(1200);
  const body = await p.locator("main").innerText();
  assert(/v2/.test(body) && /v1/.test(body), "в списке версий нет v1/v2");
  // предпросмотр PDF
  await p.getByRole("button", { name: "Предпросмотр версии 1" }).click();
  await p.locator("iframe, object, embed, img[src^='blob:']").first().waitFor({ timeout: 10000 });
  await sleep(1500);
  await shot(p, "desktop-document-preview-pdf");
  await p.keyboard.press("Escape");
  // скачивание
  const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 10000 }), p.getByRole("button", { name: "Скачать версию 2" }).click()]);
  const f = path.join(fx, "downloaded.pdf"); await dl.saveAs(f);
  const buf = fs.readFileSync(f);
  assert(buf.slice(0, 5).toString() === "%PDF-" && buf.toString("latin1").includes("v2"), "скачан не файл v2");
  fs.unlinkSync(f);
  return `doc ${state.docId}, версии 1+2, скачивание v2 ок`;
});

await scenario("documents:image-preview", async () => {
  const hTok = await token("head.it@corp.kg");
  const cats = (await api(hTok, "GET", "/document-categories/")).data;
  const cat = (cats.results || cats).find((c) => c.code === "it_manuals") || (cats.results || cats)[0];
  const fd = new FormData();
  fd.append("file", new Blob([fs.readFileSync(path.join(fx, "e2e-image.png"))], { type: "image/png" }), "e2e-image.png");
  fd.append("title", `E2E картинка ${STAMP}`); fd.append("category_id", cat.id);
  const r = await api(hTok, "POST", "/documents/upload/", fd, { "Idempotency-Key": crypto.randomUUID() });
  assert(r.status === 201, "upload png " + r.status + JSON.stringify(r.data).slice(0, 150));
  const head = await session("head.it@corp.kg");
  await head.page.goto(`${BASE}/documents/document/${r.data.id}`);
  await head.page.getByRole("button", { name: "Предпросмотр" }).first().click();
  await head.page.locator("img[src^='blob:'], iframe").first().waitFor({ timeout: 10000 });
  await sleep(800);
  await shot(head.page, "desktop-document-preview-image");
  return "картинка отображается";
});

await scenario("documents:idor-confidential-hidden-from-it-employee", async () => {
  const dTok = await token("director@corp.kg");
  const all = (await api(dTok, "GET", "/documents/?page_size=100")).data.results;
  const secret = all.filter((x) => x.confidentiality === "confidential");
  assert(secret.length >= 2, "нет демо-конфиденциальных документов");
  const e = await session("emp1.it@corp.kg");
  const eTok = await token("emp1.it@corp.kg");
  for (const s of secret) {
    for (const suffix of ["", "download/", "download/?inline=true", "access/"]) {
      const r = await api(eTok, "GET", `/documents/${s.id}/${suffix}`);
      assert(r.status === 404, `IT видит ${s.title} ${suffix}: ${r.status}`);
    }
    const r = await api(eTok, "GET", `/documents/${s.id}/download/?version=${s.current_version.id}`);
    assert(r.status === 404, "download?version " + r.status);
    // UI: прямая ссылка
    await e.page.goto(`${BASE}/documents/document/${s.id}`); await sleep(1500);
    const txt = await e.page.locator("main").innerText();
    assert(/не найден|недоступ/i.test(txt), `UI показал документ ${s.title}: ${txt.slice(0, 80)}`);
    assert(!txt.includes(s.title.replace("Демо: ", "")) || /не найден|недоступ/i.test(txt), "название просочилось");
  }
  await shot(e.page, "desktop-document-idor-404");
  await e.page.goto(BASE + "/documents"); await sleep(1500);
  const list = await e.page.locator("main").innerText();
  assert(!/Демо: (Зарплатные|Судебные)/.test(list), "в списке документов IT-сотрудника есть конфиденциальные");
  await shot(e.page, "desktop-documents-employee");
  return `скрыто ${secret.length} конфиденциальных документов (GET/download/inline/access/version, UI)`;
});

// ---------------------------------------------------------------- 5. календарь
async function createEvent(page, title, location) {
  await page.goto(BASE + "/calendar"); await sleep(1500);
  await page.getByRole("button", { name: /Создать событие/ }).first().click();
  const dlg = page.getByRole("dialog");
  await dlg.getByLabel("Название").fill(title);
  const start = new Date(Date.now() + 2 * 3600e3);
  await dlg.getByLabel("Начало").fill(dt(start));
  await dlg.getByLabel("Окончание").fill(dt(new Date(start.getTime() + 3600e3)));
  if (location) await dlg.getByLabel("Место").fill(location);
  await dlg.getByRole("button", { name: /Создать|Сохранить/ }).last().click();
}
await scenario("calendar:create-event-and-view", async () => {
  const head = await session("head.it@corp.kg");
  const p = head.page;
  await p.goto(BASE + "/calendar"); await sleep(1500);
  await shot(p, "desktop-calendar");
  const title = `E2E событие ${STAMP}`;
  await createEvent(p, title, "Переговорная 1");
  await p.getByText(title).first().waitFor({ timeout: 10000 });
  await shot(p, "desktop-calendar-event");
  const r = await api(await token("head.it@corp.kg"), "GET", `/calendar/events/?start=${new Date(Date.now()-864e5).toISOString()}&end=${new Date(Date.now()+7*864e5).toISOString()}`);
  assert(r.status === 200, "API календаря " + r.status);
  return "событие создано и показано";
});
// Известный дефект: пустое «Место» фронт отправляет как null, backend отвечает 400 «Это поле не может быть пустым».
await scenario("calendar:create-event-without-location(BUG)", async () => {
  const head = await session("head.it@corp.kg");
  const title = `E2E без места ${STAMP}`;
  await createEvent(head.page, title, "");
  await head.page.getByText(title).first().waitFor({ timeout: 6000 }).catch(() => { throw new Error("событие без места не создано (UI: 400 «Это поле не может быть пустым»)"); });
});

// ---------------------------------------------------------------- 6. отчёты и экспорт
await scenario("reports:view-and-export-xlsx-pdf-csv", async () => {
  const d = await session("director@corp.kg");
  const p = d.page;
  await p.goto(BASE + "/reports"); await sleep(2000);
  await shot(p, "desktop-reports");
  const sizes = {};
  for (const f of ["XLSX", "PDF", "CSV"]) {
    const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 30000 }), p.getByRole("button", { name: f, exact: true }).click()]);
    const fp = path.join(fx, "report." + f.toLowerCase()); await dl.saveAs(fp);
    const b = fs.readFileSync(fp); sizes[f] = b.length;
    if (f === "XLSX") assert(b.slice(0, 2).toString() === "PK", "XLSX не zip");
    if (f === "PDF") assert(b.slice(0, 5).toString() === "%PDF-", "PDF без сигнатуры");
    if (f === "CSV") assert(b.length > 20, "пустой CSV");
    fs.unlinkSync(fp);
  }
  for (const tab of ["Отделы", "Сотрудники"]) { await p.getByRole("tab", { name: tab }).click().catch(() => p.getByText(tab, { exact: true }).first().click()); await sleep(1200); }
  await shot(p, "desktop-reports-employees");
  // сотрудник не имеет экспорта
  const eTok = await token("emp1.it@corp.kg");
  const r = await api(eTok, "GET", "/reports/overview/");
  assert(r.status === 403, "сотрудник получил отчёт: " + r.status);
  return "размеры: " + JSON.stringify(sizes);
});

// ---------------------------------------------------------------- 7. аудит
await scenario("audit:director-sees-log-and-employee-cannot", async () => {
  const d = await session("director@corp.kg");
  await d.page.goto(BASE + "/audit"); await sleep(2000);
  const txt = await d.page.locator("main").innerText();
  assert(/Вход в систему|Задача|Документ|создан/i.test(txt), "журнал пуст/не отрисован: " + txt.slice(0, 100));
  await shot(d.page, "desktop-audit");
  const r = await api(await token("emp1.it@corp.kg"), "GET", "/audit/");
  assert(r.status === 403, "сотрудник читает аудит " + r.status);
  const o = await api(await token("observer@corp.kg"), "GET", "/audit/");
  assert(o.status === 403, "наблюдатель читает аудит " + o.status);
});

await scenario("observer:read-only", async () => {
  const o = await session("observer@corp.kg");
  await o.page.goto(BASE + "/tasks/all"); await sleep(1500);
  const btn = await o.page.getByRole("button", { name: /^Задача$/ }).count();
  const r = await api(await token("observer@corp.kg"), "POST", "/tasks/", { title: "x", department_id: (await user("head.it@corp.kg")).department.id }, { "Idempotency-Key": crypto.randomUUID() });
  assert(r.status === 403, "наблюдатель создал задачу: " + r.status);
  await shot(o.page, "desktop-observer-tasks");
  return `кнопка «Задача» у наблюдателя: ${btn}`;
});

// ---------------------------------------------------------------- 8. mobile 375
await scenario("mobile:375-key-pages", async () => {
  const { ctx, page } = await newCtx(browser, { mobile: true });
  for (let i = 0; i < 5; i++) { try { await uiLogin(page, "director@corp.kg"); break; } catch (e) { if (i === 4) throw e; await sleep(8000); } }
  const pages = { dashboard: "/dashboard", tasks: "/tasks/all", kanban: "/tasks/kanban", documents: "/documents", calendar: "/calendar", reports: "/reports", audit: "/audit", notifications: "/notifications" };
  const overflow = [];
  for (const [n, p] of Object.entries(pages)) {
    await page.goto(BASE + p); await sleep(1500);
    const w = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    if (w.sw > w.cw + 2) overflow.push(`${n}:${w.sw}>${w.cw}`);
    await shot(page, `mobile-${n}`);
  }
  if (state.taskUrl) { await page.goto(state.taskUrl); await sleep(1500); await shot(page, "mobile-task-detail"); }
  const errs = page.errors.slice();
  await ctx.close();
  assert(overflow.length === 0, "горизонтальный скролл: " + overflow.join(", "));
  assert(errs.length === 0, "ошибки консоли: " + errs.join(" ; "));
  return "горизонтального переполнения нет";
});

// ---------------------------------------------------------------- итог
const consoleErrors = {};
let csp = 0;
for (const [email, s] of Object.entries(sessions)) { csp += s.page.csp || 0; if (s.page.errors.length) consoleErrors[email] = s.page.errors; }
console.log("CSP inline-script console errors (known bug):", csp);
fs.writeFileSync(path.join(SHOTS, "..", "..", "..", "frontend", "e2e", "last-run.json"), JSON.stringify({ at: new Date().toISOString(), results, consoleErrors }, null, 2));
console.log("\nCONSOLE ERRORS:", JSON.stringify(consoleErrors, null, 1));
console.log(`\n${results.filter((r) => r.ok).length}/${results.length} passed`);
await browser.close();
