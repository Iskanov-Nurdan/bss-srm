import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus } from "lucide-react";
import { ABSENCE_KINDS, workforceApi, type VacationBalanceRow } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/form";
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
import { Tabs } from "@/components/ui/tabs";
import { UserChip } from "@/components/UserAvatar";
import { usePageAction } from "@/app/pageAction";
import { toastError } from "@/lib/form";
import { todayInTz, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { DepartmentFilter } from "./common";
import { AbsenceDialog, AbsenceList, invalidateAbsences } from "./absences";

const STATUSES = ["pending", "approved", "rejected", "cancelled"] as const;

function Requests({ department }: { department: string }) {
  const url = useUrlState<"status" | "kind">({ status: "pending", kind: "" });
  const status = url.get("status");
  const kind = url.get("kind");
  const params = {
    scope: "approvals" as const,
    status: status || undefined,
    kind: kind || undefined,
    department: department || undefined,
  };
  const q = useQuery({ queryKey: ["absences", params], queryFn: () => workforceApi.absences(params) });
  return (
    <div className="space-y-4">
      <div className="grid gap-2 sm:flex sm:flex-wrap">
        <Select
          aria-label={t("wf.status")}
          className="w-full sm:w-52"
          value={status}
          onChange={(e) => url.set({ status: e.target.value })}
        >
          <option value="">{t("swap.tab_all")}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {t(`rq.status.${s}`)}
            </option>
          ))}
        </Select>
        <Select
          aria-label={t("abs.kind")}
          className="w-full sm:w-52"
          value={kind}
          onChange={(e) => url.set({ kind: e.target.value })}
        >
          <option value="">{t("abs.all_kinds")}</option>
          {ABSENCE_KINDS.map((k) => (
            <option key={k} value={k}>
              {t(`abs.kind.${k}`)}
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
      {q.data && <AbsenceList items={q.data} showUser emptyTitle={t("abs.empty_approvals")} />}
    </div>
  );
}

function EntitlementDialog({
  row,
  onOpenChange,
}: {
  row: VacationBalanceRow | null;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const [value, setValue] = useState("");
  const shown = value === "" && row ? String(row.entitled_days) : value;
  const n = Number(shown);
  const invalid = shown === "" || !Number.isInteger(n) || n < 0 || n > 366;
  const save = useMutation({
    mutationFn: () => workforceApi.setEntitlement(row!.user.id, row!.year, n),
    onSuccess: () => {
      toast.success(t("common.saved"));
      invalidateAbsences(qc);
      setValue("");
      onOpenChange(false);
    },
    onError: toastError,
  });
  return (
    <Dialog
      open={!!row}
      onOpenChange={(o) => {
        if (!o) setValue("");
        onOpenChange(o);
      }}
      title={t("abs.edit_entitled")}
      description={row ? `${row.user.full_name}, ${row.year}` : undefined}
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!invalid) save.mutate();
        }}
      >
        <Field label={t("abs.entitled_days")} required error={invalid ? t("abs.entitled_range") : undefined}>
          {(p) => (
            <Input
              {...p}
              type="number"
              inputMode="numeric"
              min={0}
              max={366}
              value={shown}
              onChange={(e) => setValue(e.target.value)}
            />
          )}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={save.isPending} disabled={invalid}>
            {t("common.save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function Balances({ department }: { department: string }) {
  const tz = useOrgTz();
  const current = Number(todayInTz(tz).slice(0, 4));
  const url = useUrlState<"year">({ year: String(current) });
  const year = Number(url.get("year")) || current;
  const [edit, setEdit] = useState<VacationBalanceRow | null>(null);
  const params = { year, department: department || undefined };
  const q = useQuery({
    queryKey: ["vacation-balances", params],
    queryFn: () => workforceApi.vacationBalances(params),
  });
  const remainingCls = (r: VacationBalanceRow) =>
    cn("font-semibold tabular-nums", r.remaining_days <= 0 && "text-destructive");
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Select
          aria-label={t("abs.year")}
          className="w-full sm:w-36"
          value={String(year)}
          onChange={(e) => url.set({ year: e.target.value })}
        >
          {[current - 1, current, current + 1].map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </Select>
        <p className="text-xs text-muted-foreground">{t("abs.balance_hint")}</p>
      </div>
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState title={t("abs.no_balances")} />
        </Card>
      )}
      {!!q.data?.length && (
        <>
          <Card className="max-md:hidden">
            <TableWrap>
              <table className="w-full text-sm">
                <thead>
                  <tr>
                    <th className={thCls}>{t("wf.employee")}</th>
                    <th className={`${thCls} text-right`}>{t("abs.entitled")}</th>
                    <th className={`${thCls} text-right`}>{t("abs.used")}</th>
                    <th className={`${thCls} text-right`}>{t("abs.pending")}</th>
                    <th className={`${thCls} text-right`}>{t("abs.remaining")}</th>
                    <th className={thCls}>
                      <span className="sr-only">{t("abs.edit_entitled")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {q.data.map((r) => (
                    <tr key={r.user.id}>
                      <td className={tdCls}>
                        <UserChip user={r.user} />
                      </td>
                      <td className={`${tdCls} text-right tabular-nums`}>
                        {r.entitled_days}
                        {r.is_default && (
                          <span className="ml-1 text-xs text-muted-foreground">({t("abs.default")})</span>
                        )}
                      </td>
                      <td className={`${tdCls} text-right tabular-nums`}>{r.used_days}</td>
                      <td className={`${tdCls} text-right tabular-nums`}>{r.pending_days}</td>
                      <td className={`${tdCls} text-right`}>
                        <span className={remainingCls(r)}>{r.remaining_days}</span>
                      </td>
                      <td className={`${tdCls} text-right`}>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`${t("abs.edit_entitled")}: ${r.user.full_name}`}
                          onClick={() => setEdit(r)}
                        >
                          <Pencil className="size-4" aria-hidden />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          </Card>
          <ul className="space-y-3 md:hidden">
            {q.data.map((r) => (
              <li key={r.user.id}>
                <Card className="space-y-3 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <UserChip user={r.user} />
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`${t("abs.edit_entitled")}: ${r.user.full_name}`}
                      onClick={() => setEdit(r)}
                    >
                      <Pencil className="size-4" aria-hidden />
                    </Button>
                  </div>
                  <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                    {(
                      [
                        ["abs.entitled", r.entitled_days],
                        ["abs.used", r.used_days],
                        ["abs.pending", r.pending_days],
                        ["abs.remaining", r.remaining_days],
                      ] as const
                    ).map(([k, v]) => (
                      <div
                        key={k}
                        className="flex min-w-0 items-baseline justify-between gap-2 rounded-xl bg-muted/50 px-3 py-2"
                      >
                        <dt className="min-w-0 text-xs text-muted-foreground">{t(k)}</dt>
                        <dd className={k === "abs.remaining" ? remainingCls(r) : "tabular-nums"}>{v}</dd>
                      </div>
                    ))}
                  </dl>
                </Card>
              </li>
            ))}
          </ul>
        </>
      )}
      <EntitlementDialog row={edit} onOpenChange={(o) => !o && setEdit(null)} />
    </div>
  );
}

export default function AbsencesPage() {
  useDocumentTitle(t("abs.title"));
  const url = useUrlState<"tab" | "department">({ tab: "requests", department: "" });
  const tab = url.get("tab");
  const department = url.get("department");
  const [open, setOpen] = useState(false);
  usePageAction({ icon: Plus, label: t("abs.create_for"), onClick: () => setOpen(true) });
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("abs.title")}
        actions={
          <Button className="max-md:hidden!" onClick={() => setOpen(true)}>
            <Plus className="size-4" aria-hidden />
            {t("abs.create_for")}
          </Button>
        }
      />
      <div className="grid gap-2 sm:flex sm:flex-wrap sm:items-center">
        <Tabs
          label={t("abs.title")}
          value={tab}
          onChange={(v) => url.set({ tab: v })}
          items={[
            { value: "requests", label: t("abs.tab_approvals") },
            { value: "balances", label: t("abs.tab_balances") },
          ]}
        />
        <DepartmentFilter
          className="w-full sm:w-56"
          value={department}
          onChange={(v) => url.set({ department: v })}
        />
      </div>
      {tab === "balances" ? <Balances department={department} /> : <Requests department={department} />}
      <AbsenceDialog open={open} onOpenChange={setOpen} onBehalf />
    </div>
  );
}
