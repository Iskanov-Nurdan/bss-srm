import type { Allocation, Invoice, InvoiceStatus, PaymentStatus } from "@/api/finance";
import { Badge } from "@/components/ui/misc";
import { useCanAnywhere } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const TONE: Record<InvoiceStatus | PaymentStatus, string> = {
  draft: "bg-muted text-muted-foreground",
  issued: "bg-info/15 text-info",
  partially_paid: "bg-warning/20 text-warning",
  paid: "bg-success/15 text-success",
  overdue: "bg-destructive/15 text-destructive",
  void: "bg-muted text-muted-foreground",
  pending: "bg-warning/20 text-warning",
  posted: "bg-success/15 text-success",
  cancelled: "bg-muted text-muted-foreground",
  reversed: "bg-destructive/15 text-destructive",
};

export function FinBadge(
  props: { kind: "invoice"; status: InvoiceStatus } | { kind: "payment"; status: PaymentStatus },
) {
  return (
    <Badge className={cn("whitespace-nowrap", TONE[props.status])}>
      {t(`fin.${props.kind}.status.${props.status}` as never)}
    </Badge>
  );
}

/** Деньги считаются в целых тыйынах, чтобы не терять копейки на float. */
export const toCents = (v: string) => Math.round(Number(v) * 100);
export const fromCents = (c: number) => (c / 100).toFixed(2);

/** Распределение суммы по открытым счетам: сначала самые ранние сроки. */
export function allocateOldest(amount: string, invoices: Invoice[], companyId: string): Allocation[] {
  let left = toCents(amount);
  const out: Allocation[] = [];
  const open = invoices
    .filter(
      (i) =>
        i.company_id === companyId &&
        i.direction === "outgoing" &&
        ["issued", "partially_paid", "overdue"].includes(i.status),
    )
    .sort((a, b) => a.due_on.localeCompare(b.due_on) || (a.number ?? "").localeCompare(b.number ?? ""));
  for (const i of open) {
    const part = Math.min(left, toCents(i.balance_due));
    if (part <= 0) continue;
    out.push({ invoice_id: i.id, amount: fromCents(part) });
    left -= part;
  }
  return out;
}

export function useFinCan() {
  const accounts = useCanAnywhere("finance.accounts.view");
  const create = useCanAnywhere("finance.payments.create");
  return {
    viewBalance: useCanAnywhere("education.student_payments.view"),
    schedule: useCanAnywhere("education.student_payments.create"),
    viewInvoices: useCanAnywhere("finance.invoices.view"),
    viewPayments: useCanAnywhere("finance.payments.view"),
    /** Для приёма нужно выбрать кассу или счёт, поэтому одного payments.create мало. */
    acceptPayment: create && accounts,
    updatePayment: useCanAnywhere("finance.payments.update"),
    postPayment: useCanAnywhere("finance.payments.approve"),
  };
}
