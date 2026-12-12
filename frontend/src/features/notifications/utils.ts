import type { AppNotification } from "@/api/types";

export function notificationLink(n: AppNotification): string | null {
  const p = n.payload;
  if (n.type.startsWith("approval_")) return p.step_id ? `/approvals/${p.step_id}` : "/approvals";
  if (p.task_id) return `/tasks/task/${p.task_id}`;
  if (p.document_id) return `/documents/document/${p.document_id}`;
  if (p.event_id) return p.start_at ? `/calendar?date=${p.start_at.slice(0, 10)}` : "/calendar";
  if (n.type === "swap_peer_accepted") return "/work/swaps";
  if (p.swap_id) return "/me/swaps";
  if (n.type === "overtime_requested") return "/work/overtime?tab=approvals";
  if (p.overtime_id) return "/work/overtime";
  if (n.type === "absence_requested" || p.approver) return "/work/absences";
  if (p.absence_id) return "/me/absences";
  if (p.shift_id || n.type === "shift_assigned" || n.type === "shift_changed") return "/me/schedule";
  return null;
}
