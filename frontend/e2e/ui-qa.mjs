// UI Quality Assurance: node e2e/ui-qa.mjs [--widths=320,375] [--pages=login,kanban] [--roles=dir,emp] [--no-shots] [--keep] [--tag=name]
// Страницы x ширины x роли; закрытое И открытое состояние всех выпадающих/всплывающих элементов.
// Проверки: a) иконка/стрелка по центру поля; b) текст не пересекается с иконкой; c) одинаковая высота в ряду;
// d) popover/dialog внутри viewport и не обрезан предком; e) нет горизонтального переполнения;
// f) текст не обрезан без многоточия; g) touch-цели >= 44px на < 768px.
// Скриншоты дефектов/открытых состояний -> docs/screenshots/ui-qa/, отчёт -> docs/screenshots/ui-qa/report.json.
// Нативный <select> в открытом состоянии не рисуется Playwright: его стрелка — наш ChevronDown (data-select-arrow),
// список опций рисует ОС и не может быть обрезан предками.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { BASE, launch, newCtx, uiLogin, sleep } from "./lib.mjs";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs/screenshots/ui-qa");
fs.mkdirSync(OUT, { recursive: true });
if (!process.argv.includes("--keep")) for (const f of fs.readdirSync(OUT)) if (f.endsWith(".png")) fs.unlinkSync(path.join(OUT, f)); // старые скриншоты прошлого прогона

const arg = (n, d) => {
  const a = process.argv.find((x) => x.startsWith(`--${n}=`));
  return a ? a.split("=")[1].split(",").filter(Boolean) : d;
};
const WIDTHS = arg("widths", ["320", "375", "390", "430", "768", "1024", "1280", "1440", "1920"]).map(Number);
const ONLY = arg("pages", null);
const ROLE_SET = arg("roles", ["dir", "emp"]);
const SHOTS = !process.argv.includes("--no-shots");
// --tag=x -> отчёт report-x.json (параллельные прогоны по ролям/ширинам вместе с --keep не перетирают друг друга)
const TAG = arg("tag", [""])[0];
const REPORT = TAG ? `report-${TAG}.json` : "report.json";
// acc, chief, mgr - финансовые роли для экранов оплат, operator - для обучения (в seed_demo их нет)
const ROLES = {
  dir: "director@corp.kg", emp: "emp1.it@corp.kg", operator: "qa.operator@corp.kg",
  acc: "acc@corp.kg", chief: "chief@corp.kg", mgr: "mgr@corp.kg",
};

