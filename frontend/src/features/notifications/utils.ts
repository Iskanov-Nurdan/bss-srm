import type { AppNotification } from "@/api/types";

export function notificationLink(n: AppNotification): string | null {
  const p = n.payload;
  if (p.task_id) return `/tasks/task/${p.task_id}`;
  if (p.document_id) return `/documents/document/${p.document_id}`;
  if (p.event_id) return p.start_at ? `/calendar?date=${p.start_at.slice(0, 10)}` : "/calendar";
  return null;
}
