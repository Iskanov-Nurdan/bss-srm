import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { workforceApi } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { Card, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { todayInTz, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { AbsenceDialog, AbsenceList, BalanceCard } from "./absences";

const STATUSES = ["pending", "approved", "rejected", "cancelled"] as const;

export default function MyAbsencesPage() {
  useDocumentTitle(t("abs.title_my"));
  const tz = useOrgTz();
  const current = Number(todayInTz(tz).slice(0, 4));
  const url = useUrlState<"status" | "year">({ status: "", year: String(current) });
  const status = url.get("status");
  const year = Number(url.get("year")) || current;
  const [open, setOpen] = useState(false);
  usePageAction({ icon: Plus, label: t("abs.create"), onClick: () => setOpen(true) });
  const balance = useQuery({
    queryKey: ["vacation-balance", "me", year],
    queryFn: () => workforceApi.vacationBalance({ year }),
  });
  const q = useQuery({
    queryKey: ["absences", "mine", status],
    queryFn: () => workforceApi.absences({ scope: "mine", status: status || undefined }),
  });
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("abs.title_my")}
        actions={
          <Button className="max-md:hidden!" onClick={() => setOpen(true)}>
            <Plus className="size-4" aria-hidden />
            {t("abs.create")}
          </Button>
        }
      />
      {balance.isLoading && <Skeleton className="h-40" />}
      {balance.data && (
        <BalanceCard
          b={balance.data}
          actions={
            <Select
              aria-label={t("abs.year")}
              className="w-full sm:w-32"
              value={String(year)}
              onChange={(e) => url.set({ year: e.target.value })}
            >
              {[current - 1, current, current + 1].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </Select>
          }
        />
      )}
      <Select
        aria-label={t("wf.status")}
        className="w-full sm:w-56"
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
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data && <AbsenceList items={q.data} emptyTitle={t("abs.empty")} emptyHint={t("abs.empty_hint")} />}
      <AbsenceDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}
