import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { addDays, format } from "date-fns";
import { toast } from "sonner";
import { calendarApi } from "@/api/endpoints";
import { useIdempotencyKey } from "@/api/idempotency";
import { EVENT_TYPES, type EventDetail, type EventVisibility } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Skeleton } from "@/components/ui/misc";
import { ConfirmDialog } from "@/components/dialogs";
import { UserIdPicker } from "@/components/UserPicker";
import { fromInputDateTime, toInputDateTime, useOrgTz } from "@/lib/dates";
import { applyApiErrors, toastError } from "@/lib/form";
import { useCan, useMe, useVisibleDepartments } from "@/lib/hooks";
import { t } from "@/i18n";

const schema = z
  .object({
    title: z.string().trim().min(1, t("validation.required")).max(255),
    description: z.string().max(5000),
    event_type: z.enum(EVENT_TYPES),
    all_day: z.boolean(),
    start: z.string().min(1, t("validation.required")),
    end: z.string().min(1, t("validation.required")),
    location: z.string().max(255),
    visibility: z.enum(["participants", "department", "organization"]),
    department_id: z.string(),
    participant_ids: z.array(z.string()),
    remind: z.string(),
  })
  .superRefine((v, ctx) => {
    if (v.start && v.end && v.end < v.start) ctx.addIssue({ code: "custom", path: ["end"], message: t("cal.err_end") });
    if (v.visibility === "department" && !v.department_id) ctx.addIssue({ code: "custom", path: ["department_id"], message: t("validation.required") });
  });
type Values = z.infer<typeof schema>;

export interface EventDraft {
  start: string; // datetime-local или date
  end: string;
  all_day: boolean;
}

/** Для all_day: UI хранит включительную дату окончания, API ждёт эксклюзивную. */
function plusDay(d: string, n: number): string {
  const [y, m, day] = d.split("-").map(Number);
  return format(addDays(new Date(y, m - 1, day), n), "yyyy-MM-dd");
}

