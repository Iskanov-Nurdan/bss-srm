import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeftRight, Plus } from "lucide-react";
import { workforceApi, type Scope, type ShiftSwap } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { UserChip } from "@/components/UserAvatar";
import { usePageAction } from "@/app/pageAction";
import { toastError } from "@/lib/form";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { SwapStatusBadge } from "./common";
import { DecisionDialog, SwapCreateDialog, shiftLabel } from "./dialogs";

const ACTIVE = "pending_peer,pending_manager";

function SwapCard({ s, scope }: { s: ShiftSwap; scope: Scope }) {
  const tz = useOrgTz();
  const qc = useQueryClient();
  const [decide, setDecide] = useState<boolean | null>(null);
  const done = () => {
    toast.success(t("common.saved"));
    void qc.invalidateQueries({ queryKey: ["swaps"] });
    void qc.invalidateQueries({ queryKey: ["shifts"] });
    setDecide(null);
  };
  const respond = useMutation({
    mutationFn: (accept: boolean) => workforceApi.respondSwap(s.id, accept),
    onSuccess: done,
    onError: toastError,
  });
  const cancel = useMutation({
    mutationFn: () => workforceApi.cancelSwap(s.id),
    onSuccess: done,
    onError: toastError,
  });
  const decideM = useMutation({
    mutationFn: (v: { approve: boolean; comment: string }) => workforceApi.decideSwap(s.id, v),
    onSuccess: done,
    onError: toastError,
  });
  return (
    <Card className="space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SwapStatusBadge status={s.status} />
        <span className="text-xs text-muted-foreground">{formatDateTime(s.created_at, tz)}</span>
      </div>
      <div className="grid items-center gap-3 sm:grid-cols-[1fr_auto_1fr]">
        <div className="min-w-0 space-y-1">
          <UserChip user={s.requester} />
          <p className="text-sm text-muted-foreground tabular-nums">{shiftLabel(s.requester_shift, tz)}</p>
        </div>
        <ArrowLeftRight
          className="size-5 text-muted-foreground max-sm:rotate-90"
          aria-label={t("swap.arrow")}
        />
        <div className="min-w-0 space-y-1">
          <UserChip user={s.target_user} />
          <p className="text-sm text-muted-foreground tabular-nums">
            {s.target_shift ? shiftLabel(s.target_shift, tz) : t("swap.give_away")}
          </p>
        </div>
      </div>
      {s.comment && <p className="rounded-2xl bg-muted/50 p-3 text-sm">{s.comment}</p>}
      {s.manager && (
        <p className="text-xs text-muted-foreground">
          {s.manager.full_name}
          {s.decision_comment ? `: ${s.decision_comment}` : ""}
        </p>
      )}
      {(s.can_respond || s.can_cancel || s.can_decide) && (
        <div className="flex flex-wrap justify-end gap-2 border-t pt-3">
          {s.can_respond && (
            <>
              <Button
                variant="outline"
                size="sm"
                loading={respond.isPending}
                onClick={() => respond.mutate(false)}
              >
                {t("wf.decline")}
              </Button>
              <Button size="sm" loading={respond.isPending} onClick={() => respond.mutate(true)}>
                {t("wf.accept")}
              </Button>
            </>
          )}
          {s.can_cancel && scope === "mine" && (
            <Button variant="ghost" size="sm" loading={cancel.isPending} onClick={() => cancel.mutate()}>
              {t("wf.cancel_request")}
            </Button>
          )}
          {s.can_decide && (
            <>
              <Button variant="outline" size="sm" onClick={() => setDecide(false)}>
                {t("wf.reject")}
              </Button>
              <Button size="sm" onClick={() => setDecide(true)}>
                {t("wf.approve")}
              </Button>
            </>
          )}
        </div>
      )}
      <DecisionDialog
        open={decide !== null}
        onOpenChange={(o) => !o && setDecide(null)}
        title={t("swap.title")}
        approve={!!decide}
        loading={decideM.isPending}
        onSubmit={(comment) => decideM.mutate({ approve: !!decide, comment })}
      />
    </Card>
  );
}

function SwapList({ scope }: { scope: Scope }) {
  const url = useUrlState<"tab">({ tab: "active" });
  const tab = url.get("tab") as "active" | "all";
  const q = useQuery({
    queryKey: ["swaps", scope, tab],
    queryFn: () => workforceApi.swaps({ scope, status: tab === "active" ? ACTIVE : undefined }),
  });
  return (
    <div className="space-y-4">
      <Tabs
        label={t("swap.title")}
        value={tab}
        onChange={(v) => url.set({ tab: v })}
        items={[
          { value: "active", label: t("swap.tab_active") },
          { value: "all", label: t("swap.tab_all") },
        ]}
      />
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState title={t("swap.empty")} />
        </Card>
      )}
      <div className="grid gap-4 xl:grid-cols-2">
        {q.data?.map((s) => (
          <SwapCard key={s.id} s={s} scope={scope} />
        ))}
      </div>
    </div>
  );
}

/** «Мои обмены» — свои заявки и входящие предложения. */
export function MySwapsPage() {
  useDocumentTitle(t("swap.mine_title"));
  const [open, setOpen] = useState(false);
  usePageAction({ icon: Plus, label: t("swap.create"), onClick: () => setOpen(true) });
  return (
    <div>
      <PageHeader
        title={t("swap.mine_title")}
        actions={
          <Button className="max-md:hidden!" onClick={() => setOpen(true)}>
            <Plus className="size-4" aria-hidden />
            {t("swap.create")}
          </Button>
        }
      />
      <SwapList scope="mine" />
      <SwapCreateDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}

/** «Обмен сменами» — согласование руководителем. */
export default function SwapApprovalsPage() {
  useDocumentTitle(t("swap.title"));
  usePageAction(null);
  return (
    <div>
      <PageHeader title={t("swap.title")} />
      <SwapList scope="approvals" />
    </div>
  );
}
