import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRight, Clock, LogIn, LogOut, QrCode, Timer } from "lucide-react";
import { workforceApi, type Shift, type TodayStatus } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { formatDateTime, todayInTz, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import {
  DAY_CLS,
  DayStatusBadge,
  PeriodSwitcher,
  dayLong,
  formatMinutes,
  monthLabel,
  monthOf,
  shiftDays,
  shiftMonth,
} from "./common";
import { OvertimeRequestDialog, SwapCreateDialog } from "./dialogs";

export function TodayCard({ today, className }: { today: TodayStatus; className?: string }) {
  const tz = useOrgTz();
  const hm = (v: string) => formatDateTime(v, tz, "HH:mm");
  return (
    <Card className={cn("space-y-4 p-5", className)}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
            {t("my.today")}
          </p>
          <p className="text-lg font-semibold capitalize">{dayLong(today.date)}</p>
        </div>
        {today.day && <DayStatusBadge status={today.day.status} />}
      </div>
      <p className="flex items-center gap-2 text-sm">
        <Clock className="size-4 text-muted-foreground" aria-hidden />
        {today.shift
          ? `${t("my.shift_time", { start: hm(today.shift.start_at), end: hm(today.shift.end_at) })}${today.shift.branch ? ` · ${today.shift.branch.name}` : ""}`
          : t("my.no_shift_today")}
      </p>
      <div>
        <p className="mb-2 text-sm font-medium">{t("my.marks")}</p>
        {today.marks.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("my.no_marks")}</p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {today.marks.map((m) => (
              <li
                key={m.id}
                className="inline-flex items-center gap-1.5 rounded-full bg-muted/70 px-3 py-1 text-sm"
              >
                {m.kind === "in" ? (
                  <LogIn className="size-3.5 text-success" aria-hidden />
                ) : (
                  <LogOut className="size-3.5 text-muted-foreground" aria-hidden />
                )}
                <span className="tabular-nums">{hm(m.at)}</span>
                <span className="sr-only">{m.kind === "in" ? t("ts.mark_in") : t("ts.mark_out")}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="flex items-start gap-2 rounded-2xl bg-primary-soft/60 p-3 text-sm text-primary">
        <QrCode className="mt-0.5 size-4 shrink-0" aria-hidden />
        {today.next_kind === "in" ? t("my.next_in") : t("my.next_out")}
      </p>
    </Card>
  );
}

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: string }) {
  return (
    <div className="rounded-2xl bg-muted/50 p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={cn("text-lg font-semibold tabular-nums", tone)}>{value}</p>
    </div>
  );
}

export default function MySchedulePage() {
  useDocumentTitle(t("nav.my_schedule"));
  const me = useMe();
  const tz = useOrgTz();
  const today = todayInTz(tz);
  const [month, setMonth] = useState(monthOf(today));
  const [otOpen, setOtOpen] = useState(false);
  const [swapFor, setSwapFor] = useState<Shift | "any" | null>(null);
  usePageAction({ icon: Timer, label: t("my.request_overtime"), onClick: () => setOtOpen(true) });

  const todayQ = useQuery({
    queryKey: ["attendance", "today"],
    queryFn: workforceApi.today,
    refetchInterval: 60_000,
  });
  const range = { start: today, end: shiftDays(today, 13), user: "me" };
  const upcoming = useQuery({ queryKey: ["shifts", range], queryFn: () => workforceApi.shifts(range) });
  const ts = useQuery({
    queryKey: ["timesheet", { month, user: me.id }],
    queryFn: () => workforceApi.timesheet({ month, user: me.id }),
  });
  const row = ts.data?.rows[0];
  const hm = (v: string) => formatDateTime(v, tz, "HH:mm");
  const now = Date.now();

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("nav.my_schedule")}
        actions={
          <div className="flex flex-wrap gap-2 max-md:hidden">
            <Button variant="outline" onClick={() => setSwapFor("any")}>
              <ArrowLeftRight className="size-4" aria-hidden />
              {t("swap.create")}
            </Button>
            <Button onClick={() => setOtOpen(true)}>
              <Timer className="size-4" aria-hidden />
              {t("ot.create")}
            </Button>
          </div>
        }
      />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div className="space-y-5">
          {todayQ.isLoading && <Skeleton className="h-56" />}
          {todayQ.isError && (
            <Card>
              <ErrorState onRetry={() => todayQ.refetch()} />
            </Card>
          )}
          {todayQ.data && <TodayCard today={todayQ.data} />}
          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold">{t("my.upcoming")}</h2>
            {upcoming.isLoading && <Skeleton className="h-32" />}
            {upcoming.data?.length === 0 && <EmptyState title={t("my.no_upcoming")} />}
            <ul className="divide-y">
              {upcoming.data?.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div className="min-w-0">
                    <p className="text-sm font-medium capitalize">{dayLong(s.date)}</p>
                    <p className="text-sm text-muted-foreground tabular-nums">
                      {hm(s.start_at)}–{hm(s.end_at)}
                      {s.branch ? ` · ${s.branch.name}` : ""}
                    </p>
                  </div>
                  {new Date(s.start_at).getTime() > now && (
                    <Button variant="ghost" size="sm" onClick={() => setSwapFor(s)}>
                      <ArrowLeftRight className="size-4" aria-hidden />
                      {t("my.offer_swap")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        </div>
        <Card className="p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold">{t("my.month")}</h2>
            <PeriodSwitcher
              label={monthLabel(month)}
              onPrev={() => setMonth(shiftMonth(month, -1))}
              onNext={() => setMonth(shiftMonth(month, 1))}
            />
          </div>
          {ts.isLoading && <Skeleton className="h-64" />}
          {ts.isError && <ErrorState onRetry={() => ts.refetch()} />}
          {ts.data && (
            <>
              <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                <Stat label={t("my.worked")} value={formatMinutes(row?.totals.worked_minutes)} />
                <Stat
                  label={t("my.late")}
                  value={row?.totals.days_late ?? 0}
                  tone={row?.totals.days_late ? "text-warning" : undefined}
                />
                <Stat
                  label={t("my.absent")}
                  value={row?.totals.days_absent ?? 0}
                  tone={row?.totals.days_absent ? "text-destructive" : undefined}
                />
                <Stat label={t("my.overtime")} value={formatMinutes(row?.totals.overtime_minutes)} />
              </div>
              <ul className="divide-y">
                {ts.data.dates
                  .filter((d) => row?.days[d])
                  .map((d) => {
                    const c = row!.days[d];
                    return (
                      <li key={d} className="flex items-center justify-between gap-2 py-2 text-sm">
                        <span className="capitalize">{dayLong(d)}</span>
                        <span className="flex items-center gap-2">
                          <span className="text-muted-foreground tabular-nums">
                            {c.worked_minutes ? formatMinutes(c.worked_minutes) : ""}
                          </span>
                          <span className={cn("rounded-full border px-2 py-0.5 text-xs", DAY_CLS[c.status])}>
                            {t(`day.status.${c.status}`)}
                          </span>
                        </span>
                      </li>
                    );
                  })}
              </ul>
            </>
          )}
        </Card>
      </div>
      <OvertimeRequestDialog open={otOpen} onOpenChange={setOtOpen} />
      <SwapCreateDialog
        open={!!swapFor}
        onOpenChange={(o) => !o && setSwapFor(null)}
        shift={swapFor && swapFor !== "any" ? swapFor : undefined}
      />
    </div>
  );
}
