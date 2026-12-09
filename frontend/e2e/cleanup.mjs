// Удаляет данные, созданные E2E (название начинается с «E2E»), через API от имени директора.
import { apiLogin, api } from "./lib.mjs";
const t = await apiLogin("director@corp.kg");
let n = { tasks: 0, docs: 0, events: 0 };
const tasks = (await api(t, "GET", "/tasks/?search=E2E&page_size=100")).data.results || [];
for (const x of tasks) if (x.title.startsWith("E2E")) { const r = await api(t, "DELETE", `/tasks/${x.id}/`); if (r.status === 204) n.tasks++; }
const docs = (await api(t, "GET", "/documents/?search=E2E&page_size=100")).data.results || [];
for (const x of docs) if (x.title.startsWith("E2E")) { const r = await api(t, "DELETE", `/documents/${x.id}/`); if (r.status === 204) n.docs++; }
// события «только участники» видит только организатор (head.it) — удаляем от его имени
const h = await apiLogin("head.it@corp.kg");
const from = new Date(Date.now() - 30 * 864e5).toISOString(), to = new Date(Date.now() + 30 * 864e5).toISOString();
const ev = await api(h, "GET", `/calendar/events/?start=${from}&end=${to}`);
for (const x of Array.isArray(ev.data) ? ev.data : []) if ((x.title || "").startsWith("E2E") && x.kind === "event") { const r = await api(h, "DELETE", `/calendar/events/${x.id}/`); if (r.status === 204) n.events++; }
console.log("удалено", n);
