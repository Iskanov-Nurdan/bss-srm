import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Wallet } from "lucide-react";
import { toast } from "sonner";
import type { EduEnrollment } from "@/api/education";
import { financeApi, type Payment } from "@/api/finance";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageLoader } from "@/components/ui/misc";
import { formatDateTime, formatPlainDate } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { money } from "@/features/education/common";
import { allocateOldest, FinBadge, toCents, useFinCan } from "./common";
import { PaymentDrawer } from "./PaymentDrawer";
import { ScheduleDialog } from "./ScheduleDialog";
import { t } from "@/i18n";

/** Оплаты студента: баланс, счета, платежи. Используется в карточке студента и в «Финансах». */
export function StudentPayments({
  studentId,
  enrollments = [],
}: {
  studentId: string;
  enrollments?: EduEnrollment[];
}) {
  const qc = useQueryClient();
  const can = useFinCan();
  const [paying, setPaying] = useState(false);
  const [scheduling, setScheduling] = useState<EduEnrollment | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const q = useQuery({
    queryKey: ["student", studentId, "balance"],
    queryFn: () => financeApi.balance(studentId),
  });
  const invoices = q.data?.invoices ?? [];
  const debtor =
    invoices.find((i) => i.person_id && toCents(i.balance_due) > 0) ?? invoices.find((i) => i.person_id);
  const payer = debtor?.person_id ?? null;
  const payments = useQuery({
    queryKey: ["student", studentId, "payments", payer],
    queryFn: () => financeApi.payments({ payer, direction: "incoming", page_size: 100 }),
    enabled: can.viewPayments && !!payer,
  });
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["student", studentId] });
    void qc.invalidateQueries({ queryKey: ["invoices"] });
  };
  const run = async (id: string, fn: () => Promise<unknown>, done: string) => {
    if (busy) return;
    setBusy(id);
    try {
      await fn();
      toast.success(done);
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(null);
      refresh();
    }
  };

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !q.data)
    return (
      <Card>
        <ErrorState
          message={isApiError(q.error) && q.error.status === 404 ? t("edu.students.not_found") : undefined}
          onRetry={() => q.refetch()}
        />
      </Card>
    );
  const b = q.data;
  const open = enrollments.filter((e) => e.status === "active" && toCents(e.price) > 0);
  const companyDebt = invoices
    .filter((i) => i.company_id === debtor?.company_id)
    .reduce((sum, i) => sum + toCents(i.balance_due), 0);
  const totals = [
    { label: t("fin.charged"), value: b.charged },
    { label: t("fin.paid"), value: b.paid },
    { label: t("fin.debt"), value: b.debt },
    { label: t("fin.overdue"), value: b.overdue_debt, danger: toCents(b.overdue_debt) > 0 },
  ];
  const postOrAllocate = (p: Payment) => {
    const items = allocateOldest(p.status === "pending" ? p.amount : p.unallocated, invoices, p.company_id);
    return p.status === "pending"
      ? financeApi.postPayment(p.id, items)
      : financeApi.allocatePayment(p.id, items);
  };

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 pt-5">
        <h2 className="text-lg font-semibold">{t("fin.student_payments")}</h2>
        {can.acceptPayment && payer && (
          <Button onClick={() => setPaying(true)}>
            <Wallet className="size-4" aria-hidden />
            {t("fin.pay.submit")}
          </Button>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-4 p-5 text-sm lg:grid-cols-4">
        {totals.map((x) => (
          <div key={x.label} className="min-w-0">
            <dt className="text-xs text-muted-foreground">{x.label}</dt>
            <dd
              className={
                x.danger ? "font-semibold break-words text-destructive" : "font-semibold break-words"
              }
            >
              {money(x.value)}
            </dd>
          </div>
        ))}
      </dl>
      {can.schedule && open.length > 0 && (
        <div className="flex flex-wrap gap-2 px-5 pb-4">
          {open.map((e) => (
            <Button key={e.id} variant="outline" className="max-w-full" onClick={() => setScheduling(e)}>
              <span className="truncate">{t("fin.schedule.for", { group: e.group.name })}</span>
            </Button>
          ))}
        </div>
      )}
      <h3 className="px-5 text-sm font-semibold">{t("fin.invoices")}</h3>
      {invoices.length === 0 ? (
        <EmptyState title={t("fin.invoices_empty")} />
      ) : (
        <ul className="divide-y divide-border/60">
          {invoices.map((i) => (
            <li key={i.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 text-sm">
              <div className="min-w-0 flex-1 basis-40">
                <p className="font-medium break-words">{i.number}</p>
                <p className="text-xs text-muted-foreground">
                  {t("fin.due", { date: formatPlainDate(i.due_on) })} ·{" "}
                  {t("fin.paid_of", { paid: money(i.paid_total), total: money(i.total) })}
                </p>
              </div>
              <FinBadge kind="invoice" status={i.status} />
              {can.viewInvoices && (
                <Button
                  variant="outline"
                  size="sm"
                  loading={busy === i.id}
                  aria-label={t("fin.invoice_pdf", { number: i.number ?? "" })}
                  onClick={() => {
                    setBusy(i.id);
                    financeApi
                      .downloadInvoice(i.id)
                      .catch(toastError)
                      .finally(() => setBusy(null));
                  }}
                >
                  <Download className="size-4" aria-hidden />
                  PDF
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {can.viewPayments && payer && (
        <>
          <h3 className="px-5 pt-4 text-sm font-semibold">{t("fin.payments")}</h3>
          {payments.isError ? (
            <ErrorState onRetry={() => payments.refetch()} />
          ) : payments.data?.results.length === 0 ? (
            <EmptyState title={t("fin.payments_empty")} />
          ) : (
            <ul className="divide-y divide-border/60 pb-2">
              {payments.data?.results.map((p) => {
                const rest = p.status === "posted" && toCents(p.unallocated) > 0;
                const canAllocate = rest && allocateOldest(p.unallocated, invoices, p.company_id).length > 0;
                return (
                  <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 text-sm">
                    <div className="min-w-0 flex-1 basis-40">
                      <p className="font-medium break-words">
                        {money(p.amount)} · {t(`fin.method.${p.method}`)}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {p.number} · {formatDateTime(p.paid_at)}
                        {rest && ` · ${t("fin.unallocated", { amount: money(p.unallocated) })}`}
                      </p>
                    </div>
                    <FinBadge kind="payment" status={p.status} />
                    {p.status === "pending" && can.updatePayment && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={!!busy}
                        onClick={() =>
                          void run(p.id, () => financeApi.cancelPayment(p.id), t("fin.pay.cancelled"))
                        }
                      >
                        {t("fin.pay.cancel")}
                      </Button>
                    )}
                    {p.status === "pending" && can.postPayment && (
                      <Button
                        size="sm"
                        loading={busy === p.id}
                        disabled={!!busy}
                        onClick={() => void run(p.id, () => postOrAllocate(p), t("fin.pay.posted"))}
                      >
                        {t("fin.pay.post")}
                      </Button>
                    )}
                    {canAllocate && can.updatePayment && (
                      <Button
                        size="sm"
                        loading={busy === p.id}
                        disabled={!!busy}
                        onClick={() => void run(p.id, () => postOrAllocate(p), t("fin.pay.allocated"))}
                      >
                        {t("fin.pay.allocate")}
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
      {can.acceptPayment && payer && debtor && paying && (
        <PaymentDrawer
          payerId={payer}
          companyId={debtor.company_id}
          invoices={invoices}
          defaultAmount={companyDebt > 0 ? (companyDebt / 100).toFixed(2) : ""}
          open={paying}
          onOpenChange={setPaying}
          onDone={refresh}
        />
      )}
      <ScheduleDialog
        key={scheduling?.id ?? "none"}
        enrollment={scheduling}
        onClose={() => setScheduling(null)}
        onDone={refresh}
      />
    </Card>
  );
}
