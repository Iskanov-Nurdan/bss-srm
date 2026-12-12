import { Badge } from "@/components/ui/misc";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import type { ApprovalDecisionKind, ApprovalInstanceStatus, ApprovalStepStatus } from "@/api/approvals";

const INSTANCE_TONE: Record<ApprovalInstanceStatus, string> = {
  running: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200",
  approved: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
  rejected: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200",
  returned: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
  cancelled: "bg-muted text-muted-foreground",
  failed: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200",
};

const DECISION_TONE: Record<ApprovalDecisionKind, string> = {
  approved: INSTANCE_TONE.approved,
  rejected: INSTANCE_TONE.rejected,
  returned: INSTANCE_TONE.returned,
};

const STEP_TONE: Record<ApprovalStepStatus, string> = {
  waiting: "bg-muted text-muted-foreground",
  pending: INSTANCE_TONE.running,
  approved: INSTANCE_TONE.approved,
  rejected: INSTANCE_TONE.rejected,
  returned: INSTANCE_TONE.returned,
  skipped: "bg-muted text-muted-foreground",
};

/** Коды движка → подписи; неизвестный код показывается как есть. */
export function codeLabel(kind: "process" | "stepkey" | "event" | "ctx", code: string): string {
  const key = `ap.${kind}.${code}`;
  const text = t(key);
  return text === key ? code : text;
}

export function ApprovalInstanceBadge({ status }: { status: ApprovalInstanceStatus }) {
  return (
    <Badge className={cn("whitespace-nowrap", INSTANCE_TONE[status])}>{t(`ap.instance.${status}`)}</Badge>
  );
}

export function DecisionBadge({ decision }: { decision: ApprovalDecisionKind | null }) {
  if (!decision) return <span className="text-sm text-muted-foreground">{t("ap.no_decision")}</span>;
  return (
    <Badge className={cn("whitespace-nowrap", DECISION_TONE[decision])}>{t(`ap.decision.${decision}`)}</Badge>
  );
}

export function StepStatusBadge({ status }: { status: ApprovalStepStatus }) {
  return <Badge className={cn("whitespace-nowrap", STEP_TONE[status])}>{t(`ap.step.${status}`)}</Badge>;
}
