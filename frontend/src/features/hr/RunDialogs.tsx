import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { hrApi, type ChecklistKind, type ChecklistRun, type ChecklistRunPatch } from "@/api/hr";
import { isApiError, type ApiError } from "@/api/errors";
import type { UserShort } from "@/api/types";
import { UserIdPicker, UserPicker } from "@/components/UserPicker";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { todayInTz, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { t } from "@/i18n";
import { ActionError } from "./errors";

const fieldError = (error: ApiError | null, name: string) => {
  const v = error?.details[name];
  return Array.isArray(v) ? v.join(" ") : typeof v === "string" ? v : undefined;
};

function Actions({ onClose, loading, disabled, submit, destructive }: { onClose: () => void; loading: boolean; disabled?: boolean; submit: string; destructive?: boolean }) {
  return (
    <div className="flex flex-col-reverse gap-2 pb-3 sm:flex-row sm:justify-end">
      <Button variant="outline" onClick={onClose}>
        {t("common.cancel")}
      </Button>
      <Button type="submit" variant={destructive ? "destructive" : "default"} loading={loading} disabled={disabled}>
        {submit}
      </Button>
    </div>
  );
}

/** Запуск чек-листа. Монтируется только открытым: состояние формы сбрасывается при закрытии. */
export function StartRunDialog({ kind, canPickTemplate, onClose, onStarted }: { kind: ChecklistKind; canPickTemplate: boolean; onClose: () => void; onStarted: (run: ChecklistRun) => void }) {
  const today = todayInTz(useOrgTz());
  const off = kind === "offboarding";
  const [users, setUsers] = useState<UserShort[]>([]);
  const [handover, setHandover] = useState<UserShort[]>([]);
  const [date, setDate] = useState(off ? "" : today);
  const [templateId, setTemplateId] = useState("");
  const [note, setNote] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const templates = useQuery({
    queryKey: ["checklist-templates", kind],
    queryFn: () => hrApi.templates({ kind, page_size: 100 }),
    enabled: canPickTemplate,
  });
  const start = useMutation({
    mutationFn: () =>
      hrApi.startRun({
        kind,
        user_id: users[0].id,
        template_id: templateId || undefined,
        [off ? "ends_on" : "starts_on"]: date || undefined,
        handover_to_id: handover[0]?.id,
        note: note.trim() || undefined,
      }),
    onSuccess: (run) => {
      toast.success(t("hr.started"));
      onStarted(run);
    },
    onError: (e) => {
      if (!isApiError(e)) toastError(e);
    },
  });
  const error = isApiError(start.error) ? start.error : null;
  const runId = error?.code === "checklist_exists" ? error.details.run_id : undefined;
  const required = (missing: boolean) => (submitted && missing ? t("validation.required") : undefined);

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t(`hr.${kind}.start`)}>
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(true);
          if (!users.length || (off && !date)) return;
          start.mutate();
        }}
      >
        <Field label={t("hr.employee")} required error={required(!users.length) ?? fieldError(error, "user_id")}>
          {(p) => <UserPicker {...p} value={users} onChange={setUsers} />}
        </Field>
        <Field label={off ? t("hr.ends_on") : t("hr.starts_on")} required={off} error={required(off && !date) ?? fieldError(error, off ? "ends_on" : "starts_on")}>
          {(p) => <Input {...p} type="date" min={off ? today : undefined} value={date} onChange={(e) => setDate(e.target.value)} />}
        </Field>
        {off && (
          <Field label={t("hr.handover_to")} hint={t("hr.handover_hint")} error={fieldError(error, "handover_to_id")}>
            {(p) => <UserPicker {...p} value={handover} onChange={setHandover} exclude={users.map((u) => u.id)} />}
          </Field>
        )}
        {canPickTemplate && !!templates.data?.results.length && (
          <Field label={t("hr.template")} error={fieldError(error, "template_id")}>
            {(p) => (
              <Select {...p} value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
                <option value="">{t("hr.template_default")}</option>
                {templates.data.results
                  .filter((x) => x.is_active)
                  .map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.title}
                    </option>
                  ))}
              </Select>
            )}
          </Field>
        )}
        <Field label={t("hr.note")}>
          {(p) => <Textarea {...p} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
        {error && <ActionError error={error} />}
        {typeof runId === "string" && (
          <Link to={`/hr/${kind}/${runId}`} className="inline-flex min-h-11 items-center text-sm font-medium text-primary hover:underline">
            {t("hr.open_existing")}
          </Link>
        )}
        <Actions onClose={onClose} loading={start.isPending} submit={t(`hr.${kind}.start`)} />
      </form>
    </Dialog>
  );
}

