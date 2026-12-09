import { useMemo, useRef, useState } from "react";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import timeGridPlugin from "@fullcalendar/timegrid";
import listPlugin from "@fullcalendar/list";
import interactionPlugin from "@fullcalendar/interaction";
import ruLocale from "@fullcalendar/core/locales/ru";
import type { DatesSetArg, EventClickArg, EventDropArg, EventInput } from "@fullcalendar/core";
import type { EventResizeDoneArg } from "@fullcalendar/interaction";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { calendarApi } from "@/api/endpoints";
import type { CalendarItem } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox, Select } from "@/components/ui/form";
import { Card, ErrorState, PageHeader } from "@/components/ui/misc";
import { UserIdPicker } from "@/components/UserPicker";
import { fromOrgTzToUtc, toOrgTz, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useCan, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { EventDialog, type EventDraft } from "./EventDialog";
import { t } from "@/i18n";

const pad = (n: number) => String(n).padStart(2, "0");
/** Date с «настенными» компонентами -> "YYYY-MM-DDTHH:mm:ss" без пояса. */
function naive(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}
/** FullCalendar работает в UTC-режиме: UTC-компоненты = время организации. */
function naiveFromFc(d: Date): string {
  return d.toISOString().slice(0, 19);
}

const COLORS: Record<string, { bg: string; fg: string }> = {
  meeting: { bg: "var(--primary)", fg: "var(--primary-foreground)" },
  event: { bg: "var(--info)", fg: "white" },
  other: { bg: "var(--muted-foreground)", fg: "var(--card)" },
  low: { bg: "var(--muted)", fg: "var(--foreground)" },
  medium: { bg: "color-mix(in oklch, var(--info) 22%, var(--card))", fg: "var(--foreground)" },
  high: { bg: "color-mix(in oklch, var(--warning) 45%, var(--card))", fg: "var(--foreground)" },
  critical: { bg: "color-mix(in oklch, var(--destructive) 35%, var(--card))", fg: "var(--foreground)" },
};

export function toFcEvent(it: CalendarItem, tz: string): EventInput {
  const c = COLORS[it.color_key] ?? COLORS.other;
  const base: EventInput = {
    id: `${it.kind}:${it.id}`,
    title: it.kind === "task_deadline" && it.task ? `T-${it.task.number} ${it.title}` : it.title,
    allDay: it.all_day,
    backgroundColor: it.is_overdue ? "var(--destructive)" : c.bg,
    textColor: it.is_overdue ? "white" : c.fg,
    borderColor: it.kind === "task_deadline" ? (it.is_overdue ? "var(--destructive)" : "var(--border)") : "transparent",
    editable: it.kind === "event" && it.can_edit,
    extendedProps: { item: it },
  };
  if (it.all_day) return { ...base, start: it.start, end: it.end };
  const start = naive(toOrgTz(it.start, tz));
  const end = it.kind === "task_deadline" ? undefined : naive(toOrgTz(it.end, tz));
  return { ...base, start, end, display: it.kind === "task_deadline" ? "block" : "auto" };
}

export default function CalendarPage() {
  useDocumentTitle(t("nav.calendar"));
  const tz = useOrgTz();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const url = useUrlState({ date: "", department: "", user: "", events: "1", deadlines: "1", view: "dayGridMonth" });
  const canCreate = useCan("calendar.create_events");
  const departments = useVisibleDepartments();
  const [range, setRange] = useState<{ start: string; end: string } | null>(null);
  const [dialog, setDialog] = useState<{ eventId?: string | null; draft?: EventDraft } | null>(null);
  usePageAction(canCreate ? { icon: Plus, label: t("cal.create"), onClick: () => setDialog({ draft: { all_day: false, start: "", end: "" } }) } : null);
  const calRef = useRef<FullCalendar>(null);

  const kinds = [url.get("events") === "1" ? "event" : "", url.get("deadlines") === "1" ? "task_deadline" : ""].filter(Boolean);
  const params = { start: range?.start, end: range?.end, kinds, department: url.get("department"), user: url.get("user") };
  const q = useQuery({
    queryKey: ["calendar", params],
    queryFn: () => calendarApi.items(params),
    enabled: !!range && kinds.length > 0,
    placeholderData: (p) => p,
  });
  const events = useMemo(() => (kinds.length ? (q.data ?? []).map((i) => toFcEvent(i, tz)) : []), [q.data, tz, kinds.length]);

  const onDatesSet = (arg: DatesSetArg) => {
    const start = fromOrgTzToUtc(naiveFromFc(arg.start), tz);
    const end = fromOrgTzToUtc(naiveFromFc(arg.end), tz);
    setRange((r) => (r && r.start === start && r.end === end ? r : { start, end }));
    if (arg.view.type !== url.get("view")) url.set({ view: arg.view.type });
  };

  const persist = async (info: EventDropArg | EventResizeDoneArg) => {
    const item = info.event.extendedProps.item as CalendarItem;
    const ev = info.event;
    try {
      if (ev.allDay) {
        const start = (ev.startStr ?? "").slice(0, 10);
        const end = (ev.endStr || ev.startStr || "").slice(0, 10);
        const endExclusive = end > start ? end : new Date(new Date(`${start}T00:00:00Z`).getTime() + 86400000).toISOString().slice(0, 10);
        await calendarApi.patch(item.id, { all_day: true, start_at: start, end_at: endExclusive });
      } else {
        const s = fromOrgTzToUtc(naiveFromFc(ev.start!), tz);
        const e = fromOrgTzToUtc(naiveFromFc(ev.end ?? new Date(ev.start!.getTime() + 3600_000)), tz);
        await calendarApi.patch(item.id, { all_day: false, start_at: s, end_at: e });
      }
      void qc.invalidateQueries({ queryKey: ["calendar"] });
    } catch (e) {
      info.revert();
      toastError(e);
    }
  };

  const onEventClick = (arg: EventClickArg) => {
    arg.jsEvent.preventDefault();
    const item = arg.event.extendedProps.item as CalendarItem;
    if (item.kind === "task_deadline") navigate(`/tasks/task/${item.id}`);
    else setDialog({ eventId: item.id });
  };

  const openCreate = (start: Date, end: Date, allDay: boolean) => {
    if (!canCreate) return;
    if (allDay) {
      const s = naiveFromFc(start).slice(0, 10);
      const eExcl = naiveFromFc(end).slice(0, 10);
      const eIncl = new Date(new Date(`${eExcl}T00:00:00Z`).getTime() - 86400000).toISOString().slice(0, 10);
      setDialog({ draft: { all_day: true, start: s, end: eIncl < s ? s : eIncl } });
    } else {
      setDialog({ draft: { all_day: false, start: naiveFromFc(start).slice(0, 16), end: naiveFromFc(end).slice(0, 16) } });
    }
  };

  const initialDate = url.get("date") || undefined;

  return (
    <div>
      <PageHeader
        title={t("nav.calendar")}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setDialog({ draft: { all_day: false, start: "", end: "" } })}>
              <Plus className="size-4" aria-hidden />
              {t("cal.create")}
            </Button>
          )
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Select aria-label={t("task.department")} className="w-auto" value={url.get("department")} onChange={(e) => url.set({ department: e.target.value })}>
          <option value="">{t("task.all_departments")}</option>
          {departments.data.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
        <div className="w-64">
          <UserIdPicker value={url.get("user") ? [url.get("user")] : []} onChange={(ids) => url.set({ user: ids[0] ?? "" })} placeholder={t("cal.filter_user")} />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <Checkbox checked={url.get("events") === "1"} onChange={(e) => url.set({ events: e.target.checked ? "1" : "0" })} />
          {t("cal.kind_events")}
        </label>
        <label className="flex items-center gap-2 text-sm">
          <Checkbox checked={url.get("deadlines") === "1"} onChange={(e) => url.set({ deadlines: e.target.checked ? "1" : "0" })} />
          {t("cal.kind_deadlines")}
        </label>
      </div>
      {q.isError && (
        <Card className="mb-4">
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      <Card className="p-2 sm:p-4">
        <FullCalendar
          ref={calRef}
          plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
          locales={[ruLocale]}
          locale="ru"
          firstDay={1}
          timeZone="UTC"
          initialView={url.get("view") || "dayGridMonth"}
          initialDate={initialDate}
          height="auto"
          nowIndicator
          selectable={canCreate}
          selectMirror
          dayMaxEvents
          navLinks
          headerToolbar={{ left: "prev,next today", center: "title", right: "timeGridDay,timeGridWeek,dayGridMonth,listMonth" }}
          buttonText={{ today: t("cal.today"), day: t("cal.day"), week: t("cal.week"), month: t("cal.month"), list: t("cal.list") }}
          views={{ listMonth: { buttonText: t("cal.list") } }}
          events={events}
          datesSet={onDatesSet}
          eventClick={onEventClick}
          select={(arg) => openCreate(arg.start, arg.end, arg.allDay)}
          eventDrop={(info) => void persist(info)}
          eventResize={(info) => void persist(info)}
          noEventsText={t("cal.empty")}
          allDayText={t("cal.all_day_short")}
        />
      </Card>
      <EventDialog open={!!dialog} onOpenChange={(o) => !o && setDialog(null)} eventId={dialog?.eventId} draft={dialog?.draft} />
    </div>
  );
}
