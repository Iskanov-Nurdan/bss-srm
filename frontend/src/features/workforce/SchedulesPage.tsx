import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CalendarPlus, Minus, Moon, Pencil, Plus } from "lucide-react";
import type { UserShort } from "@/api/types";
import { workforceApi, type ScheduleAssignment, type ScheduleKind, type WorkSchedule } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ConfirmDialog } from "@/components/dialogs";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import {
  Badge,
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
import { UserPicker } from "@/components/UserPicker";
import { usePageAction } from "@/app/pageAction";
import { isApiError } from "@/api/errors";
import { toastError } from "@/lib/form";
import { formatPlainDate, todayInTz, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { DepartmentFilter, WEEKDAY_LABELS, useBranches } from "./common";

type FieldErrors = Record<string, string>;

function useFieldErrors() {
  const [errors, setErrors] = useState<FieldErrors>({});
  const fromApi = (e: unknown) => {
    toastError(e);
    if (isApiError(e) && e.code === "validation_error") {
      const out: FieldErrors = {};
      for (const [k, v] of Object.entries(e.details)) out[k] = Array.isArray(v) ? v.join(" ") : String(v);
      setErrors(out);
    }
  };
  return { errors, setErrors, fromApi };
}

function ScheduleDialog({
  schedule,
  open,
  onOpenChange,
}: {
  schedule?: WorkSchedule;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const init = () => ({
    name: schedule?.name ?? "",
    kind: (schedule?.kind ?? "weekly") as ScheduleKind,
    weekdays: schedule?.weekdays ?? [1, 2, 3, 4, 5],
    cycle: schedule?.cycle_pattern.length ? schedule.cycle_pattern : [true, true, false, false],
    start: schedule?.start_time ?? "09:00",
    end: schedule?.end_time ?? "18:00",
    brk: schedule?.break_minutes ?? 60,
    grace: schedule?.grace_minutes ?? 5,
    active: schedule?.is_active ?? true,
  });
  const [v, setV] = useState(init);
  const [key, setKey] = useState<string | undefined>(undefined);
  const curKey = `${schedule?.id ?? "new"}:${open}`;
  if (key !== curKey) {
    setKey(curKey);
    setV(init());
  }
  const { errors, setErrors, fromApi } = useFieldErrors();
  const [busy, setBusy] = useState(false);
  const overnight = v.end <= v.start;
  const set = <K extends keyof ReturnType<typeof init>>(k: K, val: ReturnType<typeof init>[K]) =>
    setV((s) => ({ ...s, [k]: val }));

  const submit = async () => {
    if (!v.name.trim()) return setErrors({ name: t("validation.required") });
    setBusy(true);
    setErrors({});
    const body = {
      name: v.name.trim(),
      kind: v.kind,
      weekdays: v.kind === "weekly" ? [...v.weekdays].sort() : [],
      cycle_pattern: v.kind === "cycle" ? v.cycle : [],
      start_time: v.start,
      end_time: v.end,
      break_minutes: Number(v.brk),
      grace_minutes: Number(v.grace),
      is_active: v.active,
    };
    try {
      if (schedule) await workforceApi.patchSchedule(schedule.id, body);
      else await workforceApi.createSchedule(body);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["schedules"] });
      onOpenChange(false);
    } catch (e) {
      fromApi(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={schedule ? t("sched.edit") : t("sched.create")}>
      <div className="space-y-4">
        <Field label={t("sched.name")} required error={errors.name}>
          {(p) => (
            <Input {...p} value={v.name} maxLength={150} onChange={(e) => set("name", e.target.value)} />
          )}
        </Field>
        <Tabs
          fill
          label={t("sched.kind")}
          value={v.kind}
          onChange={(k) => set("kind", k)}
          items={[
            { value: "weekly", label: t("sched.kind.weekly") },
            { value: "cycle", label: t("sched.kind.cycle") },
          ]}
        />
        {v.kind === "weekly" ? (
          <fieldset>
            <legend className="mb-2 text-sm font-medium">{t("sched.weekdays")}</legend>
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAY_LABELS.map((label, i) => {
                const d = i + 1;
                const on = v.weekdays.includes(d);
                return (
                  <button
                    key={d}
                    type="button"
                    aria-pressed={on}
                    onClick={() =>
                      set("weekdays", on ? v.weekdays.filter((x) => x !== d) : [...v.weekdays, d])
                    }
                    className={cn(
                      "size-11 rounded-full text-sm font-medium transition",
                      on
                        ? "bg-primary text-primary-foreground"
                        : "bg-muted/70 text-muted-foreground hover:bg-muted",
                    )}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
            {errors.weekdays && <p className="mt-1 text-xs text-destructive">{errors.weekdays}</p>}
          </fieldset>
        ) : (
          <fieldset>
            <legend className="mb-1 text-sm font-medium">{t("sched.cycle")}</legend>
            <p className="mb-2 text-xs text-muted-foreground">{t("sched.cycle_hint")}</p>
            <div className="flex flex-wrap items-center gap-1.5">
              {v.cycle.map((on, i) => (
                <button
                  key={i}
                  type="button"
                  aria-pressed={on}
                  aria-label={t("sched.cycle_day", { n: i + 1 })}
                  onClick={() =>
                    set(
                      "cycle",
                      v.cycle.map((x, j) => (j === i ? !x : x)),
                    )
                  }
                  className={cn(
                    "size-11 rounded-full text-sm font-medium transition",
                    on ? "bg-primary text-primary-foreground" : "bg-muted/70 text-muted-foreground",
                  )}
                >
                  {on ? "✓" : "—"}
                </button>
              ))}
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("sched.cycle_remove")}
                disabled={v.cycle.length <= 1}
                onClick={() => set("cycle", v.cycle.slice(0, -1))}
              >
                <Minus className="size-4" aria-hidden />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("sched.cycle_add")}
                disabled={v.cycle.length >= 28}
                onClick={() => set("cycle", [...v.cycle, false])}
              >
                <Plus className="size-4" aria-hidden />
              </Button>
            </div>
            {errors.cycle_pattern && <p className="mt-1 text-xs text-destructive">{errors.cycle_pattern}</p>}
          </fieldset>
        )}
        <div className="grid grid-cols-2 gap-4">
          <Field label={t("sched.start")} required>
            {(p) => (
              <Input {...p} type="time" value={v.start} onChange={(e) => set("start", e.target.value)} />
            )}
          </Field>
          <Field
            label={t("sched.end")}
            required
            error={errors.end_time}
            hint={overnight ? t("sched.overnight") : undefined}
          >
            {(p) => <Input {...p} type="time" value={v.end} onChange={(e) => set("end", e.target.value)} />}
          </Field>
          <Field label={t("sched.break")} error={errors.break_minutes}>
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
          <Field label={t("sched.grace")} error={errors.grace_minutes}>
            {(p) => (
              <Input
                {...p}
                type="number"
                min={0}
                max={60}
                value={v.grace}
                onChange={(e) => set("grace", Number(e.target.value))}
              />
            )}
          </Field>
        </div>
        {schedule && (
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <Checkbox checked={v.active} onChange={(e) => set("active", e.target.checked)} />
            {t("wf.is_active")}
          </label>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button onClick={submit} loading={busy}>
            {schedule ? t("wf.save") : t("wf.create")}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

function describe(s: WorkSchedule) {
  if (s.kind === "weekly") return s.weekdays.map((d) => WEEKDAY_LABELS[d - 1]).join(", ");
  const work = s.cycle_pattern.filter(Boolean).length;
  return `${work}/${s.cycle_pattern.length - work}`;
}

function AssignDialog({
  open,
  onOpenChange,
  schedules,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  schedules: WorkSchedule[];
}) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const branches = useBranches();
  const [users, setUsers] = useState<UserShort[]>([]);
  const [scheduleId, setScheduleId] = useState("");
  const [branchId, setBranchId] = useState("");
  const [from, setFrom] = useState(todayInTz(tz));
  const [to, setTo] = useState("");
  const [anchor, setAnchor] = useState("");
  const [busy, setBusy] = useState(false);
  const { errors, setErrors, fromApi } = useFieldErrors();
  const active = schedules.filter((s) => s.is_active);
  const sid = scheduleId || active[0]?.id || "";
  const isCycle = active.find((s) => s.id === sid)?.kind === "cycle";
  const reset = () => {
    setUsers([]);
    setTo("");
    setAnchor("");
    setErrors({});
  };
  const submit = async () => {
    if (!users.length) return setErrors({ user_id: t("validation.required") });
    setBusy(true);
    setErrors({});
    let ok = 0;
    for (const u of users) {
      try {
        await workforceApi.assign({
          user_id: u.id,
          schedule_id: sid,
          branch_id: branchId || null,
          valid_from: from,
          valid_to: to || null,
          cycle_anchor: anchor || null,
        });
        ok++;
      } catch (e) {
        fromApi(e);
        break;
      }
    }
    setBusy(false);
    if (ok) {
      void qc.invalidateQueries({ queryKey: ["assignments"] });
      void qc.invalidateQueries({ queryKey: ["schedules"] });
    }
    if (ok === users.length) {
      toast.success(t("common.saved"));
      reset();
      onOpenChange(false);
    }
  };
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) reset();
        onOpenChange(o);
      }}
      title={t("sched.assign")}
    >
      <div className="space-y-4">
        <Field label={t("wf.employee")} required error={errors.user_id}>
          {(p) => (
            <UserPicker
              id={p.id}
              aria-invalid={p["aria-invalid"]}
              multiple
              value={users}
              onChange={setUsers}
            />
          )}
        </Field>
        <Field label={t("sched.edit")} required error={errors.schedule_id}>
          {(p) => (
            <Select {...p} value={sid} onChange={(e) => setScheduleId(e.target.value)}>
              {active.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("wf.branch")} error={errors.branch_id}>
          {(p) => (
            <Select {...p} value={branchId} onChange={(e) => setBranchId(e.target.value)}>
              <option value="">{t("wf.no_branch")}</option>
              {branches.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label={t("sched.valid_from")} required error={errors.valid_from}>
            {(p) => <Input {...p} type="date" value={from} onChange={(e) => setFrom(e.target.value)} />}
          </Field>
          <Field label={t("sched.valid_to")} error={errors.valid_to} hint={t("sched.open_ended")}>
            {(p) => (
              <Input {...p} type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
            )}
          </Field>
        </div>
        {isCycle && (
          <Field label={t("sched.anchor")} hint={t("sched.anchor_hint")} error={errors.cycle_anchor}>
            {(p) => <Input {...p} type="date" value={anchor} onChange={(e) => setAnchor(e.target.value)} />}
          </Field>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button onClick={submit} loading={busy} disabled={!sid}>
            {t("sched.assign")}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

function Assignments() {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const url = useUrlState<"department">();
  const [ending, setEnding] = useState<ScheduleAssignment | null>(null);
  const q = useQuery({
    queryKey: ["assignments", url.get("department")],
    queryFn: () =>
      workforceApi.assignments({ current: true, department: url.get("department") || undefined }),
  });
  const end = useMutation({
    mutationFn: (a: ScheduleAssignment) => workforceApi.endAssignment(a.id, todayInTz(tz)),
    onSuccess: () => {
      toast.success(t("common.saved"));
      setEnding(null);
      void qc.invalidateQueries({ queryKey: ["assignments"] });
      void qc.invalidateQueries({ queryKey: ["schedules"] });
    },
    onError: toastError,
  });
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">{t("sched.assignments")}</h2>
        <DepartmentFilter value={url.get("department")} onChange={(v) => url.set({ department: v })} />
      </div>
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState title={t("sched.no_assignments")} />
        </Card>
      )}
      {!!q.data?.length && (
        <Card>
          <TableWrap>
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr>
                  <th className={thCls}>{t("wf.employee")}</th>
                  <th className={thCls}>{t("sched.edit")}</th>
                  <th className={thCls}>{t("wf.branch")}</th>
                  <th className={thCls}>
                    {t("sched.valid_from")} — {t("sched.valid_to")}
                  </th>
                  <th className={thCls}>
                    <span className="sr-only">{t("sched.end_assignment")}</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {q.data.map((a) => (
                  <tr key={a.id}>
                    <td className={tdCls}>
                      <UserChip user={a.user} />
                    </td>
                    <td className={tdCls}>{a.schedule.name}</td>
                    <td className={tdCls}>{a.branch?.name ?? "—"}</td>
                    <td className={`${tdCls} whitespace-nowrap tabular-nums`}>
                      {formatPlainDate(a.valid_from)} —{" "}
                      {a.valid_to ? formatPlainDate(a.valid_to) : t("sched.open_ended")}
                    </td>
                    <td className={`${tdCls} text-right`}>
                      <Button variant="ghost" size="sm" onClick={() => setEnding(a)}>
                        {t("sched.end_assignment")}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </Card>
      )}
      <ConfirmDialog
        open={!!ending}
        onOpenChange={(o) => !o && setEnding(null)}
        title={t("sched.end_assignment")}
        description={t("sched.end_confirm")}
        loading={end.isPending}
        onConfirm={() => ending && end.mutate(ending)}
      />
    </section>
  );
}

export default function SchedulesPage() {
  useDocumentTitle(t("nav.schedules"));
  const [editing, setEditing] = useState<WorkSchedule | "new" | null>(null);
  const [assigning, setAssigning] = useState(false);
  usePageAction({ icon: Plus, label: t("sched.create"), onClick: () => setEditing("new") });
  const q = useQuery({ queryKey: ["schedules"], queryFn: () => workforceApi.schedules() });
  const schedules = q.data ?? [];
  return (
    <div className="space-y-6">
      <PageHeader
        title={t("nav.schedules")}
        actions={
          <div className="flex flex-wrap gap-2 max-md:hidden">
            <Button
              variant="outline"
              onClick={() => setAssigning(true)}
              disabled={!schedules.some((s) => s.is_active)}
            >
              <CalendarPlus className="size-4" aria-hidden />
              {t("sched.assign")}
            </Button>
            <Button onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden />
              {t("sched.create")}
            </Button>
          </div>
        }
      />
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState title={t("sched.empty")} />
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {schedules.map((s) => (
          <Card key={s.id} className="flex items-start justify-between gap-3 p-5">
            <div className="min-w-0 space-y-1.5">
              <p className="truncate text-lg font-semibold">{s.name}</p>
              <p className="text-sm text-muted-foreground">
                {t(`sched.kind.${s.kind}`)}: {describe(s)}
              </p>
              <p className="flex flex-wrap items-center gap-x-1.5 text-sm tabular-nums">
                {s.start_time}–{s.end_time}
                {s.overnight && (
                  <Moon className="size-3.5 text-muted-foreground" aria-label={t("sched.overnight")} />
                )}
                <span className="text-muted-foreground">
                  · {t("sched.break")}: {s.break_minutes}
                </span>
              </p>
              <p className="text-xs text-muted-foreground">
                {t("sched.assigned")}: {s.assignments_count ?? 0}
              </p>
              {!s.is_active && <Badge className="text-muted-foreground">{t("wf.inactive")}</Badge>}
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label={`${t("wf.edit")}: ${s.name}`}
              onClick={() => setEditing(s)}
            >
              <Pencil className="size-4" aria-hidden />
            </Button>
          </Card>
        ))}
      </div>
      <div className="md:hidden">
        <Button
          variant="outline"
          className="w-full"
          onClick={() => setAssigning(true)}
          disabled={!schedules.some((s) => s.is_active)}
        >
          <CalendarPlus className="size-4" aria-hidden />
          {t("sched.assign")}
        </Button>
      </div>
      <Assignments />
      <ScheduleDialog
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        schedule={editing && editing !== "new" ? editing : undefined}
      />
      <AssignDialog open={assigning} onOpenChange={setAssigning} schedules={schedules} />
    </div>
  );
}