export function EditRunDialog({ run, onClose, onSaved }: { run: ChecklistRun; onClose: () => void; onSaved: (run: ChecklistRun) => void }) {
  const today = todayInTz(useOrgTz());
  const off = run.kind === "offboarding";
  const locked = !!run.access_revoked_at;
  const [endsOn, setEndsOn] = useState(run.ends_on ?? "");
  const [handover, setHandover] = useState<string[]>(run.handover_to_id ? [run.handover_to_id] : []);
  const [note, setNote] = useState(run.note ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body: ChecklistRunPatch = { note: note.trim() };
      if (off) {
        if (!locked && endsOn !== run.ends_on) body.ends_on = endsOn;
        body.handover_to_id = handover[0] ?? null;
      }
      return hrApi.patchRun(run.id, body);
    },
    onSuccess: (saved) => {
      toast.success(t("common.saved"));
      onSaved(saved);
    },
    onError: (e) => {
      if (!isApiError(e)) toastError(e);
    },
  });
  const error = isApiError(save.error) ? save.error : null;

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t("hr.edit_title")} description={run.user_name}>
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        {off && (
          <>
            <Field label={t("hr.ends_on")} error={fieldError(error, "ends_on")}>
              {(p) => <Input {...p} type="date" min={today} disabled={locked} value={endsOn} onChange={(e) => setEndsOn(e.target.value)} />}
            </Field>
            <Field label={t("hr.handover_to")} hint={t("hr.handover_hint")} error={fieldError(error, "handover_to_id")}>
              {(p) => <UserIdPicker {...p} value={handover} onChange={setHandover} exclude={[run.user_id]} />}
            </Field>
          </>
        )}
        <Field label={t("hr.note")}>
          {(p) => <Textarea {...p} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
        {error && <ActionError error={error} />}
        <Actions onClose={onClose} loading={save.isPending} submit={t("common.save")} />
      </form>
    </Dialog>
  );
}

/** Подтверждение действия над чек-листом. `check` — обязательная галочка для необратимых действий. */
export function RunActionDialog({
  title,
  text,
  confirm,
  check,
  noteLabel,
  destructive,
  action,
  onClose,
  onDone,
}: {
  title: string;
  text: string;
  confirm: string;
  check?: string;
  noteLabel?: string;
  destructive?: boolean;
  action: (note: string) => Promise<ChecklistRun>;
  onClose: () => void;
  onDone: (run: ChecklistRun) => void;
}) {
  const [agreed, setAgreed] = useState(false);
  const [note, setNote] = useState("");
  const run = useMutation({
    mutationFn: () => action(note.trim()),
    onSuccess: onDone,
    onError: (e) => {
      if (!isApiError(e)) toastError(e);
    },
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={title} description={text}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!check || agreed) run.mutate();
        }}
      >
        {noteLabel && (
          <Field label={noteLabel}>
            {(p) => <Textarea {...p} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />}
          </Field>
        )}
        {check && (
          <label className="flex min-h-11 items-start gap-3 text-sm [overflow-wrap:anywhere]">
            <Checkbox className="mt-0.5 shrink-0" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
            <span className="min-w-0">{check}</span>
          </label>
        )}
        {isApiError(run.error) && <ActionError error={run.error} />}
        <Actions onClose={onClose} loading={run.isPending} disabled={!!check && !agreed} destructive={destructive} submit={confirm} />
      </form>
    </Dialog>
  );
}
