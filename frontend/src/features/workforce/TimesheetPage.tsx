import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download, Lock, LockOpen, LogIn, LogOut, RefreshCw } from "lucide-react";
import { saveBlob } from "@/api/binary";
import type { UserShort } from "@/api/types";
import {
  MANUAL_DAY_STATUSES,
  workforceApi,
  type DayStatus,
  type MarkKind,
  type TimesheetDayCell,
} from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ConfirmDialog } from "@/components/dialogs";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap } from "@/components/ui/misc";
import { UserAvatar } from "@/components/UserAvatar";
import { usePageAction } from "@/app/pageAction";
import { toastError } from "@/lib/form";
import {
  formatDateTime,
  formatPlainDate,
  fromInputDateTime,
  todayInTz,
  toInputDateTime,
  useOrgTz,
} from "@/lib/dates";
import { useCan, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import {
  BranchFilter,
  DAY_CLS,
  DayStatusBadge,
  DepartmentFilter,
  PeriodSwitcher,
  formatMinutes,
  hoursShort,
  isWeekend,
  monthLabel,
  monthOf,
  shiftMonth,
} from "./common";

const LEGEND: DayStatus[] = [
  "present",
  "late",
  "absent",
  "incomplete",
  "day_off",
  "holiday",
  "sick",
  "vacation",
  "excused",
  "unpaid",
  "trip",
  "scheduled",
];

function Cell({ c, onClick, label }: { c?: TimesheetDayCell; onClick?: () => void; label: string }) {
  const code = c ? t(`day.code.${c.status}`) : "";
  const cls = cn(
    "flex h-11 w-full min-w-11 items-center justify-center rounded-lg border text-[11px] font-semibold tabular-nums md:h-9 md:min-w-8",
    c ? DAY_CLS[c.status] : "border-transparent text-muted-foreground/40",
    c?.is_adjusted && "ring-1 ring-primary/50 ring-inset",
    onClick &&
      "cursor-pointer transition hover:brightness-95 focus-visible:outline-2 focus-visible:outline-primary",
  );
  return onClick ? (
    <button type="button" className={cls} onClick={onClick} aria-label={label} title={label}>
      {code || "·"}
    </button>
  ) : (
    <span className={cls} title={label}>
      {code}
    </span>
  );
}

function DayDialog({
  target,
  onClose,
}: {
  target: { user: UserShort; date: string } | null;
  onClose: () => void;
}) {
  const tz = useOrgTz();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["timesheet", "day", target?.user.id, target?.date],
    queryFn: () => workforceApi.timesheetDay(target!.user.id, target!.date),
    enabled: !!target,
  });
  const d = q.data;
  const [status, setStatus] = useState<DayStatus | "">("");
  const [worked, setWorked] = useState("");
  const [late, setLate] = useState("");
  const [reason, setReason] = useState("");
  const [markKind, setMarkKind] = useState<MarkKind>("in");
  const [markAt, setMarkAt] = useState("");
  const [markNote, setMarkNote] = useState("");
  const [loadedFor, setLoadedFor] = useState("");
  const loadKey = d ? `${d.user.id}:${d.date}:${q.dataUpdatedAt}` : "";
  if (d && loadedFor !== loadKey) {
    setLoadedFor(loadKey);
    setStatus(d.day?.status ?? "");
    setWorked(String(d.day?.worked_minutes ?? 0));
    setLate(String(d.day?.late_minutes ?? 0));
    setReason("");
    setMarkAt(toInputDateTime(d.shift?.start_at ?? `${d.date}T03:00:00Z`, tz));
    setMarkNote("");
  }
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["timesheet"] });
  };
  const adjust = useMutation({
    mutationFn: (body: Parameters<typeof workforceApi.adjustDay>[2]) =>
      workforceApi.adjustDay(target!.user.id, target!.date, body),
    onSuccess: () => {
      toast.success(t("common.saved"));
      refresh();
    },
    onError: toastError,
  });
  const mark = useMutation({
    mutationFn: () =>
      workforceApi.manualMark({
        user_id: target!.user.id,
        kind: markKind,
        at: fromInputDateTime(markAt, tz)!,
        note: markNote.trim(),
      }),
    onSuccess: () => {
      toast.success(t("common.saved"));
      setMarkNote("");
      refresh();
    },
    onError: toastError,
  });
  const editable = !!d?.can_adjust && !d.period_closed;
  const hm = (v: string | null | undefined) => (v ? formatDateTime(v, tz, "HH:mm") : "—");
  const title = target
    ? t("ts.day_title", { name: target.user.full_name, date: formatPlainDate(target.date) })
    : "";

  return (
    <Dialog open={!!target} onOpenChange={(o) => !o && onClose()} title={title} side>
      {q.isLoading && <Skeleton className="h-64" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {d && (
        <div className="space-y-5 pb-4">
          <div className="flex flex-wrap items-center gap-2">
            {d.day ? (
              <DayStatusBadge status={d.day.status} />
            ) : (
              <Badge className="text-muted-foreground">{t("day.status.day_off")}</Badge>
            )}
            {d.day?.is_adjusted && d.adjusted_by && (
              <span className="text-xs text-muted-foreground">
                {t("ts.adjusted", { name: d.adjusted_by.full_name })}
                {d.day.adjust_reason ? `: ${d.day.adjust_reason}` : ""}
              </span>
            )}
          </div>
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
            {[
              [t("ts.planned"), formatMinutes(d.day?.planned_minutes)],
              [t("ts.worked"), formatMinutes(d.day?.worked_minutes)],
              [t("ts.late"), formatMinutes(d.day?.late_minutes)],
              [t("ts.early"), formatMinutes(d.day?.early_leave_minutes)],
              [t("ts.overtime"), formatMinutes(d.day?.overtime_minutes)],
              [t("ts.first_in"), `${hm(d.day?.first_in)} / ${hm(d.day?.last_out)}`],
            ].map(([k, v]) => (
              <div key={k} className="rounded-2xl bg-muted/50 p-3">
                <dt className="text-xs text-muted-foreground">{k}</dt>
                <dd className="font-semibold tabular-nums">{v}</dd>
              </div>
            ))}
          </dl>
          {!!d.day?.actual_overtime_minutes && (
            <p className="text-xs text-muted-foreground">
              {t("ts.actual_overtime", { v: formatMinutes(d.day.actual_overtime_minutes) })}
            </p>
          )}
          <section>
            <h3 className="mb-2 text-sm font-semibold">{t("shift.edit")}</h3>
            <p className="text-sm text-muted-foreground">
              {d.shift
                ? `${hm(d.shift.start_at)}–${hm(d.shift.end_at)}${d.shift.branch ? ` · ${d.shift.branch.name}` : ""}`
                : t("ts.no_shift")}
            </p>
          </section>
          <section>
            <h3 className="mb-2 text-sm font-semibold">{t("my.marks")}</h3>
            {d.marks.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t("my.no_marks")}</p>
            ) : (
              <ul className="space-y-1.5">
                {d.marks.map((m) => (
                  <li key={m.id} className="flex flex-wrap items-center gap-2 text-sm">
                    {m.kind === "in" ? (
                      <LogIn className="size-4 text-success" aria-hidden />
                    ) : (
                      <LogOut className="size-4 text-muted-foreground" aria-hidden />
                    )}
                    <span className="font-medium tabular-nums">
                      {formatDateTime(m.at, tz, "dd.MM HH:mm")}
                    </span>
                    <span className="text-muted-foreground">
                      {m.kind === "in" ? t("ts.mark_in") : t("ts.mark_out")} · {t(`ts.method.${m.method}`)}
                      {m.checkpoint ? ` · ${m.checkpoint.name}` : ""}
                      {m.created_by ? ` · ${m.created_by.full_name}` : ""}
                      {m.note ? ` · ${m.note}` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          {d.period_closed && (
            <p className="rounded-2xl bg-muted/60 p-3 text-sm text-muted-foreground">
              {t("ts.period_closed_hint")}
            </p>
          )}
          {editable && (
            <>
              <section className="space-y-3 rounded-3xl border p-4">
                <h3 className="text-sm font-semibold">{t("ts.adjust")}</h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Field label={t("wf.status")}>
                    {(p) => (
                      <Select {...p} value={status} onChange={(e) => setStatus(e.target.value as DayStatus)}>
                        {status && !MANUAL_DAY_STATUSES.includes(status as DayStatus) && (
                          <option value={status}>{t(`day.status.${status}`)}</option>
                        )}
                        {MANUAL_DAY_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {t(`day.status.${s}`)}
                          </option>
                        ))}
                      </Select>
                    )}
                  </Field>
                  <Field label={`${t("ts.worked")}, мин`}>
                    {(p) => (
                      <Input
                        {...p}
                        type="number"
                        min={0}
                        max={1440}
                        value={worked}
                        onChange={(e) => setWorked(e.target.value)}
                      />
                    )}
                  </Field>
                  <Field label={`${t("ts.late")}, мин`}>
                    {(p) => (
                      <Input
                        {...p}
                        type="number"
                        min={0}
                        max={1440}
                        value={late}
                        onChange={(e) => setLate(e.target.value)}
                      />
                    )}
                  </Field>
                </div>
                <Field label={t("wf.reason")} required>
                  {(p) => (
                    <Textarea
                      {...p}
                      className="min-h-16"
                      maxLength={255}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                    />
                  )}
                </Field>
                <div className="flex flex-wrap justify-end gap-2">
                  {d.day?.is_adjusted && (
                    <Button
                      variant="ghost"
                      loading={adjust.isPending}
                      onClick={() => adjust.mutate({ reset: true })}
                    >
                      {t("ts.reset")}
                    </Button>
                  )}
                  <Button
                    disabled={!reason.trim() || !status}
                    loading={adjust.isPending}
                    onClick={() =>
                      adjust.mutate({
                        status: status as DayStatus,
                        worked_minutes: Number(worked) || 0,
                        late_minutes: Number(late) || 0,
                        reason: reason.trim(),
                      })
                    }
                  >
                    {t("ts.adjust_save")}
                  </Button>
                </div>
              </section>
              <section className="space-y-3 rounded-3xl border p-4">
                <h3 className="text-sm font-semibold">{t("ts.manual_mark")}</h3>
                <div className="grid gap-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
                  <Field label={t("ts.mark_kind")}>
                    {(p) => (
                      <Select
                        {...p}
                        value={markKind}
                        onChange={(e) => setMarkKind(e.target.value as MarkKind)}
                      >
                        <option value="in">{t("ts.mark_in")}</option>
                        <option value="out">{t("ts.mark_out")}</option>
                      </Select>
                    )}
                  </Field>
                  <Field label={t("ts.mark_time")}>
                    {(p) => (
                      <Input
                        {...p}
                        type="datetime-local"
                        value={markAt}
                        onChange={(e) => setMarkAt(e.target.value)}
                      />
                    )}
                  </Field>
                </div>
                <Field label={t("wf.reason")} required>
                  {(p) => (
                    <Input
                      {...p}
                      maxLength={255}
                      value={markNote}
                      onChange={(e) => setMarkNote(e.target.value)}
                    />
                  )}
                </Field>
                <div className="flex justify-end">
                  <Button
                    variant="secondary"
                    disabled={!markNote.trim() || !markAt}
                    loading={mark.isPending}
                    onClick={() => mark.mutate()}
                  >
                    {t("ts.add_mark")}
                  </Button>
                </div>
              </section>
            </>
          )}
        </div>
      )}
    </Dialog>
  );
}

export default function TimesheetPage() {
  useDocumentTitle(t("ts.title"));
  usePageAction(null);
  const tz = useOrgTz();
  const qc = useQueryClient();
  const canManage = useCan("timesheet.manage");
  const url = useUrlState<"month" | "department" | "branch">();
  const month = url.get("month") || monthOf(todayInTz(tz));
  const params = {
    month,
    department: url.get("department") || undefined,
    branch: url.get("branch") || undefined,
  };
  const q = useQuery({ queryKey: ["timesheet", params], queryFn: () => workforceApi.timesheet(params) });
  const [open, setOpen] = useState<{ user: UserShort; date: string } | null>(null);
  const [confirm, setConfirm] = useState<"close" | "reopen" | null>(null);
  const data = q.data;
  const closed = data?.period.status === "closed";
  const today = todayInTz(tz);
  const [exporting, setExporting] = useState(false);
  const exportXlsx = async () => {
    setExporting(true);
    try {
      const r = await workforceApi.timesheetExport(params);
      saveBlob(r.blob, r.filename ?? `timesheet-${month}.xlsx`);
    } catch (e) {
      toastError(e);
    } finally {
      setExporting(false);
    }
  };

  const period = useMutation({
    mutationFn: () =>
      confirm === "close" ? workforceApi.closePeriod(month) : workforceApi.reopenPeriod(month),
    onSuccess: () => {
      toast.success(t("common.saved"));
      setConfirm(null);
      void qc.invalidateQueries({ queryKey: ["timesheet"] });
    },
    onError: toastError,
  });
  const recompute = useMutation({
    mutationFn: () => workforceApi.recompute(month),
    onSuccess: (r) => {
      toast.success(t("ts.recomputed", { n: r.recomputed_days }));
      void qc.invalidateQueries({ queryKey: ["timesheet"] });
    },
    onError: toastError,
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title={t("ts.title")}
        description={
          data && (
            <span className="inline-flex items-center gap-1.5">
              {closed ? (
                <Lock className="size-3.5" aria-hidden />
              ) : (
                <LockOpen className="size-3.5" aria-hidden />
              )}
              {closed ? t("ts.closed") : t("ts.open")}
              {closed && data.period.closed_by
                ? ` · ${data.period.closed_by.full_name}, ${formatDateTime(data.period.closed_at, tz)}`
                : ""}
            </span>
          )
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" loading={exporting} disabled={!data?.rows.length} onClick={exportXlsx}>
              <Download className="size-4" aria-hidden />
              {t("wf.export")}
            </Button>
            {canManage && !closed && (
              <Button variant="outline" loading={recompute.isPending} onClick={() => recompute.mutate()}>
                <RefreshCw className="size-4" aria-hidden />
                {t("ts.recompute")}
              </Button>
            )}
            {data?.can_close && (
              <Button
                variant={closed ? "outline" : "default"}
                onClick={() => setConfirm(closed ? "reopen" : "close")}
              >
                {closed ? (
                  <LockOpen className="size-4" aria-hidden />
                ) : (
                  <Lock className="size-4" aria-hidden />
                )}
                {closed ? t("ts.reopen") : t("ts.close")}
              </Button>
            )}
          </div>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <PeriodSwitcher
          label={monthLabel(month)}
          onPrev={() => url.set({ month: shiftMonth(month, -1) })}
          onNext={() => url.set({ month: shiftMonth(month, 1) })}
          onToday={() => url.set({ month: undefined })}
        />
        <div className="flex w-full flex-wrap gap-2 sm:ml-auto sm:w-auto">
          <DepartmentFilter value={url.get("department")} onChange={(v) => url.set({ department: v })} />
          <BranchFilter value={url.get("branch")} onChange={(v) => url.set({ branch: v })} />
        </div>
      </div>
      {q.isLoading && <Skeleton className="h-96" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {data && data.rows.length === 0 && (
        <Card>
          <EmptyState title={t("ts.empty")} />
        </Card>
      )}
      {data && data.rows.length > 0 && (
        <Card>
          <TableWrap>
            <table className="w-max min-w-full border-separate border-spacing-0 text-sm">
              <thead>
                <tr>
                  <th className="sticky left-0 z-10 min-w-36 bg-card px-3 py-2 text-left text-xs font-semibold text-muted-foreground sm:min-w-52">
                    {t("wf.employee")}
                  </th>
                  {data.dates.map((d) => (
                    <th
                      key={d}
                      className={cn(
                        "w-9 px-0.5 py-2 text-center text-[11px] font-semibold tabular-nums",
                        d === today
                          ? "text-primary"
                          : data.holidays.includes(d)
                            ? "text-info"
                            : isWeekend(d)
                              ? "text-muted-foreground/60"
                              : "text-muted-foreground",
                      )}
                    >
                      {Number(d.slice(8))}
                    </th>
                  ))}
                  <th className="px-2 py-2 text-right text-xs font-semibold text-muted-foreground">
                    {t("ts.total_hours")}
                  </th>
                  <th className="px-2 py-2 text-right text-xs font-semibold whitespace-nowrap text-muted-foreground">
                    {t("ts.total_days")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr key={r.user.id}>
                    <td className="sticky left-0 z-10 border-t bg-card px-3 py-1.5">
                      <span className="flex min-w-0 items-center gap-2">
                        <UserAvatar name={r.user.full_name} src={r.user.avatar_url} size={26} />
                        <span className="max-w-28 truncate text-sm sm:max-w-40">{r.user.full_name}</span>
                      </span>
                    </td>
                    {data.dates.map((d) => {
                      const c = r.days[d];
                      const label = `${r.user.full_name}, ${formatPlainDate(d)}: ${c ? t(`day.status.${c.status}`) : "—"}${c?.worked_minutes ? `, ${formatMinutes(c.worked_minutes)}` : ""}`;
                      return (
                        <td key={d} className={cn("border-t px-0.5 py-1", isWeekend(d) && "bg-muted/25")}>
                          <Cell c={c} label={label} onClick={() => setOpen({ user: r.user, date: d })} />
                        </td>
                      );
                    })}
                    <td className="border-t px-2 py-1.5 text-right font-semibold tabular-nums">
                      {hoursShort(r.totals.worked_minutes)}
                    </td>
                    <td className="border-t px-2 py-1.5 text-right text-xs whitespace-nowrap tabular-nums text-muted-foreground">
                      {r.totals.days_present}
                      {r.totals.days_late ? (
                        <span className="text-warning"> · {r.totals.days_late}</span>
                      ) : null}
                      {r.totals.days_absent ? (
                        <span className="text-destructive"> · {r.totals.days_absent}</span>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </Card>
      )}
      <details className="rounded-3xl bg-card p-4 shadow-soft">
        <summary className="min-h-11 cursor-pointer content-center text-sm font-medium">
          {t("ts.legend")}
        </summary>
        <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
          {LEGEND.map((s) => (
            <li key={s} className="flex items-center gap-2 text-sm">
              <span
                className={cn(
                  "flex h-7 w-9 items-center justify-center rounded-lg border text-[11px] font-semibold",
                  DAY_CLS[s],
                )}
              >
                {t(`day.code.${s}`)}
              </span>
              {t(`day.status.${s}`)}
            </li>
          ))}
        </ul>
      </details>
      <DayDialog target={open} onClose={() => setOpen(null)} />
      <ConfirmDialog
        open={!!confirm}
        onOpenChange={(o) => !o && setConfirm(null)}
        title={confirm === "close" ? t("ts.close") : t("ts.reopen")}
        description={t(confirm === "close" ? "ts.close_confirm" : "ts.reopen_confirm", {
          month: monthLabel(month),
        })}
        loading={period.isPending}
        onConfirm={() => period.mutate()}
      />
    </div>
  );
}
