import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { workforceApi, type OvertimeRequest, type Scope } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import {
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  TableWrap,
  tdCls,
  thCls,
} from "@/components/ui/misc";
import { Select } from "@/components/ui/form";
import { Tabs } from "@/components/ui/tabs";
import { UserChip } from "@/components/UserAvatar";
import { usePageAction } from "@/app/pageAction";
import { toastError } from "@/lib/form";
import { formatPlainDate } from "@/lib/dates";
import { useCan, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { RequestStatusBadge, formatMinutes } from "./common";
import { DecisionDialog, OvertimeRequestDialog } from "./dialogs";

function Actions({ r }: { r: OvertimeRequest }) {
  const qc = useQueryClient();
  const [decide, setDecide] = useState<boolean | null>(null);
  const done = () => {
    toast.success(t("common.saved"));
    void qc.invalidateQueries({ queryKey: ["overtime"] });
    void qc.invalidateQueries({ queryKey: ["timesheet"] });
    setDecide(null);
  };
  const cancel = useMutation({
    mutationFn: () => workforceApi.cancelOvertime(r.id),
    onSuccess: done,
    onError: toastError,
  });
  const decideM = useMutation({
    mutationFn: (v: { approve: boolean; comment: string }) => workforceApi.decideOvertime(r.id, v),
    onSuccess: done,
    onError: toastError,
  });
  return (
    <div className="flex flex-wrap justify-end gap-2">
      {r.can_cancel && (
        <Button variant="ghost" size="sm" loading={cancel.isPending} onClick={() => cancel.mutate()}>
          {t("wf.cancel_request")}
        </Button>
      )}
      {r.can_decide && (
        <>
          <Button variant="outline" size="sm" onClick={() => setDecide(false)}>
            {t("wf.reject")}
          </Button>
          <Button size="sm" onClick={() => setDecide(true)}>
            {t("wf.approve")}
          </Button>
        </>
      )}
      <DecisionDialog
        open={decide !== null}
        onOpenChange={(o) => !o && setDecide(null)}
        title={t("ot.title")}
        approve={!!decide}
        loading={decideM.isPending}
        onSubmit={(comment) => decideM.mutate({ approve: !!decide, comment })}
      />
    </div>
  );
}

export default function OvertimePage() {
  useDocumentTitle(t("ot.title"));
  const canApprove = useCan("overtime.approve");
  const url = useUrlState<"tab" | "status">({ tab: "mine", status: "" });
  const scope = (canApprove ? url.get("tab") : "mine") as Scope;
  const status = url.get("status");
  const [open, setOpen] = useState(false);
  usePageAction({ icon: Plus, label: t("ot.create"), onClick: () => setOpen(true) });
  const q = useQuery({
    queryKey: ["overtime", scope, status],
    queryFn: () => workforceApi.overtime({ scope, status: status || undefined }),
  });
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("ot.title")}
        actions={
          <Button className="max-md:hidden!" onClick={() => setOpen(true)}>
            <Plus className="size-4" aria-hidden />
            {t("ot.create")}
          </Button>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        {canApprove && (
          <Tabs
            label={t("ot.title")}
            value={scope}
            onChange={(v) => url.set({ tab: v })}
            items={[
              { value: "mine", label: t("ot.tab_mine") },
              { value: "approvals", label: t("ot.tab_approvals") },
            ]}
          />
        )}
        <Select
          aria-label={t("wf.status")}
          className="w-full sm:w-52"
          value={status}
          onChange={(e) => url.set({ status: e.target.value })}
        >
          <option value="">{t("swap.tab_all")}</option>
          {(["pending", "approved", "rejected", "cancelled"] as const).map((s) => (
            <option key={s} value={s}>
              {t(`rq.status.${s}`)}
            </option>
          ))}
        </Select>
      </div>
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState title={t("ot.empty")} />
        </Card>
      )}
      {!!q.data?.length && (
        <>
          <Card className="max-md:hidden">
            <TableWrap>
              <table className="w-full text-sm">
                <thead>
                  <tr>
                    {scope === "approvals" && <th className={thCls}>{t("wf.employee")}</th>}
                    <th className={thCls}>{t("wf.date")}</th>
                    <th className={thCls}>{t("ot.minutes")}</th>
                    <th className={thCls}>{t("wf.reason")}</th>
                    <th className={thCls}>{t("wf.status")}</th>
                    <th className={thCls}>
                      <span className="sr-only">{t("ot.decision")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {q.data.map((r) => (
                    <tr key={r.id}>
                      {scope === "approvals" && (
                        <td className={tdCls}>
                          <UserChip user={r.user} />
                        </td>
                      )}
                      <td className={`${tdCls} whitespace-nowrap tabular-nums`}>{formatPlainDate(r.date)}</td>
                      <td className={`${tdCls} whitespace-nowrap`}>{formatMinutes(r.minutes)}</td>
                      <td className={`${tdCls} max-w-xs`}>
                        <p className="line-clamp-2">{r.reason}</p>
                        {r.decision_comment && (
                          <p className="mt-1 text-xs text-muted-foreground">{r.decision_comment}</p>
                        )}
                      </td>
                      <td className={tdCls}>
                        <RequestStatusBadge status={r.status} />
                      </td>
                      <td className={tdCls}>
                        <Actions r={r} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          </Card>
          <div className="space-y-3 md:hidden">
            {q.data.map((r) => (
              <Card key={r.id} className="space-y-2 p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium tabular-nums">
                    {formatPlainDate(r.date)} · {formatMinutes(r.minutes)}
                  </span>
                  <RequestStatusBadge status={r.status} />
                </div>
                {scope === "approvals" && <UserChip user={r.user} />}
                <p className="text-sm">{r.reason}</p>
                {r.decision_comment && <p className="text-xs text-muted-foreground">{r.decision_comment}</p>}
                <Actions r={r} />
              </Card>
            ))}
          </div>
        </>
      )}
      <OvertimeRequestDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}