// ---------------------------------------------------------------- проверки в браузере
const CHECKS = `(() => {
  const W = innerWidth, H = innerHeight, TOL = 2;
  const out = [];
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== "hidden" && cs.display !== "none" && cs.opacity !== "0";
  };
  const sig = (el) => {
    const t = (el.getAttribute("aria-label") || el.textContent || "").trim().replace(/\\s+/g, " ").slice(0, 28);
    const c = (typeof el.className === "string" ? el.className : "").split(/\\s+/).filter(Boolean).slice(0, 3).join(".");
    return el.tagName.toLowerCase() + (el.id ? "#" + el.id.replace(/[:]/g, "") .slice(0, 6) : "") + (c ? "." + c : "") + (t ? ' "' + t + '"' : "");
  };
  const add = (type, el, detail) => out.push({ type, el: sig(el), detail });
  const inDlg = (el) => !!el.closest('[role=dialog],[role=menu],[role=listbox],[data-radix-popper-content-wrapper]');
  const ctx = document.querySelector('[role=dialog],[role=menu]') ? "open" : "closed";
  const scope = (el) => {
    // если открыт modal — проверяем только его (фон inert)
    const m = document.querySelector('[role=dialog][data-state=open]');
    return !m || m.contains(el) || el.closest("[data-radix-popper-content-wrapper]");
  };

  // (e) горизонтальное переполнение документа
  const se = document.scrollingElement;
  if (se.scrollWidth > W + 1) add("overflow-x", document.body, "scrollWidth " + se.scrollWidth + " > " + W);

  // (e) элементы за правым краем (если не обрезаны прокручиваемым/скрывающим предком внутри экрана)
  const all = [...document.querySelectorAll("body *")].filter((e) => !e.closest("svg") || e.tagName === "svg");
  const clippedByAncestor = (el) => {
    for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (/(auto|scroll|hidden|clip)/.test(cs.overflowX) && p.getBoundingClientRect().right <= W + 1) return true;
    }
    return false;
  };
  const flagged = new Set();
  for (const el of all) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.position === "fixed" && el.getBoundingClientRect().right > W + 1 && el.closest("[data-sonner-toaster]")) continue;
    if (el.closest(".sr-only,[data-sonner-toaster],.recharts-wrapper,.fc-scroller")) continue;
    const r = el.getBoundingClientRect();
    if (r.right > W + 1.5 && r.left < W && !clippedByAncestor(el) && !flagged.has(el.parentElement)) {
      flagged.add(el);
      add("exceeds-right-edge", el, "right=" + Math.round(r.right) + " > " + W);
    }
  }

  // (a)(b) иконки внутри полей
  // скрытый нативный select внутри Pill Select (aria-hidden, sr-only) — не поле; поле — кнопка-капсула [data-select-trigger]
  const fields = [...document.querySelectorAll("input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=file]),select:not([aria-hidden=true]),textarea")].filter((e) => vis(e) && scope(e));
  const pills = [...document.querySelectorAll("[data-select-trigger]")].filter((e) => vis(e) && scope(e));
  for (const b of pills) {
    const br = b.getBoundingClientRect(), cs = getComputedStyle(b);
    const arrow = b.querySelector("[data-select-arrow]");
    if (!arrow) { add("pill-no-arrow", b, "нет стрелки"); continue; }
    const ar = arrow.getBoundingClientRect();
    if (Math.abs((ar.top + ar.height / 2) - (br.top + br.height / 2)) > TOL) add("icon-not-centered", b, "arrow cy=" + (ar.top + ar.height / 2).toFixed(1) + " field cy=" + (br.top + br.height / 2).toFixed(1));
    if (ar.right > br.right - 4 || ar.left < br.left) add("pill-arrow-outside", b, "стрелка вне капсулы");
    const label = [...b.querySelectorAll(":scope > span > span:not([data-sizer])")][0];
    if (label) {
      const lr = label.getBoundingClientRect();
      if (lr.right > ar.left - 2) add("text-icon-overlap", b, "текст до x=" + lr.right.toFixed(1) + ", стрелка с x=" + ar.left.toFixed(1));
      if (Math.abs((lr.top + lr.height / 2) - (br.top + br.height / 2)) > TOL) add("text-not-centered", b, "text cy=" + (lr.top + lr.height / 2).toFixed(1));
      if (label.scrollWidth > label.clientWidth + 1 && getComputedStyle(label).textOverflow !== "ellipsis") add("text-clipped", b, "без многоточия");
    }
    if (parseFloat(cs.borderTopLeftRadius) < br.height / 2 - 1) add("pill-radius", b, "radius " + cs.borderTopLeftRadius + " < h/2");
    if (W < 768 && br.height < 44) add("touch-target", b, "h=" + Math.round(br.height));
  }
  for (const f of fields) {
    const fr = f.getBoundingClientRect();
    const wrap = f.parentElement;
    const icons = wrap ? [...wrap.children].filter((c) => c !== f && vis(c) && (c.tagName.toLowerCase() === "svg" || c.querySelector?.("svg")) && getComputedStyle(c).position === "absolute") : [];
    // иконки в лейбле-обёртке: input внутри <label class=relative>, svg — сосед
    const cs = getComputedStyle(f);
    for (const ic of icons) {
      const ir = ic.getBoundingClientRect();
      if (f.tagName !== "TEXTAREA" && Math.abs((ir.top + ir.height / 2) - (fr.top + fr.height / 2)) > TOL)
        add("icon-not-centered", f, "icon cy=" + (ir.top + ir.height / 2).toFixed(1) + " field cy=" + (fr.top + fr.height / 2).toFixed(1));
      // (b) пересечение текста и иконки
      const padL = parseFloat(cs.paddingLeft), padR = parseFloat(cs.paddingRight);
      const onRight = ir.left + ir.width / 2 > fr.left + fr.width / 2;
      let text = f.tagName === "SELECT" ? (f.selectedOptions[0]?.textContent || "") : (f.value || f.placeholder || "");
      const cv = document.createElement("canvas").getContext("2d");
      cv.font = cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
      const tw = cv.measureText(text).width;
      if (onRight) {
        const free = ir.left - (fr.left + padL);
        if (padR < fr.right - ir.left + 2) add("text-icon-overlap", f, "padding-right " + padR + " < icon zone " + (fr.right - ir.left).toFixed(1));
        else if (tw > free && f.tagName !== "SELECT" && cs.textOverflow !== "ellipsis" && text) { /* input сам обрежет по padding */ }
      } else if (padL < ir.right - fr.left + 2) add("text-icon-overlap", f, "padding-left " + padL + " < icon zone " + (ir.right - fr.left).toFixed(1));
    }
    // select: обязательно наша стрелка (иначе нативная — зависит от ОС)
    if (f.tagName === "SELECT" && (cs.appearance !== "none" || !f.parentElement.querySelector("[data-select-arrow]")))
      add("native-select-arrow", f, "нативная стрелка select (appearance=" + cs.appearance + ")");
    // date/time: единая высота
    if (/^(date|datetime-local|time|month)$/.test(f.type) && Math.abs(fr.height - 44) > TOL) add("date-height", f, "h=" + fr.height);
    // (f) значение select/input обрезано без многоточия
    if (f.tagName === "SELECT" && f.scrollWidth > f.clientWidth + 1 && cs.textOverflow !== "ellipsis") add("text-clipped", f, "select scrollWidth " + f.scrollWidth + " > " + f.clientWidth);
    // (g) высота полей
    const par = f.parentElement, parR = par.getBoundingClientRect();
    const boxed = par && parR.height >= 43.5 && getComputedStyle(par).boxShadow !== "none";
    if (W < 768 && fr.height < 44 && f.tagName !== "TEXTAREA" && !boxed) add("touch-target", f, "h=" + Math.round(fr.height));
  }

  // (c) одинаковая высота в ряду
  const fieldItem = (el) => {
    if (!vis(el)) return null;
    if (el.matches("[data-select-wrap]")) return el;
    if (el.matches("input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=file]),select")) return el;
    const inner = el.querySelector(":scope > input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=file])");
    if (inner && el.matches("label,div") && getComputedStyle(el).position === "relative") return el;
    return null;
  };
  const containers = new Set();
  [...fields, ...pills].forEach((f) => { let p = f.parentElement; if (p?.matches("[data-select-wrap]") || fieldItem(p) === p && p !== f) p = p.parentElement; if (p) containers.add(p); });
  for (const c of containers) {
    const items = [...c.children].map((ch) => ({ el: ch, fi: fieldItem(ch), btn: ch.matches("button,a[role=button]") && vis(ch) && ch.getBoundingClientRect().height >= 36 })).filter((x) => x.fi || x.btn);
    if (items.length < 2) continue;
    const rows = [];
    for (const it of items) {
      const r = it.el.getBoundingClientRect();
      const row = rows.find((x) => Math.abs(x.cy - (r.top + r.height / 2)) < 6);
      if (row) row.items.push({ ...it, h: r.height }); else rows.push({ cy: r.top + r.height / 2, items: [{ ...it, h: r.height }] });
    }
    for (const row of rows) {
      if (row.items.filter((x) => x.fi).length < 1 || row.items.length < 2) continue;
      const hs = row.items.map((x) => x.h);
      if (Math.max(...hs) - Math.min(...hs) > TOL) add("row-height-mismatch", row.items[0].el, "heights " + hs.map((h) => Math.round(h)).join("/"));
    }
  }

  // (d) popover / dialog внутри viewport и не обрезан предками
  for (const el of document.querySelectorAll('[role=menu],[role=listbox],[role=dialog],[role=tooltip],[data-radix-popper-content-wrapper] > *,[data-state=open][data-side]')) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.left < -1 || r.top < -1 || r.right > W + 1 || r.bottom > H + 1) add("popup-outside-viewport", el, "rect " + [r.left, r.top, r.right, r.bottom].map(Math.round).join(",") + " vs " + W + "x" + H);
    for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (/(hidden|clip|auto|scroll)/.test(cs.overflow + cs.overflowX + cs.overflowY) && getComputedStyle(el).position !== "fixed") {
        const pr = p.getBoundingClientRect();
        if (r.right > pr.right + 1 || r.left < pr.left - 1 || r.bottom > pr.bottom + 1 || r.top < pr.top - 1) { add("popup-clipped-by-ancestor", el, "ancestor " + sig(p)); break; }
      }
    }
    // содержимое диалога/меню не обрезано: внутренняя прокрутка допустима, но кнопки футера должны быть видимы
    if (el.getAttribute("role") === "dialog") {
      for (const b of el.querySelectorAll("button,a")) {
        if (!vis(b)) continue;
        const br = b.getBoundingClientRect();
        const sc = (() => { for (let p = b.parentElement; p && p !== el.parentElement; p = p.parentElement) { if (/(auto|scroll)/.test(getComputedStyle(p).overflowY) && p.scrollHeight > p.clientHeight + 1) return true; } return false; })();
        if (!sc && (br.right > r.right + 1 || br.left < r.left - 1 || br.bottom > r.bottom + 1)) add("dialog-button-clipped", b, "outside dialog");
      }
    }
  }

  // (f) текст обрезан без многоточия / вылезает за коробку кнопки, бейджа, ячейки
  const textEls = document.querySelectorAll("button,a,[role=tab],th,td,label,h1,h2,h3,h4,span.rounded-full,[class*=badge],option");
  for (const el of textEls) {
    if (!vis(el) || !scope(el) || el.closest(".sr-only,.fc,.recharts-wrapper")) continue;
    const cs = getComputedStyle(el);
    const hid = /(hidden|clip)/.test(cs.overflowX);
    if (hid && el.scrollWidth > el.clientWidth + 1 && cs.textOverflow !== "ellipsis" && cs.webkitLineClamp === "none" && !el.matches("select"))
      add("text-clipped", el, "scrollWidth " + el.scrollWidth + " > clientWidth " + el.clientWidth);
    if (/^(BUTTON|SPAN)$/.test(el.tagName) || el.matches("a[class*=rounded]")) {
      const er = el.getBoundingClientRect();
      const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let n, bad = null;
      while ((n = tw.nextNode())) {
        if (!n.textContent.trim()) continue;
        // текст внутри потомка с overflow:hidden/ellipsis обрезается им сам — это допустимо
        let p = n.parentElement, own = false;
        for (; p && p !== el.parentElement; p = p.parentElement) { const c = getComputedStyle(p); if (/(hidden|clip|auto|scroll)/.test(c.overflowX) || c.textOverflow === "ellipsis") { own = true; break; } }
        if (own) continue;
        const rg = document.createRange(); rg.selectNodeContents(n);
        const tr = rg.getBoundingClientRect();
        if (tr.width && (tr.right > er.right + 1.5 || tr.left < er.left - 1.5)) { bad = tr; break; }
      }
      if (bad) add("text-overflows-box", el, "text " + Math.round(bad.left) + ".." + Math.round(bad.right) + " vs box " + Math.round(er.left) + ".." + Math.round(er.right));
    }
  }

  // (g) touch-цели < 768px: навигация и кнопки
  if (W < 768) {
    for (const el of document.querySelectorAll("button,[role=tab],nav a,[role=menuitem],[role=menuitemradio],a[class*=rounded],.fc-button")) {
      if (!vis(el) || !scope(el) || el.closest(".recharts-wrapper,.sr-only") || el.hasAttribute("data-touch-ok")) continue;
      const r = el.getBoundingClientRect();
      const inline = getComputedStyle(el).display === "inline";
      if (inline) continue;
      if (r.height < 43.5 || (r.width < 43.5)) add("touch-target", el, Math.round(r.width) + "x" + Math.round(r.height));
    }
    for (const el of document.querySelectorAll("input[type=checkbox],input[type=radio]")) {
      if (!vis(el) || !scope(el)) continue;
      const lab = el.closest("label,td") || (el.id && document.querySelector('label[for="' + el.id + '"]'));
      const r = (lab || el).getBoundingClientRect();
      if (r.height < 43.5) add("touch-target", el, "checkbox/radio zone h=" + Math.round(r.height));
    }
  }
  return out;
})()`;