function Form({ event, draft, onClose }: { event?: EventDetail; draft?: EventDraft; onClose: () => void }) {
  const me = useMe();
  const tz = useOrgTz();
  const qc = useQueryClient();
  const idem = useIdempotencyKey();
  const departments = useVisibleDepartments();
  const canOrg = useCan("calendar.org_events");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const readOnly = !!event && !event.can_edit;

  const initial: Values = event
    ? {
        title: event.title,
        description: event.description,
        event_type: event.event_type,
        all_day: event.all_day,
        start: event.all_day ? event.start_at.slice(0, 10) : toInputDateTime(event.start_at, tz),
        end: event.all_day ? plusDay(event.end_at.slice(0, 10), -1) : toInputDateTime(event.end_at, tz),
        location: event.location ?? "",
        visibility: event.visibility,
        department_id: event.department?.id ?? "",
        participant_ids: event.participants.map((p) => p.id),
        remind: event.remind_minutes_before == null ? "" : String(event.remind_minutes_before),
      }
    : {
        title: "",
        description: "",
        event_type: "meeting",
        all_day: draft?.all_day ?? false,
        start: draft?.start ?? "",
        end: draft?.end ?? "",
        location: "",
        visibility: "participants",
        department_id: me.department?.id ?? "",
        participant_ids: [],
        remind: "30",
      };

  const {
    register,
    control,
    handleSubmit,
    setError,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: initial });
  const allDay = watch("all_day");
  const visibility = watch("visibility");

  const onSubmit = async (v: Values) => {
    const body = {
      title: v.title.trim(),
      description: v.description,
      event_type: v.event_type,
      all_day: v.all_day,
      start_at: v.all_day ? v.start : (fromInputDateTime(v.start, tz) as string),
      end_at: v.all_day ? plusDay(v.end, 1) : (fromInputDateTime(v.end, tz) as string),
      location: v.location.trim() || null,
      department_id: v.visibility === "department" ? v.department_id : v.department_id || null,
      visibility: v.visibility as EventVisibility,
      participant_ids: v.participant_ids,
      remind_minutes_before: v.remind === "" ? null : Number(v.remind),
    };
    try {
      if (event) await calendarApi.patch(event.id, body);
      else {
        await calendarApi.create(body, idem.get());
        idem.rotate();
      }
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["calendar"] });
      onClose();
    } catch (e) {
      applyApiErrors<Values>(e, (name, err) => setError(name === ("start_at" as string) ? "start" : name === ("end_at" as string) ? "end" : name, err));
    }
  };

  const remove = async () => {
    if (!event) return;
    try {
      await calendarApi.remove(event.id);
      toast.success(t("cal.deleted"));
      void qc.invalidateQueries({ queryKey: ["calendar"] });
      onClose();
    } catch (e) {
      toastError(e);
    }
  };

  const inputType = allDay ? "date" : "datetime-local";

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      <fieldset disabled={readOnly} className="space-y-4">
        <Field label={t("task.title")} required error={errors.title?.message}>
          {(p) => <Input {...p} {...register("title")} />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("cal.type")} error={errors.event_type?.message}>
            {(p) => (
              <Select {...p} {...register("event_type")}>
                {EVENT_TYPES.map((x) => (
                  <option key={x} value={x}>
                    {t(`cal.type.${x}`)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="flex items-end pb-2">
            <label className="flex items-center gap-2 text-sm">
              <Checkbox
                {...register("all_day", {
                  onChange: (e) => {
                    const on = e.target.checked;
                    const s = watch("start");
                    const en = watch("end");
                    setValue("start", on ? s.slice(0, 10) : s ? `${s.slice(0, 10)}T09:00` : "");
                    setValue("end", on ? en.slice(0, 10) : en ? `${en.slice(0, 10)}T10:00` : "");
                  },
                })}
              />
              {t("cal.all_day")}
            </label>
          </div>
          <Field label={t("cal.start")} required error={errors.start?.message} hint={allDay ? undefined : t("task.deadline_tz", { tz })}>
            {(p) => <Input {...p} type={inputType} {...register("start")} />}
          </Field>
          <Field label={allDay ? t("cal.end_inclusive") : t("cal.end")} required error={errors.end?.message}>
            {(p) => <Input {...p} type={inputType} {...register("end")} />}
          </Field>
        </div>
        <Field label={t("cal.location")} error={errors.location?.message}>
          {(p) => <Input {...p} {...register("location")} />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("cal.visibility")} error={errors.visibility?.message}>
            {(p) => (
              <Select {...p} {...register("visibility")}>
                <option value="participants">{t("cal.vis.participants")}</option>
                <option value="department">{t("cal.vis.department")}</option>
                {(canOrg || event?.visibility === "organization") && <option value="organization">{t("cal.vis.organization")}</option>}
              </Select>
            )}
          </Field>
          {visibility === "department" && (
            <Field label={t("task.department")} required error={errors.department_id?.message}>
              {(p) => (
                <Select {...p} {...register("department_id")}>
                  <option value="">{t("common.choose")}</option>
                  {departments.data.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
        </div>
        <Field label={t("cal.participants")} error={Array.isArray(errors.participant_ids) ? undefined : errors.participant_ids?.message}>
          {(p) => (
            <Controller control={control} name="participant_ids" render={({ field }) => <UserIdPicker id={p.id} multiple value={field.value} onChange={field.onChange} known={event?.participants} disabled={readOnly} />} />
          )}
        </Field>
        <Field label={t("cal.remind")} error={errors.remind?.message}>
          {(p) => (
            <Select {...p} {...register("remind")}>
              <option value="">{t("cal.no_remind")}</option>
              {[5, 15, 30, 60, 1440].map((m) => (
                <option key={m} value={m}>
                  {m === 1440 ? t("cal.remind_day") : t("cal.remind_min", { n: m })}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("task.description")} error={errors.description?.message}>
          {(p) => <Textarea {...p} {...register("description")} />}
        </Field>
      </fieldset>
      {event && <p className="text-xs text-muted-foreground">{t("cal.organizer", { name: event.organizer.full_name })}</p>}
      <div className="flex flex-wrap justify-between gap-2 pt-1">
        <div>
          {event?.can_edit && (
            <Button variant="ghost" className="text-destructive" onClick={() => setConfirmDelete(true)}>
              {t("common.delete")}
            </Button>
          )}
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={onClose}>
            {readOnly ? t("common.close") : t("common.cancel")}
          </Button>
          {!readOnly && (
            <Button type="submit" loading={isSubmitting}>
              {t("common.save")}
            </Button>
          )}
        </div>
      </div>
      <ConfirmDialog open={confirmDelete} onOpenChange={setConfirmDelete} title={t("cal.delete_title")} destructive confirmLabel={t("common.delete")} onConfirm={() => void remove()} />
    </form>
  );
}

export function EventDialog({
  open,
  onOpenChange,
  eventId,
  draft,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  eventId?: string | null;
  draft?: EventDraft;
}) {
  const q = useQuery({ queryKey: ["calendar", "event", eventId], queryFn: () => calendarApi.get(eventId!), enabled: open && !!eventId });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={eventId ? t("cal.event") : t("cal.create")} className="max-w-xl">
      {eventId && q.isLoading && <Skeleton className="h-40" />}
      {open && eventId && q.data && <Form key={q.data.id + q.data.created_at} event={q.data} onClose={() => onOpenChange(false)} />}
      {open && !eventId && <Form draft={draft} onClose={() => onOpenChange(false)} />}
    </Dialog>
  );
}
