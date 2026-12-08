import { Link } from "react-router-dom";
import type { HistoryValue, TaskHistoryEvent, UserShort } from "@/api/types";
import { UserAvatar } from "./UserAvatar";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { t } from "@/i18n";

const DATE_RE = /^\d{4}-\d{2}-\d{2}T/;

export function formatHistoryValue(v: HistoryValue | undefined, tz: string): string {
  if (v == null || v === "") return "—";
  if (typeof v === "string") {
    if (DATE_RE.test(v)) return formatDateTime(v, tz);
    const st = t(`status.${v}`);
    if (st !== `status.${v}`) return st;
    const pr = t(`priority.${v}`);
    if (pr !== `priority.${v}`) return pr;
    return v;
  }
  if (typeof v === "object") {
    if ("full_name" in v && typeof v.full_name === "string") return v.full_name;
    if ("title" in v && typeof v.title === "string") return v.title;
  }
  return "—";
}

/** Человекочитаемое событие. Общий компонент: история задачи, /users/{id}/activity/, recent_activity. */
export function eventText(event: TaskHistoryEvent | "document_uploaded", oldV: HistoryValue, newV: HistoryValue, tz: string): string {
  const o = formatHistoryValue(oldV, tz);
  const n = formatHistoryValue(newV, tz);
  switch (event) {
    case "status_changed":
      return t("history.status_changed", { from: o, to: n });
    case "assigned":
      return t("history.assigned", { from: o, to: n });
    case "deadline_changed":
      return t("history.deadline_changed", { from: o, to: n });
    case "member_added":
    case "member_removed":
    case "attachment_added":
    case "attachment_removed":
    case "document_linked":
    case "document_unlinked":
      return t(`history.${event}`, { value: event.endsWith("added") || event.endsWith("linked") ? n : o });
    default:
      return t(`history.${event}`, { from: o, to: n });
  }
}

export function HistoryEntry({
  actor,
  event,
  oldValue,
  newValue,
  reason,
  createdAt,
  task,
  document,
}: {
  actor: UserShort | null;
  event: TaskHistoryEvent | "document_uploaded";
  oldValue: HistoryValue;
  newValue: HistoryValue;
  reason?: string;
  createdAt: string;
  task?: { id: string; number: number; title: string } | null;
  document?: { id: string; title: string } | null;
}) {
  const tz = useOrgTz();
  return (
    <li className="flex gap-3">
      <UserAvatar name={actor?.full_name ?? t("history.system")} src={actor?.avatar_url} size={28} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <p className="text-sm">
          <span className="font-medium">{actor?.full_name ?? t("history.system")}</span>{" "}
          <span className="text-muted-foreground">{eventText(event, oldValue, newValue, tz)}</span>
          {task && (
            <>
              {" "}
              <Link to={`/tasks/task/${task.id}`} className="font-medium text-primary hover:underline">
                T-{task.number} {task.title}
              </Link>
            </>
          )}
          {document && (
            <>
              {" "}
              <Link to={`/documents/document/${document.id}`} className="font-medium text-primary hover:underline">
                {document.title}
              </Link>
            </>
          )}
        </p>
        {reason && <p className="mt-0.5 text-sm text-muted-foreground italic">«{reason}»</p>}
        <p className="mt-0.5 text-xs text-muted-foreground">{formatDateTime(createdAt, tz)}</p>
      </div>
    </li>
  );
}