// ---------------------------------------------------------------- сценарии
const clickName = (re, opts = {}) => async (page) => {
  const loc = page.getByRole("button", { name: re }).filter({ visible: true }).first();
  await loc.waitFor({ timeout: 6000 });
  await loc.click(opts);
  await sleep(500);
};
const TASK_LINKS = [];
// диалог на карточке задачи: у разных задач разные права — перебираем несколько задач
const taskDialog = (re) => async (page) => {
  for (const href of [null, ...TASK_LINKS.slice(1, 8)]) {
    if (href) { await page.goto(BASE + href); await page.waitForLoadState("networkidle", { timeout: 6000 }).catch(() => {}); }
    const loc = page.getByRole("button", { name: re }).filter({ visible: true }).first();
    if (await loc.waitFor({ timeout: 2500 }).then(() => true, () => false)) { await loc.click(); await sleep(600); return; }
  }
  throw new Error("кнопка недоступна ни на одной из задач");
};
const tabsOf = (page) => page.getByRole("tab");

const STATES = [
  { id: "login", url: "/login", anon: true },
  { id: "dashboard", url: "/dashboard" },
  { id: "tasks-all", url: "/tasks/all" },
  { id: "tasks-my", url: "/tasks/my-tasks" },
  { id: "kanban", url: "/tasks/kanban" },
  { id: "task", url: "$task" },
  { id: "task-create-dialog", url: "/tasks/all", act: async (page) => {
    const hdr = page.getByRole("button", { name: /^Задача$|Создать задачу/ }).filter({ visible: true }).first();
    await hdr.click(); await sleep(600);
  } },
  { id: "task-edit-dialog", url: "$task", act: taskDialog(/Редактировать/) },
  { id: "task-assign-dialog", url: "$task", act: taskDialog(/Назначить исполнителя|Сменить исполнителя/) },
  { id: "departments", url: "/departments" },
  { id: "department", url: "$dept" },
  { id: "employees", url: "/employees" },
  { id: "employee", url: "$emp" },
  { id: "employee-create-dialog", url: "/employees", act: clickName(/Добавить сотрудника/) },
  { id: "documents", url: "/documents" },
  { id: "document-upload-dialog", url: "/documents", act: clickName(/Загрузить/) },
  { id: "document-categories", url: "/documents/categories" },
  { id: "document-category-dialog", url: "/documents/categories", act: clickName(/Создать категорию/) },
  { id: "document", url: "$doc" },
  { id: "calendar", url: "/calendar" },
  { id: "calendar-event-dialog", url: "/calendar", act: clickName(/Создать событие/) },
  { id: "approvals", url: "/approvals" },
  { id: "approvals-decided", url: "/approvals?tab=decided" },
  { id: "hr-offboarding", url: "/hr/offboarding" },
  { id: "hr-onboarding", url: "/hr/onboarding" },
  { id: "hr-positions", url: "/hr/positions" },
  { id: "hr-templates", url: "/hr/templates" },
  { id: "reports", url: "/reports" },
  { id: "notifications", url: "/notifications" },
  { id: "audit", url: "/audit" },
  { id: "settings-profile", url: "/settings?tab=profile" },
  { id: "settings-organization", url: "/settings?tab=organization" },
  { id: "settings-roles", url: "/settings?tab=roles" },
  { id: "me-schedule", url: "/me/schedule" },
  { id: "me-swaps", url: "/me/swaps" },
  { id: "staff-companies", url: "/staff/companies" },
  { id: "staff-branches", url: "/staff/branches" },
  { id: "work-shifts", url: "/work/shifts" },
  { id: "work-shift-dialog", url: "/work/shifts", act: clickName(/Добавить смену/) },
  { id: "work-shift-import-dialog", url: "/work/shifts", act: clickName(/Импорт из Excel/) },
  { id: "work-generate-dialog", url: "/work/shifts", act: clickName(/Заполнить по графикам/) },
  { id: "work-timesheet", url: "/work/timesheet" },
  { id: "work-timesheet-day", url: "/work/timesheet", act: async (page) => { await page.locator("table button[aria-label]").first().click(); await sleep(800); } },
  { id: "work-schedules", url: "/work/schedules" },
  { id: "work-schedule-dialog", url: "/work/schedules", act: clickName(/Создать график|Новый график/) },
  { id: "work-assign-dialog", url: "/work/schedules", act: clickName(/Назначить график/) },
  { id: "kiosk", url: "/kiosk" },
  { id: "work-checkpoints", url: "/work/checkpoints" },
  { id: "work-kiosks-dialog", url: "/work/checkpoints", act: clickName(/Экраны/) },
  { id: "work-overtime", url: "/work/overtime" },
  { id: "work-swaps", url: "/work/swaps" },
  { id: "me-absences", url: "/me/absences" },
  { id: "me-absence-dialog", url: "/me/absences", act: clickName(/Новая заявка/) },
  { id: "work-absences", url: "/work/absences?status=" },
  { id: "work-absences-balances", url: "/work/absences?tab=balances" },
  { id: "work-absence-dialog", url: "/work/absences", act: clickName(/Оформить отсутствие/) },
  { id: "search-ctrl-k", url: "/dashboard", act: async (page) => { await page.keyboard.press("Control+k"); await sleep(600); } },
  { id: "search-palette-typed", url: "/dashboard", act: async (page) => { await page.keyboard.press("Control+k"); await sleep(400); await page.keyboard.type("зад", { delay: 30 }); await sleep(1200); } },
  { id: "department-drawer", url: "/departments", act: clickName(/Создать отдел/) },
  { id: "employees-sorted", url: "/employees", act: async (page) => {
    const b = page.getByRole("columnheader", { name: /ФИО/ }).getByRole("button");
    if (await b.count()) { await b.click(); await sleep(800); }
  } },
  { id: "workspace-switcher", url: "/tasks/all", act: async (page) => {
    const b = page.getByRole("button", { name: /Рабочее пространство/ }).filter({ visible: true }).first();
    await b.waitFor({ timeout: 4000 }); await b.click({ timeout: 4000 }); await sleep(500);
  } },
  { id: "edu-students", url: "/education/students" },
  { id: "edu-student-register-drawer", url: "/education/students", act: clickName(/Зарегистрировать студента/) },
  { id: "edu-courses", url: "/education/courses" },
  { id: "edu-course-drawer", url: "/education/courses", act: clickName(/Создать курс/) },
  { id: "edu-groups", url: "/education/groups" },
  { id: "edu-group-drawer", url: "/education/groups", act: clickName(/Создать группу/) },
  // карточки: нужны студент и группа; роль operator (qa.operator) заводится в тестовой БД отдельно
  { id: "edu-student", url: "$student" },
  { id: "edu-student-status-dialog", url: "$student", act: clickName(/Сменить статус/) },
  { id: "edu-student-enroll-drawer", url: "$student", act: clickName(/Зачислить/) },
  { id: "edu-student-close-dialog", url: "$student", act: clickName(/Закрыть зачисление/) },
  { id: "edu-group", url: "$group" },
  { id: "edu-group-enroll-drawer", url: "$group", act: clickName(/Зачислить/) },
  { id: "edu-group-edit-drawer", url: "$group", act: clickName(/Редактировать/) },
  { id: "fin-invoices", url: "/finance/invoices" },
  { id: "fin-student-payments", url: "$fin" },
  { id: "fin-pay-drawer", url: "$fin", act: clickName(/^Принять оплату$/) },
  { id: "fin-schedule-dialog", url: "$stu", act: clickName(/^График/) },
  { id: "edu-student-payments", url: "$stu" },
  { id: "bottomnav-more", url: "/dashboard", mobileOnly: true, act: async (page) => {
    await page.getByRole("navigation", { name: /Основная навигация|Нижняя|bottom/i }).getByRole("button").last().click(); await sleep(600);
  } },
  { id: "profile-menu", url: "/dashboard", act: clickName(/Меню профиля|Профиль/) },
  { id: "notification-bell", url: "/dashboard", act: clickName(/Уведомления/) },
];

