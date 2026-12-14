import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { isApiError } from "@/api/errors";
import { lessonsApi, type Assessment, type Grade } from "@/api/lessons";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/form";
import { EmptyState, ErrorState, PageLoader } from "@/components/ui/misc";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { t } from "@/i18n";

/** «85.000» -> «85»; балл и/или отметка. */
export function gradeText(score: string | null, mark: string) {
  const parts = [score === null ? "" : String(Number(score)), mark].filter(Boolean);
  return parts.join(" · ") || "—";
}

/** Выставление и исправление оценки. Исправление и любая оценка в опубликованной точке требуют причины. */
export function GradeDialog({
  assessment,
  student,
  grade,
  onClose,
}: {
  assessment: Assessment;
  student: { enrollment_id: string; full_name: string };
  grade: Grade | null;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [score, setScore] = useState(grade?.score == null ? "" : String(Number(grade.score)));
  const [mark, setMark] = useState(grade?.mark ?? "");
  const [comment, setComment] = useState(grade?.comment ?? "");
  const [reason, setReason] = useState("");
  const [errors, setErrors] = useState<{ score?: string; reason?: string }>({});
  const [busy, setBusy] = useState(false);
  const max = Number(assessment.max_score);
  const needsReason = !!grade || assessment.status === "published";

  const submit = async () => {
    const value = score.trim().replace(",", ".");
    const next: typeof errors = {};
    if (!value && !mark.trim()) next.score = t("grades.need_value");
    else if (value && !(Number(value) >= 0 && Number(value) <= max)) next.score = t("grades.out_of_range", { max });
    if (needsReason && !reason.trim()) next.reason = t("validation.required");
    setErrors(next);
    if (next.score || next.reason) return;
    setBusy(true);
    const refresh = () => void qc.invalidateQueries({ queryKey: ["grades", assessment.id] });
    try {
      await lessonsApi.putGrade(assessment.id, {
        enrollment_id: student.enrollment_id,
        score: value || null,
        mark: mark.trim(),
        comment: comment.trim(),
        ...(grade ? { lock_version: grade.lock_version } : {}),
        ...(reason.trim() ? { reason: reason.trim() } : {}),
      });
      toast.success(t("common.saved"));
      refresh();
      onClose();
    } catch (e) {
      // чужое изменение: закрываем, чтобы не затереть его старыми значениями
      if (isApiError(e) && e.code === "version_conflict") {
        refresh();
        onClose();
      }
      toastError(e);
      setBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t(grade ? "grades.correct" : "grades.set")} description={student.full_name}>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <div className="grid grid-cols-2 gap-3">
          <Field label={t("grades.score", { max })} error={errors.score}>
            {(p) => <Input {...p} inputMode="decimal" value={score} onChange={(e) => setScore(e.target.value)} />}
          </Field>
          <Field label={t("grades.mark")}>{(p) => <Input {...p} maxLength={8} value={mark} onChange={(e) => setMark(e.target.value)} />}</Field>
        </div>
        <Field label={t("grades.comment")}>{(p) => <Input {...p} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} />}</Field>
        {needsReason && (
          <Field label={t("grades.reason")} required error={errors.reason}>
            {(p) => <Input {...p} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}
          </Field>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={busy}>
            {t("common.save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function GradeHistoryDialog({ grade, onClose }: { grade: Grade; onClose: () => void }) {
  const tz = useOrgTz();
  const q = useQuery({ queryKey: ["grade-history", grade.id, grade.lock_version], queryFn: () => lessonsApi.gradeHistory(grade.id) });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t("grades.history")} description={grade.student.full_name}>
      {q.isLoading ? (
        <PageLoader />
      ) : q.isError ? (
        <ErrorState onRetry={() => q.refetch()} />
      ) : !q.data?.length ? (
        <EmptyState title={t("grades.history_empty")} />
      ) : (
        <ul className="divide-y divide-border/60 text-sm">
          {q.data.map((h, i) => {
            const before = gradeText(h.old_score, h.old_mark);
            return (
              <li key={h.id ?? i} className="py-3">
                <p className="font-medium">{before === "—" ? gradeText(h.new_score, h.new_mark) : `${before} → ${gradeText(h.new_score, h.new_mark)}`}</p>
                {h.reason && <p className="break-words">{h.reason}</p>}
                <p className="text-xs text-muted-foreground">{formatDateTime(h.created_at, tz)}</p>
              </li>
            );
          })}
        </ul>
      )}
    </Dialog>
  );
}
