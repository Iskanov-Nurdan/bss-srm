import { useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Check, CheckCircle2, Circle, Pencil, ShieldOff, X } from "lucide-react";
import { hrApi, type ChecklistItem, type ChecklistKind, type ChecklistRun } from "@/api/hr";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { formatDateTime, formatPlainDate, useOrgTz } from "@/lib/dates";
import { useCan, useDocumentTitle, useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { RunBadges, useUserNames } from "./common";
import { EditRunDialog, RunActionDialog } from "./RunDialogs";

type Open = { type: "edit" | "revoke" | "complete" | "cancel" } | { type: "item"; item: ChecklistItem } | null;

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="[overflow-wrap:anywhere]">{children}</dd>
    </div>
  );
}

function RunDetail({ kind }: { kind: ChecklistKind }) {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["checklist-run", id], queryFn: () => hrApi.run(id), enabled: !!id });
  const run = q.data;
  useDocumentTitle(run ? t(`hr.run_title.${run.kind}`, { name: run.user_name }) : t(`hr.${kind}.title`));

  const back = (
    <Link to={`/hr/${kind}`} className="inline-flex min-h-11 items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
      <ArrowLeft className="size-4" aria-hidden />
      {t("hr.back")}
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
  if (q.isError || !run) {
    const status = isApiError(q.error) ? q.error.status : 0;
    return (
      <div className="space-y-4">
        {back}
        <Card>
          {status === 404 ? (
            <EmptyState title={t("hr.not_found")} />
          ) : status === 403 ? (
            <EmptyState title={t("hr.forbidden")} />
          ) : (
            <ErrorState onRetry={() => q.refetch()} />
          )}
        </Card>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      {back}
      <RunView
        run={run}
        onChanged={(next) => {
          qc.setQueryData(["checklist-run", id], next);
          void qc.invalidateQueries({ queryKey: ["checklist-runs"] });
        }}
        onFailed={() => void qc.invalidateQueries({ queryKey: ["checklist-run", id] })}
      />
    </div>
  );
}

function RunView({ run, onChanged, onFailed }: { run: ChecklistRun; onChanged: (r: ChecklistRun) => void; onFailed: () => void }) {
  const me = useMe();
  const tz = useOrgTz();
  const [open, setOpen] = useState<Open>(null);
  const canUpdatePerm = useCan(`hr.${run.kind}.update`);
  const canSeeApprovals = useCan("management.approvals.view");
  const off = run.kind === "offboarding";
  const active = run.status === "active";
  // своё увольнение нельзя вести, отменять и откладывать (§21)
  const canUpdate = active && canUpdatePerm && !(off && run.user_id === me.id);
  const approved = !off || run.approval_status === "approved";
  const name = useUserNames([run.handover_to_id, run.approved_by_id, ...run.items.flatMap((i) => [i.assignee_id, i.done_by_id])]);

  const close = () => {
    setOpen(null);
    onFailed(); // после отказа состояние на сервере могло измениться
  };
  const done = (message: string) => (next: ChecklistRun) => {
    onChanged(next);
    setOpen(null);
    toast.success(message);
  };

  return (
    <>
      <PageHeader title={t(`hr.run_title.${run.kind}`, { name: run.user_name })} description={t("hr.progress", run.progress)} actions={<RunBadges run={run} />} />

      {off && active && run.approval_status === "pending" && (
        <Card className="space-y-1 p-4 text-sm">
          <p>{t("hr.approval.pending_hint")}</p>
          {canSeeApprovals && (
            <Link to="/approvals" className="inline-flex min-h-11 items-center font-medium text-primary hover:underline">
              {t("hr.approval.open")}
            </Link>
          )}
        </Card>
      )}

      {canUpdate && (
        <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap">
          {off && approved && !run.access_revoked_at && (
            <Button variant="destructive" onClick={() => setOpen({ type: "revoke" })}>
              <ShieldOff className="size-4" aria-hidden />
              {t("hr.revoke")}
            </Button>
          )}
          {approved && (
            <Button onClick={() => setOpen({ type: "complete" })}>
              <Check className="size-4" aria-hidden />
              {t("hr.complete")}
            </Button>
          )}
          <Button variant="outline" onClick={() => setOpen({ type: "edit" })}>
            <Pencil className="size-4" aria-hidden />
            {t("hr.edit")}
          </Button>
          {!run.access_revoked_at && (
            <Button variant="outline" onClick={() => setOpen({ type: "cancel" })}>
              <X className="size-4" aria-hidden />
              {t("hr.cancel_run")}
            </Button>
          )}
        </div>
      )}

      <Card className="p-4">
        <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <Fact label={t("hr.starts_on")}>{formatPlainDate(run.starts_on)}</Fact>
          {off && <Fact label={t("hr.ends_on")}>{formatPlainDate(run.ends_on)}</Fact>}
          {off && <Fact label={t("hr.handover_to")}>{name(run.handover_to_id)}</Fact>}
          {run.approved_by_id && <Fact label={t("hr.approved_by")}>{name(run.approved_by_id)}</Fact>}
          {run.access_revoked_at && <Fact label={t("hr.access_revoked")}>{formatDateTime(run.access_revoked_at, tz)}</Fact>}
          {run.completed_at && <Fact label={t("hr.completed_at")}>{formatDateTime(run.completed_at, tz)}</Fact>}
          {run.note && <Fact label={t("hr.note")}>{run.note}</Fact>}
        </dl>
      </Card>

      <section className="space-y-3">
        <h2 className="font-semibold">{t("hr.items")}</h2>
        <ul className="space-y-3">
          {run.items.map((item) => {
            const system = item.action === "revoke_access" || item.action === "handover_tasks";
            return (
              <li key={item.id}>
                <Card className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
                  {item.done_at ? (
                    <CheckCircle2 className="size-5 shrink-0 text-emerald-600 max-sm:hidden" aria-hidden />
                  ) : (
                    <Circle className="size-5 shrink-0 text-muted-foreground max-sm:hidden" aria-hidden />
                  )}
                  <div className="min-w-0 flex-1 space-y-0.5 [overflow-wrap:anywhere]">
                    <p className={cn("font-medium", item.done_at && "text-muted-foreground")}>{item.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {[
                        t(`hr.assignee.${item.assignee_kind}`),
                        item.assignee_id ? name(item.assignee_id) : null,
                        item.due_on ? t("hr.item.due", { date: formatPlainDate(item.due_on) }) : null,
                        item.is_blocking ? t("hr.item.blocking") : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                    {item.done_at && (
                      <p className="text-xs text-emerald-700 dark:text-emerald-300">
                        {t("hr.item.done")} · {formatDateTime(item.done_at, tz)} · {name(item.done_by_id)}
                      </p>
                    )}
                    {item.note && <p className="text-sm whitespace-pre-line text-muted-foreground">{item.note}</p>}
                    {system && !item.done_at && <p className="text-xs text-muted-foreground">{t("hr.item.system")}</p>}
                  </div>
                  {canUpdate && !system && !item.done_at && (
                    <Button variant="outline" size="sm" onClick={() => setOpen({ type: "item", item })}>
                      {t("hr.item.mark")}
                    </Button>
                  )}
                </Card>
              </li>
            );
          })}
        </ul>
      </section>

      {open?.type === "edit" && <EditRunDialog run={run} onClose={close} onSaved={done(t("common.saved"))} />}
      {open?.type === "item" && (
        <RunActionDialog
          title={t("hr.item.mark_title")}
          text={`${open.item.title}. ${t("hr.item.mark_hint")}`}
          noteLabel={t("hr.note")}
          confirm={t("hr.item.mark")}
          action={(note) => hrApi.completeItem(run.id, open.item.id, note)}
          onClose={close}
          onDone={done(t("common.saved"))}
        />
      )}
      {open?.type === "revoke" && (
        <RunActionDialog
          title={t("hr.revoke_title")}
          text={t("hr.revoke_text", { name: run.user_name })}
          check={t("hr.irreversible_check", { name: run.user_name })}
          confirm={t("hr.revoke")}
          destructive
          action={() => hrApi.revokeAccess(run.id)}
          onClose={close}
          onDone={done(t("hr.revoked_done"))}
        />
      )}
      {open?.type === "complete" && (
        <RunActionDialog
          title={t("hr.complete_title")}
          text={t(off ? "hr.complete_offboarding" : "hr.complete_onboarding", { name: run.user_name })}
          check={off ? t("hr.irreversible_check", { name: run.user_name }) : undefined}
          confirm={t("hr.complete")}
          destructive={off}
          action={() => hrApi.complete(run.id)}
          onClose={close}
          onDone={done(t("hr.completed_done"))}
        />
      )}
      {open?.type === "cancel" && (
        <RunActionDialog
          title={t("hr.cancel_title")}
          text={t("hr.cancel_text", { name: run.user_name })}
          confirm={t("hr.cancel_confirm")}
          destructive
          action={() => hrApi.cancel(run.id)}
          onClose={close}
          onDone={done(t("hr.cancelled_done"))}
        />
      )}
    </>
  );
}

export function OffboardingRunPage() {
  return <RunDetail kind="offboarding" />;
}

export function OnboardingRunPage() {
  return <RunDetail kind="onboarding" />;
}
