import { AlertCircle, Clock } from "lucide-react";
import type { TaskPriority, TaskStatus } from "@/api/types";
import { Badge } from "@/components/ui/misc";
import { cn } from "@/lib/utils";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { t } from "@/i18n";

const STATUS_CLS: Record<TaskStatus, string> = {
  new: "bg-muted text-foreground/80 border-border",
  assigned: "bg-info/10 text-info border-info/30",
  in_progress: "bg-primary-soft text-primary border-primary/30",
  on_review: "bg-warning/15 text-[color-mix(in_oklch,var(--warning)_60%,var(--foreground))] border-warning/40",
  done: "bg-success/12 text-success border-success/30",
  paused: "bg-muted text-muted-foreground border-border",
  rejected: "bg-destructive/10 text-destructive border-destructive/30",
  cancelled: "bg-muted text-muted-foreground border-border line-through",
};

export function StatusBadge({ status, className }: { status: TaskStatus; className?: string }) {
  return <Badge className={cn(STATUS_CLS[status], className)}>{t(`status.${status}`)}</Badge>;
}

const PRIORITY_CLS: Record<TaskPriority, string> = {
  low: "text-muted-foreground border-border",
  medium: "text-info border-info/30 bg-info/10",
  high: "text-[color-mix(in_oklch,var(--warning)_65%,var(--foreground))] border-warning/50 bg-warning/15",
  critical: "text-destructive border-destructive/40 bg-destructive/10",
};
const PRIORITY_DOT: Record<TaskPriority, string> = {
  low: "bg-muted-foreground/50",
  medium: "bg-info",
  high: "bg-warning",
  critical: "bg-destructive",
};

export function PriorityBadge({ priority, className }: { priority: TaskPriority; className?: string }) {
  return (
    <Badge className={cn(PRIORITY_CLS[priority], className)}>
      <span className={cn("size-1.5 rounded-full", PRIORITY_DOT[priority])} aria-hidden />
      {t(`priority.${priority}`)}
    </Badge>
  );
}

const CLOSED: TaskStatus[] = ["done", "cancelled", "rejected"];

/** Индикатор дедлайна: просрочено — красный, меньше 24 ч — оранжевый. */
export function DeadlineIndicator({
  deadline,
  isOverdue,
  status,
  className,
}: {
  deadline: string | null;
  isOverdue: boolean;
  status?: TaskStatus;
  className?: string;
}) {
  const tz = useOrgTz();
  if (!deadline) return <span className={cn("text-sm text-muted-foreground", className)}>{t("task.no_deadline")}</span>;
  const closed = status ? CLOSED.includes(status) : false;
  const ms = new Date(deadline).getTime() - Date.now();
  const soon = !closed && !isOverdue && ms > 0 && ms < 24 * 3600 * 1000;
  const text = formatDateTime(deadline, tz);
  if (closed) return <span className={cn("text-sm text-muted-foreground", className)}>{text}</span>;
  if (isOverdue)
    return (
      <span className={cn("inline-flex items-center gap-1 text-sm font-medium text-destructive", className)} data-testid="deadline-overdue">
        <AlertCircle className="size-3.5" aria-hidden />
        <span className="sr-only">{t("task.overdue")}: </span>
        {text}
      </span>
    );
  if (soon)
    return (
      <span
        className={cn("inline-flex items-center gap-1 text-sm font-medium text-[color-mix(in_oklch,var(--warning)_70%,var(--foreground))]", className)}
        data-testid="deadline-soon"
      >
        <Clock className="size-3.5" aria-hidden />
        <span className="sr-only">{t("task.deadline_soon")}: </span>
        {text}
      </span>
    );
  return <span className={cn("text-sm", className)}>{text}</span>;
}