// ---------------------------------------------------------------- прогон
const defects = [];
const skipped = [];
const stats = { states: 0, popups: 0, checks: 0 };
const seen = new Set();
const safe = (s) => s.replace(/[^a-z0-9а-я]+/gi, "-").replace(/^-|-$/g, "").slice(0, 40);

async function record(page, role, w, stateId, label, list) {
  stats.checks++;
  const uniq = new Map();
  for (const d of list) uniq.set(d.type + "|" + d.el, d);
  let shot = null;
  for (const d of uniq.values()) {
    const key = [role, stateId, label, w, d.type, d.el].join("|");
    if (seen.has(key)) continue;
    seen.add(key);
    if (SHOTS && !shot) {
      shot = `${w}-${role}-${stateId}-${safe(label)}-${safe(d.type)}.png`;
      await page.screenshot({ path: path.join(OUT, shot) }).catch(() => {});
    }
    defects.push({ role, width: w, state: stateId, popup: label, ...d, screenshot: shot });
  }
}

async function ensureLoggedIn(page, email, url) {
  if (page.url().includes("/login")) {
    await sleep(3000);
    await uiLogin(page, email);
    await page.goto(BASE + url);
    await page.waitForLoadState("domcontentloaded");
  }
}

async function exploreTriggers(page, role, w, stateId, email) {
  // открыть каждый dropdown/popover/combobox (кастомные), проверить в открытом состоянии
  const sel = '[aria-haspopup="menu"],[aria-haspopup="listbox"],[aria-haspopup="dialog"],[role=combobox]:not(select),[data-state][aria-expanded]:not([aria-expanded=true]),[data-tooltip],[aria-describedby][data-state=closed]';
  const total = await page.locator(sel).count();
  const max = Math.min(total, 14);
  for (let i = 0; i < max; i++) {
    const loc = page.locator(sel).nth(i);
    if (!(await loc.isVisible().catch(() => false))) continue;
    const name = (await loc.getAttribute("aria-label").catch(() => "")) || ((await loc.innerText().catch(() => "")) || "").trim().slice(0, 20) || `trigger${i}`;
    try {
      await loc.scrollIntoViewIfNeeded({ timeout: 1500 });
      await loc.click({ timeout: 2500 });
      await sleep(350);
    } catch { continue; }
    stats.popups++;
    const list = await page.evaluate(CHECKS);
    const opened = await page.locator('[role=menu],[role=listbox],[role=dialog],[data-radix-popper-content-wrapper]').count();
    if (SHOTS && opened && i < 3) await page.screenshot({ path: path.join(OUT, `${w}-${role}-${stateId}-open-${safe(name)}.png`) }).catch(() => {});
    await record(page, role, w, stateId, "open-" + name, list);
    await page.keyboard.press("Escape");
    await sleep(200);
    // Escape закрывает меню; если сработал переход/диалог — возвращаемся
    if (!page.url().includes(stateId === "x" ? "" : "")) { /* noop */ }
  }
}

