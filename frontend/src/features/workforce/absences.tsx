/** Общие части модуля «Заявки и отсутствия» (контракт §16.10). */
import { useState, type ReactNode } from "react";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { differenceInCalendarDays, parseISO } from "date-fns";
import { toast } from "sonner";
import type { UserShort } from "@/api/types";
import {
  ABSENCE_KINDS,
  workforceApi,
  type AbsenceKind,
  type AbsenceRequest,
  type VacationBalance,
} from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Badge, Card, EmptyState, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { ReasonDialog } from "@/components/dialogs";
import { UserPicker } from "@/components/UserPicker";
import { UserChip } from "@/components/UserAvatar";
import { applyApiErrors, toastError } from "@/lib/form";
import { formatPlainDate, todayInTz, useOrgTz } from "@/lib/dates";
import { useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { RequestStatusBadge } from "./common";

const KIND_CLS: Record<AbsenceKind, string> = {
  vacation: "bg-primary-soft text-primary border-primary/30",
  sick: "bg-info/10 text-info border-info/30",
  day_off: "bg-muted text-foreground/80 border-border",
  unpaid: "bg-muted text-muted-foreground border-border",
  trip: "bg-success/10 text-foreground/80 border-success/25",
};

export function AbsenceKindBadge({ kind }: { kind: AbsenceKind }) {
  return <Badge className={KIND_CLS[kind]}>{t(`abs.kind.${kind}`)}</Badge>;
}

export function periodLabel(r: { start_date: string; end_date: string }) {
  return r.start_date === r.end_date
    ? formatPlainDate(r.start_date)
    : `${formatPlainDate(r.start_date)} – ${formatPlainDate(r.end_date)}`;
}

export function invalidateAbsences(qc: ReturnType<typeof useQueryClient>) {
  void qc.invalidateQueries({ queryKey: ["absences"] });
  void qc.invalidateQueries({ queryKey: ["vacation-balance"] });
  void qc.invalidateQueries({ queryKey: ["vacation-balances"] });
  void qc.invalidateQueries({ queryKey: ["timesheet"] });
}

// ---------------------------------------------------------------- заявка
const schema = z
  .object({
    kind: z.enum(ABSENCE_KINDS),
    start_date: z.string().min(1, t("validation.required")),
    end_date: z.string().min(1, t("validation.required")),
    comment: z.string().max(500),
  })
  .refine((v) => !v.start_date || !v.end_date || v.end_date >= v.start_date, {
    path: ["end_date"],
    message: t("abs.end_before_start"),
  });
type Values = z.infer<typeof schema>;

/** Заявка сотрудника за себя или оформление отсутствия руководителем (onBehalf). */
export function AbsenceDialog({
  open,
  onOpenChange,
  onBehalf,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onBehalf?: boolean;
}) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const today = todayInTz(tz);
  const [user, setUser] = useState<UserShort[]>([]);
  const [userError, setUserError] = useState<string>();
  const { register, handleSubmit, setError, formState, control, reset } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { kind: onBehalf ? "sick" : "vacation", start_date: today, end_date: today, comment: "" },
  });
  const [kind, start, end] = useWatch({ control, name: ["kind", "start_date", "end_date"] });
  const days =
    start && end && end >= start ? differenceInCalendarDays(parseISO(end), parseISO(start)) + 1 : 0;
  const e = formState.errors;
  const close = (o: boolean) => {
    if (!o) {
      reset();
      setUser([]);
      setUserError(undefined);
    }
    onOpenChange(o);
  };
  const submit = async (v: Values) => {
    if (onBehalf && !user[0]) {
      setUserError(t("validation.required"));
      return;
    }
    try {
      await workforceApi.createAbsence({ ...v, user_id: onBehalf ? user[0].id : undefined });
      toast.success(onBehalf ? t("common.saved") : t("abs.sent"));
      invalidateAbsences(qc);
      close(false);
    } catch (err) {
      applyApiErrors<Values>(err, setError);
    }
  };
  return (
    <Dialog
      open={open}
      onOpenChange={close}
      title={onBehalf ? t("abs.create_for") : t("abs.create")}
      description={onBehalf ? t("abs.create_for_hint") : undefined}
    >
      <form onSubmit={handleSubmit(submit)} noValidate className="space-y-4">
        {onBehalf && (
          <Field label={t("wf.employee")} required error={userError}>
            {(p) => (
              <UserPicker
                id={p.id}
                aria-invalid={p["aria-invalid"]}
                aria-describedby={p["aria-describedby"]}
                value={user}
                onChange={(u) => {
                  setUser(u.slice(-1));
                  setUserError(undefined);
                }}
              />
            )}
          </Field>
        )}
        <Field label={t("abs.kind")} required error={e.kind?.message} hint={t(`abs.kind_hint.${kind}`)}>
          {(p) => (
            <Select {...p} {...register("kind")}>
              {ABSENCE_KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`abs.kind.${k}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("abs.start")} required error={e.start_date?.message}>
            {(p) => <Input {...p} type="date" {...register("start_date")} />}
          </Field>
          <Field label={t("abs.end")} required error={e.end_date?.message}>
            {(p) => <Input {...p} type="date" min={start || undefined} {...register("end_date")} />}
          </Field>
        </div>
        {days > 0 && (
          <p className="rounded-2xl bg-muted/60 px-4 py-3 text-sm" aria-live="polite">
            {t("abs.calendar_days", { n: days })}
            {kind === "vacation" && (
              <span className="block text-xs text-muted-foreground">{t("abs.vacation_days_note")}</span>
            )}
          </p>
        )}
        <Field label={t("wf.comment")} error={e.comment?.message} hint={t("abs.comment_hint")}>
          {(p) => <Textarea {...p} maxLength={500} {...register("comment")} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => close(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={formState.isSubmitting}>
            {onBehalf ? t("abs.save") : t("abs.send")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

// ---------------------------------------------------------------- действия
export function AbsenceActions({ r }: { r: AbsenceRequest }) {
  const me = useMe();
  const qc = useQueryClient();
  const [dialog, setDialog] = useState<"approve" | "reject" | "cancel" | null>(null);
  const done = () => {
    toast.success(t("common.saved"));
    invalidateAbsences(qc);
    setDialog(null);
  };
  const decide = useMutation({
    mutationFn: (v: { approve: boolean; comment: string }) => workforceApi.decideAbsence(r.id, v),
    onSuccess: done,
    onError: toastError,
  });
  const cancel = useMutation({
    mutationFn: (comment: string) => workforceApi.cancelAbsence(r.id, { comment }),
    onSuccess: done,
    onError: toastError,
  });
  if (!r.can_cancel && !r.can_decide) return null;
  // руководитель, отменяющий чужую одобренную заявку, обязан указать причину
  const revoke = r.status === "approved" && r.user.id !== me.id;
  return (
    <div className="flex flex-wrap justify-end gap-2">
      {r.can_cancel && (
        <Button variant="ghost" size="sm" onClick={() => setDialog("cancel")}>
          {t("abs.cancel")}
        </Button>
      )}
      {r.can_decide && (
        <>
          <Button variant="outline" size="sm" onClick={() => setDialog("reject")}>
            {t("wf.reject")}
          </Button>
          <Button size="sm" onClick={() => setDialog("approve")}>
            {t("wf.approve")}
          </Button>
        </>
      )}
      <ReasonDialog
        open={dialog === "approve" || dialog === "reject"}
        onOpenChange={(o) => !o && setDialog(null)}
        title={t("abs.decide_title")}
        description={`${r.user.full_name}: ${t(`abs.kind.${r.kind}`).toLowerCase()}, ${periodLabel(r)}`}
        label={dialog === "reject" ? t("abs.reject_reason") : t("wf.comment")}
        required={dialog === "reject"}
        confirmLabel={dialog === "reject" ? t("wf.reject") : t("wf.approve")}
        loading={decide.isPending}
        onSubmit={(comment) => decide.mutate({ approve: dialog === "approve", comment })}
      />
      <ReasonDialog
        open={dialog === "cancel"}
        onOpenChange={(o) => !o && setDialog(null)}
        title={t("abs.cancel_title")}
        description={t("abs.cancel_confirm")}
        label={t("abs.cancel_reason")}
        required={revoke}
        confirmLabel={t("abs.cancel")}
        loading={cancel.isPending}
        onSubmit={(comment) => cancel.mutate(comment)}
      />
    </div>
  );
}

// ---------------------------------------------------------------- список
export function AbsenceList({
  items,
  showUser,
  emptyTitle,
  emptyHint,
}: {
  items: AbsenceRequest[];
  showUser?: boolean;
  emptyTitle: string;
  emptyHint?: string;
}) {
  if (!items.length)
    return (
      <Card>
        <EmptyState title={emptyTitle} description={emptyHint} />
      </Card>
    );
  return (
    <>
      <Card className="max-md:hidden">
        <TableWrap>
          <table className="w-full text-sm">
            <thead>
              <tr>
                {showUser && <th className={thCls}>{t("wf.employee")}</th>}
                <th className={thCls}>{t("abs.kind")}</th>
                <th className={thCls}>{t("abs.period")}</th>
                <th className={thCls}>{t("abs.days")}</th>
                <th className={thCls}>{t("wf.comment")}</th>
                <th className={thCls}>{t("wf.status")}</th>
                <th className={thCls}>
                  <span className="sr-only">{t("ot.decision")}</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {items.map((r) => (
                <tr key={r.id}>
                  {showUser && (
                    <td className={tdCls}>
                      <UserChip user={r.user} />
                    </td>
                  )}
                  <td className={tdCls}>
                    <AbsenceKindBadge kind={r.kind} />
                  </td>
                  <td className={`${tdCls} whitespace-nowrap tabular-nums`}>{periodLabel(r)}</td>
                  <td className={`${tdCls} tabular-nums`}>{r.days}</td>
                  <td className={`${tdCls} max-w-xs`}>
                    <Notes r={r} />
                  </td>
                  <td className={tdCls}>
                    <RequestStatusBadge status={r.status} />
                  </td>
                  <td className={tdCls}>
                    <AbsenceActions r={r} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      </Card>
      <ul className="space-y-3 md:hidden">
        {items.map((r) => (
          <li key={r.id}>
            <Card className="space-y-2 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <AbsenceKindBadge kind={r.kind} />
                <RequestStatusBadge status={r.status} />
              </div>
              <p className="font-medium tabular-nums">
                {periodLabel(r)} · {t("abs.days_n", { n: r.days })}
              </p>
              {showUser && <UserChip user={r.user} />}
              <Notes r={r} />
              <AbsenceActions r={r} />
            </Card>
          </li>
        ))}
      </ul>
    </>
  );
}

function Notes({ r }: { r: AbsenceRequest }) {
  if (!r.comment && !r.decision_comment && !r.created_by) return null;
  return (
    <div className="min-w-0 space-y-1 text-sm">
      {r.comment && <p className="line-clamp-2 break-words">{r.comment}</p>}
      {r.created_by && (
        <p className="text-xs text-muted-foreground">{t("abs.by", { name: r.created_by.full_name })}</p>
      )}
      {r.decision_comment && (
        <p className="text-xs break-words text-muted-foreground">
          {r.decided_by ? `${r.decided_by.full_name}: ` : ""}
          {r.decision_comment}
        </p>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- остаток
export function BalanceCard({
  b,
  className,
  actions,
}: {
  b: VacationBalance;
  className?: string;
  actions?: ReactNode;
}) {
  const used = Math.min(b.used_days, b.entitled_days);
  const pending = Math.min(b.pending_days, Math.max(0, b.entitled_days - used));
  const pct = (n: number) => (b.entitled_days ? (n / b.entitled_days) * 100 : 0);
  const items = [
    { label: t("abs.entitled"), value: b.entitled_days },
    { label: t("abs.used"), value: b.used_days },
    { label: t("abs.pending"), value: b.pending_days },
    { label: t("abs.remaining"), value: b.remaining_days, strong: true },
  ];
  return (
    <Card className={cn("space-y-4 p-5", className)}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <div className="min-w-0">
          <h2 className="font-semibold">{t("abs.balance_title", { year: b.year })}</h2>
          <p className="text-xs text-muted-foreground">{t("abs.balance_hint")}</p>
        </div>
        {actions}
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {items.map((x) => (
          <div key={x.label} className="min-w-0 rounded-2xl bg-muted/50 px-4 py-3">
            <dt className="truncate text-xs text-muted-foreground">{x.label}</dt>
            <dd
              className={cn(
                "text-2xl font-semibold tabular-nums",
                x.strong && (b.remaining_days > 0 ? "text-primary" : "text-destructive"),
              )}
            >
              {x.value}
            </dd>
          </div>
        ))}
      </dl>
      <div
        className="flex h-2 overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={`${t("abs.used")}: ${b.used_days}, ${t("abs.pending")}: ${b.pending_days}, ${t("abs.remaining")}: ${b.remaining_days}`}
      >
        <div className="bg-primary" style={{ width: `${pct(used)}%` }} />
        <div className="bg-warning" style={{ width: `${pct(pending)}%` }} />
      </div>
    </Card>
  );
}
