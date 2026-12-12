import { useState } from "react";
import { toast } from "sonner";
import type { EduEnrollment } from "@/api/education";
import { financeApi } from "@/api/finance";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/form";
import { toastError } from "@/lib/form";
import { t } from "@/i18n";

/** График оплат по зачислению: цена делится на части с ежемесячными сроками. */
export function ScheduleDialog({
  enrollment,
  onClose,
  onDone,
}: {
  enrollment: EduEnrollment | null;
  onClose: () => void;
  onDone: () => void;
}) {
  const [installments, setInstallments] = useState("1");
  const [firstDue, setFirstDue] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!enrollment || busy) return;
    if (!firstDue) return setError(t("validation.required"));
    setBusy(true);
    try {
      await financeApi.chargeSchedule(enrollment.id, {
        installments: Number(installments),
        first_due_on: firstDue,
      });
      toast.success(t("fin.schedule.done"));
      onDone();
      onClose();
    } catch (e) {
      const field = isApiError(e) && e.code === "validation_error" ? e.details.first_due_on : undefined;
      if (Array.isArray(field)) setError(field.join(" "));
      toastError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog
      open={!!enrollment}
      onOpenChange={(o) => !o && onClose()}
      title={t("fin.schedule.title")}
      description={enrollment?.group.name}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button loading={busy} onClick={() => void submit()}>
            {t("fin.schedule.submit")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t("fin.schedule.installments")} required>
          {(p) => (
            <Select {...p} value={installments} onChange={(e) => setInstallments(e.target.value)}>
              {Array.from({ length: 12 }, (_, i) => (
                <option key={i} value={i + 1}>
                  {i + 1}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("fin.schedule.first_due")} required error={error}>
          {(p) => (
            <Input
              {...p}
              type="date"
              value={firstDue}
              onChange={(e) => {
                setFirstDue(e.target.value);
                setError(undefined);
              }}
            />
          )}
        </Field>
      </div>
    </Dialog>
  );
}