async function main() {
  const browser = await launch();
  const hrefs = {};
  for (const role of ROLE_SET) {
    const email = ROLES[role];
    const { ctx, page } = await newCtx(browser);
    const anon = await newCtx(browser); const anonPage = anon.page;
    await uiLogin(page, email).catch(async () => { await sleep(8000); await uiLogin(page, email); });
    // ссылки на карточки
    const grab = async (listUrl, sel) => {
      await page.goto(BASE + listUrl); await page.waitForSelector(sel, { timeout: 12000 }).catch(() => {});
      return page.locator(sel).first().getAttribute("href").catch(() => null);
    };
    hrefs.$task = await grab("/tasks/all", 'a[href*="/tasks/task/"]');
    TASK_LINKS.length = 0;
    TASK_LINKS.push(...(await page.locator('a[href*="/tasks/task/"]').evaluateAll((a) => [...new Set(a.map((x) => x.getAttribute("href")))])));
    hrefs.$dept = await grab("/departments", 'a[href*="/departments/department/"]');
    hrefs.$emp = await grab("/employees", 'a[href*="/employees/employee/"]');
    hrefs.$doc = await grab("/documents", 'a[href*="/documents/document/"]');
    // карточки с зачислениями: длинные названия ищем по демо-записям
    hrefs.$student = await grab("/education/students?search=" + encodeURIComponent("Абдырахманова"), 'a[href*="/education/students/student/"]');
    hrefs.$group = await grab("/education/groups", 'a[href*="/education/groups/group/"]:has-text("вечерняя")');
    if (!ONLY || ONLY.some((p) => p.startsWith("fin-"))) hrefs.$fin = await grab("/finance/invoices?search=Константинопольская", 'a[href*="/finance/students/"]');
    if (!ONLY || ONLY.some((p) => p === "edu-student-payments" || p === "fin-schedule-dialog")) hrefs.$stu = await grab("/education/students?search=Константинопольская", 'a[href*="/education/students/student/"]');
    console.log(`[${role}] links`, hrefs);

    for (const w of WIDTHS) {
      await page.setViewportSize({ width: w, height: w < 768 ? 800 : w >= 1920 ? 1080 : 820 });
      const mobile = w < 768;
      for (const st of STATES) {
        if (ONLY && !ONLY.includes(st.id)) continue;
        if (st.mobileOnly && !mobile) continue;
        if (st.anon && role !== ROLE_SET[0]) continue;
        const url = st.url.startsWith("$") ? hrefs[st.url] : st.url;
        if (!url) { skipped.push(`${role} ${st.id}: нет ссылки`); continue; }
        try {
          let pg = page;
          if (st.anon) {
            pg = anonPage;
            await pg.setViewportSize({ width: w, height: w < 768 ? 800 : 820 });
            await pg.goto(BASE + url);
          } else {
            await pg.goto(BASE + url);
            await pg.waitForLoadState("domcontentloaded");
            await sleep(500);
            await ensureLoggedIn(pg, email, url);
            await pg.waitForSelector("#main", { timeout: 12000 }).catch(() => {});
          }
          await pg.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
          await sleep(500);
          if (!st.anon && pg.url().includes("/login")) { skipped.push(`${role} ${st.id}@${w}: login redirect`); continue; }
          if (!st.anon && !pg.url().includes(url.split("?")[0]) && !st.url.startsWith("$")) { skipped.push(`${role} ${st.id}: redirect -> ${pg.url().replace(BASE, "")}`); continue; }
          if (st.act) {
            try { await st.act(pg); } catch (e) { skipped.push(`${role} ${st.id}@${w}: действие недоступно (${String(e.message).split("\n")[0].slice(0, 60)})`); continue; }
          }
          stats.states++;
          let list = await pg.evaluate(CHECKS);
          if (SHOTS && st.act) await pg.screenshot({ path: path.join(OUT, `${w}-${role}-${st.id}.png`) }).catch(() => {});
          await record(pg, role, w, st.id, "base", list);
          if (!st.act) await exploreTriggers(pg, role, w, st.id, email);
          // внутри диалога — тоже открыть вложенные (select у нас нативный, поэтому — popover'ы)
          if (st.act) await exploreTriggers(pg, role, w, st.id, email);
          // вкладки: пройти по каждой
          if (!st.act && !st.id.startsWith("settings")) {
            const tabs = await tabsOf(pg).count();
            for (let i = 0; i < Math.min(tabs, 6); i++) {
              const tb = tabsOf(pg).nth(i);
              if (!(await tb.isVisible().catch(() => false))) continue;
              const nm = ((await tb.innerText().catch(() => "")) || `tab${i}`).trim().slice(0, 18);
              await tb.click().catch(() => {}); await sleep(500);
              await record(pg, role, w, st.id, "tab-" + nm, await pg.evaluate(CHECKS));
            }
          }
        } catch (e) {
          skipped.push(`${role} ${st.id}@${w}: ошибка ${String(e.message).split("\n")[0].slice(0, 80)}`);
        }
      }
      process.stdout.write(`[${role}] ${w}px done, defects so far: ${defects.length}\n`);
    }
    await ctx.close(); await anon.ctx.close();
  }
  await browser.close();

  // отчёт
  const byType = {};
  for (const d of defects) (byType[d.type] ||= []).push(d);
  const report = { base: BASE, widths: WIDTHS, roles: ROLE_SET, stats, defectCount: defects.length, byType: Object.fromEntries(Object.entries(byType).map(([k, v]) => [k, v.length])), defects, skipped };
  fs.writeFileSync(path.join(OUT, REPORT), JSON.stringify(report, null, 2));
  console.log("\n=== UI QA ===", JSON.stringify(stats));
  console.table(Object.entries(byType).map(([type, v]) => ({ type, count: v.length, example: `${v[0].width}px ${v[0].state}/${v[0].popup}: ${v[0].el.slice(0, 50)} - ${v[0].detail.slice(0, 50)}` })));
  console.log(`Дефектов: ${defects.length}. Пропущено состояний: ${skipped.length}. Отчёт: docs/screenshots/ui-qa/${REPORT}`);
  if (skipped.length) console.log([...new Set(skipped.map((s) => s.replace(/@\d+/, "")))].slice(0, 40).join("\n"));
  process.exit(defects.length ? 1 : 0);
}
main().catch((e) => { console.error(e); process.exit(2); });
