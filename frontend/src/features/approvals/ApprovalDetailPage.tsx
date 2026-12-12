import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Check, CornerUpLeft, X } from "lucide-react";
import { approvalsApi, type ApprovalAction, type ApprovalCard, type ApprovalStep } from "@/api/approvals";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { UserChip } from "@/components/UserAvatar";
import { toastError } from "@/lib/form";
import { formatDateTime, formatPlainDate, useOrgTz } from "@/lib/dates";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";
import { ApprovalInstanceBadge, codeLabel, DecisionBadge, StepStatusBadge } from "./shared";

export default function ApprovalDetailPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const tz = useOrgTz();
  const q = useQuery({ queryKey: ["approval", id], queryFn: () => approvalsApi.get(id), enabled: !!id });
  const [dialog, setDialog] = useState<"reject" | "return" | null>(null);
  const [commentError, setCommentError] = useState<string | undefined>();
  useDocumentTitle(q.data?.title ?? t("ap.title"));

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["approvals"] });
    void qc.invalidateQueries({ queryKey: ["approval", id] });
  };

  const decide = useMutation({
    mutationFn: (body: { decision: ApprovalAction; comment?: string }) => approvalsApi.decide(id, body),
    onSuccess: (card: ApprovalCard) => {
      qc.setQueryData(["approval", id], card);
      invalidate();
      toast.success(t("ap.decided_done"));
      setDialog(null);
      setCommentError(undefined);
    },
    onError: (e) => {
      if (isApiError(e) && e.status === 409) {
        toast.error(t("ap.already_decided"));
        setDialog(null);
        setCommentError(undefined);
        invalidate();
        return;
      }
      if (isApiError(e) && e.status === 400 && e.details.comment) {
        const c = e.details.comment;
        setCommentError(Array.isArray(c) ? c.join(" ") : String(c));
        return;
      }
      toastError(e);
      if (isApiError(e) && (e.status === 403 || e.status === 404)) {
        setDialog(null);
        invalidate();
      }
    },
  });

  const back = (
    <Link
      to="/approvals"
      className="inline-flex min-h-11 items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
    >
      <ArrowLeft className="size-4" aria-hidden />
      {t("ap.back")}
    </Link>
  );

  if (q.isLoading) {
    return (
      <div className="space-y-4">
        {back}
        <Skeleton className="h-40" />
      </div>
    );
  }

  if (q.isError) {
    const e = q.error;
    const status = isApiError(e) ? e.status : 0;
    return (
      <div className="space-y-4">
        {back}
        <Card>
          {status === 404 ? (
            <EmptyState title={t("ap.not_found")} />
          ) : status === 403 ? (
            <EmptyState title={t("ap.forbidden")} />
          ) : (
            <ErrorState onRetry={() => q.refetch()} />
          )}
        </Card>
      </div>
    );
  }

  const card = q.data;
  if (!card) return null;
  const canDecide =
    card.permissions.can_decide && card.instance_status === "running" && card.step_status === "pending";

  return (
    <div className="space-y-4">
      {back}
      <PageHeader
        title={card.title}
        description={`${codeLabel("process", card.code)} · ${t("ap.col_initiator")}: ${card.initiator.full_name}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <ApprovalInstanceBadge status={card.instance_status} />
          </div>
        }
      />

      {canDecide && (
        <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap">
          <Button
            className="min-h-11"
            onClick={() => decide.mutate({ decision: "approve" })}
            disabled={decide.isPending}
          >
            <Check className="size-4" aria-hidden />
            {t("ap.btn_approve")}
          </Button>
          <Button
            variant="outline"
            className="min-h-11"
            onClick={() => {
              setCommentError(undefined);
              setDialog("reject");
            }}
          >
            <X className="size-4" aria-hidden />
            {t("ap.btn_reject")}
          </Button>
          <Button
            variant="outline"
            className="min-h-11"
            onClick={() => {
              setCommentError(undefined);
              setDialog("return");
            }}
          >
            <CornerUpLeft className="size-4" aria-hidden />
            {t("ap.btn_return")}
          </Button>
        </div>
      )}

      {card.failure_reason && (
        <Card className="border-destructive/40 p-4 text-sm">
          <span className="font-medium">{t("ap.failure_reason")}: </span>
          {card.failure_reason}
        </Card>
      )}

      <Card className="space-y-3 p-4">
        <h2 className="font-semibold">{t("ap.section_context")}</h2>
        <ContextList context={card.context} />
        <dl className="grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">{t("ap.col_due")}</dt>
            <dd>{card.due_at ? formatDateTime(card.due_at, tz) : t("ap.no_due")}</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-muted-foreground">{t("ap.col_initiator")}</dt>
            <dd>
              <UserChip user={card.initiator} />
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">{t("ap.col_my_decision")}</dt>
            <dd>
              <DecisionBadge decision={card.my_decision} />
            </dd>
          </div>
          {card.finished_at && (
            <div>
              <dt className="text-muted-foreground">{t("ap.finished_at")}</dt>
              <dd className="tabular-nums">{formatDateTime(card.finished_at, tz)}</dd>
            </div>
          )}
        </dl>
      </Card>

      <section className="space-y-3">
        <h2 className="font-semibold">{t("ap.section_steps")}</h2>
        {card.steps.map((s) => (
          <StepCard key={s.id} step={s} />
        ))}
      </section>

      <Card className="space-y-3 p-4">
        <h2 className="font-semibold">{t("ap.section_history")}</h2>
        {card.history.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("ap.history_empty")}</p>
        ) : (
          <ol className="space-y-2 text-sm">
            {card.history.map((h) => (
              <li
                key={h.id}
                className="flex flex-col gap-0.5 border-b pb-2 last:border-0 sm:flex-row sm:gap-3"
              >
                <span className="tabular-nums text-muted-foreground sm:w-36 sm:shrink-0">
                  {formatDateTime(h.created_at, tz)}
                </span>
                <span className="font-medium">{codeLabel("event", h.event)}</span>
                {h.actor && <UserChip user={h.actor} />}
              </li>
            ))}
          </ol>
        )}
      </Card>

      <CommentDialog
        key={dialog ?? "closed"}
        action={dialog}
        pending={decide.isPending}
        error={commentError}
        onClose={() => {
          setDialog(null);
          setCommentError(undefined);
        }}
        onSubmit={(comment) =>
          decide.mutate({ decision: dialog === "reject" ? "reject" : "return", comment })
        }
      />
    </div>
  );
}

function contextValue(value: string | number | boolean): string {
  if (typeof value === "boolean") return value ? t("ap.yes") : t("ap.no");
  const text = String(value);
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? formatPlainDate(text) : text;
}

/** Служебные идентификаторы из context пользователю не нужны. */
function ContextList({ context }: { context: Record<string, unknown> }) {
  const entries = Object.entries(context).filter(
    (e): e is [string, string | number | boolean] =>
      !e[0].endsWith("_id") && ["string", "number", "boolean"].includes(typeof e[1]),
  );
  if (!entries.length) return <p className="text-sm text-muted-foreground">{t("ap.no_context")}</p>;
  return (
    <dl className="grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
      {entries.map(([k, v]) => (
        <div key={k}>
          <dt className="text-muted-foreground">{codeLabel("ctx", k)}</dt>
          <dd className="break-words">{contextValue(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

function StepCard({ step }: { step: ApprovalStep }) {
  const tz = useOrgTz();
  return (
    <Card className="space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{codeLabel("stepkey", step.key)}</span>
          <StepStatusBadge status={step.status} />
          {step.escalated_at && (
            <span className="text-xs text-muted-foreground">
              {t("ap.escalation")} · {formatDateTime(step.escalated_at, tz)}
            </span>
          )}
        </div>
        <span className="text-xs text-muted-foreground">
          {step.mode === "all" ? t("ap.mode.all") : t("ap.mode.any")}
        </span>
      </div>
      <ul className="space-y-2">
        {step.assignees.map((a) => (
          <li
            key={a.user.id}
            className="flex flex-col gap-1 rounded-md border p-3 text-sm sm:flex-row sm:items-start sm:justify-between"
          >
            <div className="min-w-0 space-y-1">
              <UserChip user={a.user} />
              {a.is_escalation && <span className="text-xs text-muted-foreground">{t("ap.escalation")}</span>}
              {a.comment && (
                <p className="whitespace-pre-line text-muted-foreground [overflow-wrap:anywhere]">
                  {a.comment}
                </p>
              )}
            </div>
            <div className="flex shrink-0 flex-col items-start gap-1 sm:items-end">
              {a.decision ? (
                <DecisionBadge decision={a.decision} />
              ) : (
                <span className="text-muted-foreground">{t("ap.no_decision_yet")}</span>
              )}
              {a.decided_at && (
                <span className="text-xs tabular-nums text-muted-foreground">
                  {formatDateTime(a.decided_at, tz)}
                </span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function CommentDialog({
  action,
  pending,
  error,
  onClose,
  onSubmit,
}: {
  action: "reject" | "return" | null;
  pending: boolean;
  error?: string;
  onClose: () => void;
  onSubmit: (comment: string) => void;
}) {
  const [comment, setComment] = useState("");
  const [localError, setLocalError] = useState<string | undefined>();
  const shownError = localError ?? error;
  const title = action === "return" ? t("ap.return_title") : t("ap.reject_title");

  return (
    <Dialog
      open={!!action}
      onOpenChange={(o) => {
        if (!o) onClose();
      }}
      title={title}
      description={t("ap.dialog_hint")}
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!comment.trim()) {
            setLocalError(t("ap.comment_required"));
            return;
          }
          setLocalError(undefined);
          onSubmit(comment.trim());
        }}
      >
        <Field label={t("ap.comment")} required error={shownError}>
          {(p) => (
            <Textarea
              {...p}
              value={comment}
              onChange={(e) => {
                setComment(e.target.value);
                setLocalError(undefined);
              }}
              rows={4}
            />
          )}
        </Field>
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" className="min-h-11" disabled={pending}>
            {title}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
