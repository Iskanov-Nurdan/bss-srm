import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import type { UserShort } from "@/api/types";
import { workforceApi, type Shift } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { UserPicker } from "@/components/UserPicker";
import { applyApiErrors, toastError } from "@/lib/form";
import { formatDateTime, todayInTz, useOrgTz } from "@/lib/dates";
import { useMe } from "@/lib/hooks";
import { t } from "@/i18n";
import { formatPlainDate } from "@/lib/dates";
import { shiftDays } from "./common";

export function shiftLabel(s: { date: string; start_at: string; end_at: string }, tz: string) {
  return `${formatPlainDate(s.date)}, ${formatDateTime(s.start_at, tz, "HH:mm")}–${formatDateTime(s.end_at, tz, "HH:mm")}`;
}

const otSchema = z.object({
  date: z.string().min(1, t("validation.required")),
  minutes: z.coerce.number().int().min(15, t("ot.minutes_hint")).max(720, t("ot.minutes_hint")),
  reason: z.string().trim().min(1, t("validation.required")).max(500),
});
type OtIn = z.input<typeof otSchema>;
type OtOut = z.output<typeof otSchema>;

export function OvertimeRequestDialog({
  open,
  onOpenChange,
  date,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  date?: string;
}) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const { register, handleSubmit, setError, formState } = useForm<OtIn, unknown, OtOut>({
    resolver: zodResolver(otSchema),
    values: { date: date ?? todayInTz(tz), minutes: 60, reason: "" },
  });
  const e = formState.errors;
  const submit = async (v: OtOut) => {
    try {
      await workforceApi.requestOvertime(v);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["overtime"] });
      onOpenChange(false);
    } catch (err) {
      applyApiErrors<OtIn>(err, setError);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("ot.create")}>
      <form onSubmit={handleSubmit(submit)} noValidate className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("wf.date")} required error={e.date?.message}>
            {(p) => <Input {...p} type="date" {...register("date")} />}
          </Field>
          <Field label={t("ot.minutes")} required error={e.minutes?.message} hint={t("ot.minutes_hint")}>
            {(p) => <Input {...p} type="number" min={15} max={720} step={15} {...register("minutes")} />}
          </Field>
        </div>
        <Field label={t("wf.reason")} required error={e.reason?.message}>
          {(p) => <Textarea {...p} maxLength={500} {...register("reason")} />}
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={formState.isSubmitting}>
            {t("wf.create")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

/** Предложить обмен: своя будущая смена ↔ коллега (и его смена или «отдать»). */
export function SwapCreateDialog({
  open,
  onOpenChange,
  shift,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  shift?: Shift;
}) {
  const me = useMe();
  const tz = useOrgTz();
  const qc = useQueryClient();
  const today = todayInTz(tz);
  const range = { start: today, end: shiftDays(today, 60) };
  const mine = useQuery({
    queryKey: ["shifts", { ...range, user: "me" }],
    queryFn: () => workforceApi.shifts({ ...range, user: "me" }),
    enabled: open,
  });
  const [myShift, setMyShift] = useState(shift?.id ?? "");
  const [target, setTarget] = useState<UserShort[]>([]);
  const [theirShift, setTheirShift] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const targetId = target[0]?.id;
  const theirs = useQuery({
    queryKey: ["shifts", { ...range, user: targetId }],
    queryFn: () => workforceApi.shifts({ ...range, user: targetId }),
    enabled: open && !!targetId,
  });
  const now = Date.now();
  const future = (list?: Shift[]) => (list ?? []).filter((s) => new Date(s.start_at).getTime() > now);
  const myList = future(mine.data);
  const selectedMine = myShift || shift?.id || myList[0]?.id || "";

  const reset = () => {
    setMyShift("");
    setTarget([]);
    setTheirShift("");
    setComment("");
  };
  const submit = async () => {
    if (!selectedMine || !targetId) return;
    setBusy(true);
    try {
      await workforceApi.createSwap({
        requester_shift_id: selectedMine,
        target_user_id: targetId,
        target_shift_id: theirShift || null,
        comment,
      });
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["swaps"] });
      reset();
      onOpenChange(false);
    } catch (err) {
      toastError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) reset();
        onOpenChange(o);
      }}
      title={t("swap.create")}
    >
      <div className="space-y-4">
        <Field label={t("swap.my_shift")} required>
          {(p) => (
            <Select
              {...p}
              value={selectedMine}
              onChange={(e) => setMyShift(e.target.value)}
              disabled={!myList.length}
            >
              {!myList.length && <option value="">{t("swap.no_my_shifts")}</option>}
              {myList.map((s) => (
                <option key={s.id} value={s.id}>
                  {shiftLabel(s, tz)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("swap.with")} required>
          {(p) => (
            <UserPicker
              id={p.id}
              value={target}
              onChange={(u) => {
                setTarget(u.slice(-1));
                setTheirShift("");
              }}
              department={me.department?.id}
              exclude={[me.id]}
            />
          )}
        </Field>
        {targetId && (
          <Field label={t("swap.their_shift")}>
            {(p) => (
              <Select {...p} value={theirShift} onChange={(e) => setTheirShift(e.target.value)}>
                <option value="">{t("swap.give_away")}</option>
                {future(theirs.data).map((s) => (
                  <option key={s.id} value={s.id}>
                    {shiftLabel(s, tz)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        <Field label={t("wf.comment")}>
          {(p) => (
            <Textarea {...p} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} />
          )}
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button onClick={submit} loading={busy} disabled={!selectedMine || !targetId}>
            {t("swap.create")}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

/** Решение руководителя с необязательным комментарием. */
export function DecisionDialog({
  open,
  onOpenChange,
  title,
  approve,
  onSubmit,
  loading,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  approve: boolean;
  onSubmit: (comment: string) => void;
  loading?: boolean;
}) {
  const [comment, setComment] = useState("");
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) setComment("");
        onOpenChange(o);
      }}
      title={title}
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button
            variant={approve ? "default" : "destructive"}
            loading={loading}
            onClick={() => onSubmit(comment)}
          >
            {approve ? t("wf.approve") : t("wf.reject")}
          </Button>
        </>
      }
    >
      <Field label={t("wf.comment")}>
        {(p) => (
          <Textarea {...p} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} />
        )}
      </Field>
    </Dialog>
  );
}
