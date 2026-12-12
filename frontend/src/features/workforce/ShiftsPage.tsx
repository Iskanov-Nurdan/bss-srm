import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download, Plus, Upload, Wand2 } from "lucide-react";
import { saveBlob } from "@/api/binary";
import { usersApi } from "@/api/endpoints";
import type { UserShort } from "@/api/types";
import { workforceApi, type Shift } from "@/api/workforce";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ReasonDialog } from "@/components/dialogs";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap } from "@/components/ui/misc";
import { UserChip } from "@/components/UserAvatar";
import { UserPicker } from "@/components/UserPicker";
import { usePageAction } from "@/app/pageAction";
import { toastError } from "@/lib/form";
import { formatDateTime, fromOrgTzToUtc, formatPlainDate, todayInTz, useOrgTz } from "@/lib/dates";
import { useCan, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import {
  BranchFilter,
  DepartmentFilter,
  PeriodSwitcher,
  dayLong,
  dayShort,
  isWeekend,
  shiftDays,
  useBranches,
  weekDates,
  weekStart,
} from "./common";
import { ShiftImportDialog } from "./ShiftImportDialog";

interface Draft {
  shift?: Shift;
  user?: UserShort;
  date: string;
}

function ShiftDialog({ draft, onClose }: { draft: Draft | null; onClose: () => void }) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const branches = useBranches();
  const s = draft?.shift;
  const init = () => ({
    users: s ? [s.user] : draft?.user ? [draft.user] : [],
    date: s?.date ?? draft?.date ?? todayInTz(tz),
    start: s ? formatDateTime(s.start_at, tz, "HH:mm") : "09:00",
    end: s ? formatDateTime(s.end_at, tz, "HH:mm") : "18:00",
    brk: s?.break_minutes ?? 60,
    branch: s?.branch?.id ?? "",
    note: s?.note ?? "",
  });
  const [v, setV] = useState(init);
  const [key, setKey] = useState("");
  const curKey = draft ? `${s?.id ?? "new"}:${draft.date}:${draft.user?.id ?? ""}` : "";
  if (key !== curKey) {
    setKey(curKey);
    setV(init());
  }
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const overnight = v.end <= v.start;
  const set = <K extends keyof ReturnType<typeof init>>(k: K, val: ReturnType<typeof init>[K]) =>
    setV((x) => ({ ...x, [k]: val }));
  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["shifts"] });
    void qc.invalidateQueries({ queryKey: ["timesheet"] });
  };

  const submit = async () => {
    if (!v.users.length) return setErrors({ user_id: t("validation.required") });
    const start_at = fromOrgTzToUtc(`${v.date}T${v.start}:00`, tz);
    const end_at = fromOrgTzToUtc(`${overnight ? shiftDays(v.date, 1) : v.date}T${v.end}:00`, tz);
    const body = {
      date: v.date,
      start_at,
      end_at,
      break_minutes: Number(v.brk),
      branch_id: v.branch || null,
      note: v.note,
    };
    setBusy(true);
    setErrors({});
    try {
      if (s) await workforceApi.patchShift(s.id, body);
      else await workforceApi.createShift({ ...body, user_id: v.users[0].id });
      toast.success(t("common.saved"));
      invalidate();
      onClose();
    } catch (e) {
      toastError(e);
      if (isApiError(e) && e.code === "validation_error") {
        setErrors(
          Object.fromEntries(
            Object.entries(e.details).map(([k, m]) => [k, Array.isArray(m) ? m.join(" ") : String(m)]),
          ),
        );
      }
    } finally {
      setBusy(false);
    }
  };
  const cancel = useMutation({
    mutationFn: (reason: string) => workforceApi.cancelShift(s!.id, reason),
    onSuccess: () => {
      toast.success(t("shift.cancelled"));
      setCancelling(false);
      invalidate();
      onClose();
    },
    onError: toastError,
  });

  return (
    <>
      <Dialog
        open={!!draft && !cancelling}
        onOpenChange={(o) => !o && onClose()}
        title={s ? t("shift.edit") : t("shift.create")}
      >
        <div className="space-y-4">
          <Field label={t("wf.employee")} required error={errors.user_id}>
            {(p) =>
              s ? (
                <UserChip user={s.user} />
              ) : (
                <UserPicker
                  id={p.id}
                  aria-invalid={p["aria-invalid"]}
                  value={v.users}
                  onChange={(u) => set("users", u.slice(-1))}
                />
              )
            }
          </Field>
          <Field label={t("wf.date")} required error={errors.date}>
            {(p) => <Input {...p} type="date" value={v.date} onChange={(e) => set("date", e.target.value)} />}
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label={t("shift.start")} required error={errors.start_at}>
              {(p) => (
                <Input {...p} type="time" value={v.start} onChange={(e) => set("start", e.target.value)} />
              )}
            </Field>
            <Field
              label={t("shift.end")}
              required
              error={errors.end_at}
              hint={overnight ? t("sched.overnight") : undefined}
            >
              {(p) => <Input {...p} type="time" value={v.end} onChange={(e) => set("end", e.target.value)} />}
            </Field>
            <Field label={t("shift.break")} error={errors.break_minutes}>
              {(p) => (
                <Input
                  {...p}
                  type="number"
                  min={0}
                  max={240}
                  value={v.brk}
                  onChange={(e) => set("brk", Number(e.target.value))}
                />
              )}
            </Field>
            <Field label={t("wf.branch")} error={errors.branch_id}>
              {(p) => (
                <Select {...p} value={v.branch} onChange={(e) => set("branch", e.target.value)}>
                  <option value="">{t("wf.no_branch")}</option>
                  {branches.data?.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <Field label={t("shift.note")} error={errors.note}>
            {(p) => (
              <Textarea
                {...p}
                className="min-h-16"
                maxLength={255}
                value={v.note}
                onChange={(e) => set("note", e.target.value)}
              />
            )}
          </Field>
          {s && (
            <p className="text-xs text-muted-foreground">
              {t(`shift.source.${s.source}`)}
              {s.schedule ? ` · ${s.schedule.name}` : ""}
            </p>
          )}
          <div className="flex flex-wrap justify-between gap-2">
            {s ? (
              <Button variant="ghost" className="text-destructive" onClick={() => setCancelling(true)}>
                {t("shift.cancel")}
              </Button>
            ) : (
              <span />
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={onClose}>
                {t("common.cancel")}
              </Button>
              <Button onClick={submit} loading={busy}>
                {s ? t("wf.save") : t("wf.create")}
              </Button>
            </div>
          </div>
        </div>
      </Dialog>
      <ReasonDialog
        open={cancelling}
        onOpenChange={setCancelling}
        title={t("shift.cancel_title")}
        label={t("wf.reason")}
        required={false}
        confirmLabel={t("shift.cancel")}
        loading={cancel.isPending}
        onSubmit={(r) => cancel.mutate(r)}
      />
    </>
  );
}

function GenerateDialog({
  open,
  onOpenChange,
  monday,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  monday: string;
}) {
  const qc = useQueryClient();
  const [from, setFrom] = useState(monday);
  const [to, setTo] = useState(shiftDays(monday, 6));
  const [dept, setDept] = useState("");
  const [key, setKey] = useState("");
  if (open && key !== monday) {
    setKey(monday);
    setFrom(monday);
    setTo(shiftDays(monday, 6));
  }
  const gen = useMutation({
    mutationFn: () => workforceApi.generateShifts({ start: from, end: to, department_id: dept || null }),
    onSuccess: (r) => {
      toast.success(t("shift.generated", r));
      void qc.invalidateQueries({ queryKey: ["shifts"] });
      void qc.invalidateQueries({ queryKey: ["timesheet"] });
      onOpenChange(false);
    },
    onError: toastError,
  });
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("shift.generate_title")}
      description={t("shift.generate_hint")}
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button loading={gen.isPending} onClick={() => gen.mutate()}>
            {t("shift.generate")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Field label={t("shift.from_period")} required>
            {(p) => <Input {...p} type="date" value={from} onChange={(e) => setFrom(e.target.value)} />}
          </Field>
          <Field label={t("shift.to_period")} required>
            {(p) => (
              <Input {...p} type="date" min={from} value={to} onChange={(e) => setTo(e.target.value)} />
            )}
          </Field>
        </div>
        <DepartmentFilter value={dept} onChange={setDept} className="sm:w-full" />
      </div>
    </Dialog>
  );
}

function ShiftChip({ s, onClick }: { s: Shift; onClick?: () => void }) {
  const tz = useOrgTz();
  const label = `${formatDateTime(s.start_at, tz, "HH:mm")}–${formatDateTime(s.end_at, tz, "HH:mm")}`;
  const cls = cn(
    "block w-full rounded-xl px-2 py-1.5 text-left text-xs leading-tight tabular-nums transition",
    s.source === "swap"
      ? "bg-info/12 text-info"
      : s.source === "manual"
        ? "bg-warning/15 text-foreground"
        : "bg-primary-soft text-primary",
    onClick &&
      "min-h-11 hover:brightness-95 focus-visible:outline-2 focus-visible:outline-primary md:min-h-0",
  );
  const inner = (
    <>
      <span className="font-semibold">{label}</span>
      {s.branch && <span className="block truncate opacity-80">{s.branch.name}</span>}
    </>
  );
  return onClick ? (
    <button type="button" className={cls} onClick={onClick} title={s.note || undefined}>
      {inner}
    </button>
  ) : (
    <div className={cls}>{inner}</div>
  );
}

export default function ShiftsPage() {
  useDocumentTitle(t("shift.title"));
  const tz = useOrgTz();
  const canManage = useCan("schedules.manage");
  const canUsers = useCan("users.view");
  const depts = useVisibleDepartments();
  const url = useUrlState<"week" | "department" | "branch">();
  const monday = url.get("week") || weekStart(todayInTz(tz));
  const days = weekDates(monday);
  const dept = url.get("department");
  const branch = url.get("branch");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [generating, setGenerating] = useState(false);
  const [importing, setImporting] = useState(false);
  const [exporting, setExporting] = useState(false);
  usePageAction(
    canManage
      ? { icon: Plus, label: t("shift.create"), onClick: () => setDraft({ date: todayInTz(tz) }) }
      : null,
  );

  const params = { start: days[0], end: days[6], department: dept || undefined, branch: branch || undefined };
  const shifts = useQuery({ queryKey: ["shifts", params], queryFn: () => workforceApi.shifts(params) });
  const deptIds = dept ? [dept] : depts.data.map((d) => d.id);
  const staff = useQuery({
    queryKey: ["users", "shift-grid", deptIds.join(","), branch],
    queryFn: () => usersApi.list({ department: deptIds.join(","), page_size: 100, ordering: "department" }),
    enabled: canManage && canUsers && deptIds.length > 0,
    staleTime: 60_000,
  });

  const rows = useMemo(() => {
    const map = new Map<string, UserShort>();
    for (const u of staff.data?.results ?? []) map.set(u.id, u);
    for (const s of shifts.data ?? []) map.set(s.user.id, s.user);
    const byUser = new Map<string, Map<string, Shift[]>>();
    for (const s of shifts.data ?? []) {
      const m = byUser.get(s.user.id) ?? new Map<string, Shift[]>();
      m.set(s.date, [...(m.get(s.date) ?? []), s]);
      byUser.set(s.user.id, m);
    }
    const users = [...map.values()].filter((u) => !branch || byUser.has(u.id));
    return users.map((u) => ({ user: u, days: byUser.get(u.id) ?? new Map<string, Shift[]>() }));
  }, [staff.data, shifts.data, branch]);

  const today = todayInTz(tz);
  const exportXlsx = async () => {
    setExporting(true);
    try {
      const r = await workforceApi.shiftsExport(params);
      saveBlob(r.blob, r.filename ?? `shifts-${days[0]}_${days[6]}.xlsx`);
    } catch (e) {
      toastError(e);
    } finally {
      setExporting(false);
    }
  };
  const label = t("shift.week_of", {
    from: formatPlainDate(days[0]).slice(0, 5),
    to: formatPlainDate(days[6]),
  });
  const loading = shifts.isLoading || (canManage && staff.isLoading);

  return (
    <div className="space-y-4">
      <PageHeader
        title={t("shift.title")}
        actions={
          <div className="flex flex-wrap gap-2 max-md:hidden">
            <Button variant="outline" loading={exporting} onClick={exportXlsx}>
              <Download className="size-4" aria-hidden />
              {t("wf.export")}
            </Button>
            {canManage && (
              <>
                <Button variant="outline" onClick={() => setImporting(true)}>
                  <Upload className="size-4" aria-hidden />
                  {t("wf.import")}
                </Button>
                <Button variant="outline" onClick={() => setGenerating(true)}>
                  <Wand2 className="size-4" aria-hidden />
                  {t("shift.generate")}
                </Button>
                <Button onClick={() => setDraft({ date: today })}>
                  <Plus className="size-4" aria-hidden />
                  {t("shift.create")}
                </Button>
              </>
            )}
          </div>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <PeriodSwitcher
          label={label}
          onPrev={() => url.set({ week: shiftDays(monday, -7) })}
          onNext={() => url.set({ week: shiftDays(monday, 7) })}
          onToday={() => url.set({ week: undefined })}
        />
        <div className="flex w-full flex-wrap gap-2 sm:ml-auto sm:w-auto">
          <DepartmentFilter value={dept} onChange={(v) => url.set({ department: v })} />
          <BranchFilter value={branch} onChange={(v) => url.set({ branch: v })} />
        </div>
      </div>
      <div className={cn("grid gap-2 md:hidden", canManage ? "grid-cols-2" : "grid-cols-1")}>
        <Button variant="outline" loading={exporting} onClick={exportXlsx}>
          <Download className="size-4" aria-hidden />
          {t("wf.export")}
        </Button>
        {canManage && (
          <>
            <Button variant="outline" onClick={() => setImporting(true)}>
              <Upload className="size-4" aria-hidden />
              {t("wf.import")}
            </Button>
            <Button variant="outline" className="col-span-2" onClick={() => setGenerating(true)}>
              <Wand2 className="size-4" aria-hidden />
              {t("shift.generate")}
            </Button>
          </>
        )}
      </div>
      {loading && <Skeleton className="h-80" />}
      {shifts.isError && (
        <Card>
          <ErrorState onRetry={() => shifts.refetch()} />
        </Card>
      )}
      {!loading && shifts.data && rows.length === 0 && (
        <Card>
          <EmptyState title={t("shift.empty_week")} />
        </Card>
      )}
      {!loading && rows.length > 0 && (
        <>
          {/* десктоп и планшет: сетка сотрудники × дни */}
          <Card className="max-md:hidden">
            <TableWrap>
              <table className="w-full min-w-[860px] table-fixed border-separate border-spacing-0 text-sm">
                <thead>
                  <tr>
                    <th className="sticky left-0 z-10 w-52 bg-card px-3 py-3 text-left text-xs font-semibold text-muted-foreground">
                      {t("wf.employee")}
                    </th>
                    {days.map((d) => (
                      <th
                        key={d}
                        className={cn(
                          "px-1.5 py-3 text-center text-xs font-semibold capitalize",
                          d === today
                            ? "text-primary"
                            : isWeekend(d)
                              ? "text-muted-foreground/70"
                              : "text-muted-foreground",
                        )}
                      >
                        {dayShort(d)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map(({ user, days: cells }) => {
                    const editable = canManage;
                    return (
                      <tr key={user.id} className="group">
                        <td className="sticky left-0 z-10 border-t bg-card px-3 py-2">
                          <UserChip user={user} />
                        </td>
                        {days.map((d) => {
                          const list = cells.get(d) ?? [];
                          return (
                            <td
                              key={d}
                              className={cn(
                                "border-t px-1 py-1.5 align-top",
                                d === today && "bg-primary-soft/25",
                                isWeekend(d) && "bg-muted/30",
                              )}
                            >
                              <div className="space-y-1">
                                {list.map((s) => (
                                  <ShiftChip
                                    key={s.id}
                                    s={s}
                                    onClick={
                                      s.can_edit ? () => setDraft({ shift: s, date: s.date }) : undefined
                                    }
                                  />
                                ))}
                                {editable && list.length === 0 && (
                                  <button
                                    type="button"
                                    aria-label={`${t("shift.create")}: ${user.full_name}, ${formatPlainDate(d)}`}
                                    onClick={() => setDraft({ user, date: d })}
                                    className="flex h-9 w-full items-center justify-center rounded-xl text-muted-foreground/0 transition group-hover:text-muted-foreground/60 hover:bg-muted hover:text-muted-foreground focus-visible:text-muted-foreground focus-visible:outline-2 focus-visible:outline-primary"
                                  >
                                    <Plus className="size-4" aria-hidden />
                                  </button>
                                )}
                              </div>
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </TableWrap>
          </Card>
          {/* мобильный: повестка по дням */}
          <div className="space-y-3 md:hidden">
            {days.map((d) => {
              const list = (shifts.data ?? []).filter((s) => s.date === d);
              return (
                <Card key={d} className="p-4">
                  <p className={cn("mb-2 text-sm font-semibold capitalize", d === today && "text-primary")}>
                    {dayLong(d)}
                  </p>
                  {list.length === 0 ? (
                    <p className="text-sm text-muted-foreground">—</p>
                  ) : (
                    <ul className="space-y-2">
                      {list.map((s) => (
                        <li key={s.id} className="grid grid-cols-[minmax(0,1fr)_8rem] items-center gap-2">
                          <UserChip user={s.user} />
                          <ShiftChip
                            s={s}
                            onClick={s.can_edit ? () => setDraft({ shift: s, date: s.date }) : undefined}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
              );
            })}
          </div>
        </>
      )}
      <ShiftDialog draft={draft} onClose={() => setDraft(null)} />
      <ShiftImportDialog open={importing} onOpenChange={setImporting} />
      <GenerateDialog open={generating} onOpenChange={setGenerating} monday={monday} />
    </div>
  );
}
