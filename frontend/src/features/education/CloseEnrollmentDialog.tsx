import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { educationApi, type EduEnrollment } from "@/api/education";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { toastError } from "@/lib/form";
import { t } from "@/i18n";

/** Закрытие зачисления: завершил обучение (completed) или отчислен из группы (dropped). */
export function CloseEnrollmentDialog({ enrollment, onClose }: { enrollment: EduEnrollment | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState<"completed" | "dropped" | null>(null);
  const run = async (status: "completed" | "dropped") => {
    if (!enrollment) return;
    setBusy(status);
    try {
      await educationApi.closeEnrollment(enrollment.id, status);
      toast.success(t("edu.enrollment.closed"));
      void qc.invalidateQueries({ queryKey: ["student", enrollment.student.id] });
      void qc.invalidateQueries({ queryKey: ["groups"] });
      void qc.invalidateQueries({ queryKey: ["group", enrollment.group.id] });
      void qc.invalidateQueries({ queryKey: ["group-students"] });
      onClose();
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(null);
    }
  };
  return (
    <Dialog
      open={!!enrollment}
      onOpenChange={(o) => !o && onClose()}
      title={t("edu.enrollment.close")}
      description={enrollment ? `${enrollment.student.full_name} · ${enrollment.group.name}` : undefined}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button variant="destructive" loading={busy === "dropped"} disabled={!!busy} onClick={() => void run("dropped")}>
            {t("edu.enrollment.close_drop")}
          </Button>
          <Button loading={busy === "completed"} disabled={!!busy} onClick={() => void run("completed")}>
            {t("edu.enrollment.close_complete")}
          </Button>
        </>
      }
    >
      <span />
    </Dialog>
  );
}
