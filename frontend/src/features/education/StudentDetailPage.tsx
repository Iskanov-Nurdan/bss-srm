import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { educationApi, type EduEnrollment, type StudentStatus } from "@/api/education";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Select, Textarea } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageLoader, PageHeader } from "@/components/ui/misc";
import { formatDateTime, formatPlainDate } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { StudentPayments } from "@/features/finance/StudentPayments";
import { useFinCan } from "@/features/finance/common";
import { CloseEnrollmentDialog } from "./CloseEnrollmentDialog";
import { EduBadge, money, STUDENT_TRANSITIONS, useEduCan } from "./common";
import { EnrollDrawer } from "./EnrollDrawer";
import { t } from "@/i18n";

function StatusDialog({ id, current, open, onOpenChange }: { id: string; current: StudentStatus; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [to, setTo] = useState<StudentStatus | "">("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [allowed, setAllowed] = useState<StudentStatus[] | null>(null);
  const options = allowed ?? STUDENT_TRANSITIONS[current];
  const submit = async () => {
    if (!to) return;
    setBusy(true);
    try {
      await educationApi.transitionStudent(id, { status: to, reason: reason.trim() || undefined });
      toast.success(t("edu.student.status_changed"));
      void qc.invalidateQueries({ queryKey: ["student", id] });
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["groups"] });
      // отчисление и выпуск закрывают зачисления: места и составы групп меняются
      void qc.invalidateQueries({ queryKey: ["group"] });
      void qc.invalidateQueries({ queryKey: ["group-students"] });
      setTo("");
      setReason("");
      onOpenChange(false);
    } catch (e) {
      if (isApiError(e) && e.code === "invalid_transition" && Array.isArray(e.details.allowed)) {
        setAllowed(e.details.allowed as StudentStatus[]);
        setTo("");
      }
      toastError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("edu.student.change_status")}
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button loading={busy} disabled={!to} onClick={() => void submit()}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t("edu.student.new_status")} required>
          {(p) => (
            <Select {...p} value={to} onChange={(e) => setTo(e.target.value as StudentStatus)}>
              <option value="">—</option>
              {options.map((s) => (
                <option key={s} value={s}>
                  {t(`edu.student.status.${s}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("edu.student.reason")}>{(p) => <Textarea {...p} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
      </div>
    </Dialog>
  );
}

export default function StudentDetailPage() {
  const { id = "" } = useParams();
  const can = useEduCan();
  const canPayments = useFinCan().viewBalance;
  const q = useQuery({ queryKey: ["student", id], queryFn: () => educationApi.student(id) });
  useDocumentTitle(q.data?.full_name ?? t("nav.students"));
  const [enrolling, setEnrolling] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [closing, setClosing] = useState<EduEnrollment | null>(null);
  const canEnroll = can.enroll && !!q.data && ["applicant", "active"].includes(q.data.status);
  usePageAction(canEnroll ? { icon: UserPlus, label: t("edu.enroll"), onClick: () => setEnrolling(true) } : null);

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !q.data)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("edu.students.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );
  const s = q.data;
  const canChange = can.updateStudent && STUDENT_TRANSITIONS[s.status].length > 0;
  return (
    <div className="space-y-5">
      <Link to="/education/students" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("edu.back_students")}
      </Link>
      <PageHeader
        title={s.full_name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <EduBadge kind="student" status={s.status} />
            <span>{s.branch.name}</span>
          </span>
        }
        actions={
          <>
            {canChange && (
              <Button variant="outline" onClick={() => setStatusOpen(true)}>
                {t("edu.student.change_status")}
              </Button>
            )}
            {canEnroll && (
              <Button className="max-md:hidden!" onClick={() => setEnrolling(true)}>
                <UserPlus className="size-4" aria-hidden />
                {t("edu.enroll")}
              </Button>
            )}
          </>
        }
      />
      <Card className="p-5">
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.student.birth_date")}</dt>
            <dd>{formatPlainDate(s.birth_date)}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.student.phones")}</dt>
            <dd className="break-words">{s.phones.length ? s.phones.join(", ") : "—"}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.student.source")}</dt>
            <dd className="break-words">{s.source || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.student.note")}</dt>
            <dd className="break-words whitespace-pre-wrap">{s.note || "—"}</dd>
          </div>
        </dl>
      </Card>
      <Card>
        <h2 className="px-5 pt-5 text-lg font-semibold">{t("edu.student.enrollments")}</h2>
        {s.enrollments.length === 0 ? (
          <EmptyState title={t("edu.student.enrollments_empty")} />
        ) : (
          <ul className="divide-y divide-border/60">
            {s.enrollments.map((e) => (
              <li key={e.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="font-medium break-words">{e.group.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatPlainDate(e.start_date)} — {e.end_date ? formatPlainDate(e.end_date) : "…"}
                    {can.setPrice && ` · ${money(e.price)}`}
                  </p>
                </div>
                <EduBadge kind="enrollment" status={e.status} />
                {can.closeEnrollment && e.status === "active" && (
                  <Button variant="outline" size="sm" onClick={() => setClosing(e)}>
                    {t("edu.enrollment.close")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
      {canPayments && <StudentPayments studentId={s.id} enrollments={s.enrollments} />}
      <Card>
        <h2 className="px-5 pt-5 text-lg font-semibold">{t("edu.student.history")}</h2>
        {s.history.length === 0 ? (
          <EmptyState title={t("edu.student.history_empty")} />
        ) : (
          <ol className="space-y-3 p-5 text-sm">
            {s.history.map((h, i) => (
              <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="text-xs text-muted-foreground">{formatDateTime(h.created_at)}</span>
                {h.from_status && (
                  <>
                    <EduBadge kind="student" status={h.from_status} />
                    <span aria-hidden>→</span>
                  </>
                )}
                <EduBadge kind="student" status={h.to_status} />
                {h.reason && <span className="text-muted-foreground break-words">{h.reason}</span>}
              </li>
            ))}
          </ol>
        )}
      </Card>
      {canEnroll && <EnrollDrawer student={s} open={enrolling} onOpenChange={setEnrolling} />}
      {canChange && <StatusDialog id={s.id} current={s.status} open={statusOpen} onOpenChange={setStatusOpen} />}
      <CloseEnrollmentDialog enrollment={closing} onClose={() => setClosing(null)} />
    </div>
  );
}
