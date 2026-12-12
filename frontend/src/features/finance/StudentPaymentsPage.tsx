import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { financeApi } from "@/api/finance";
import { PageHeader } from "@/components/ui/misc";
import { useDocumentTitle } from "@/lib/hooks";
import { StudentPayments } from "./StudentPayments";
import { t } from "@/i18n";

/** Оплаты студента для бухгалтерии: доступ к карточке студента не требуется. */
export default function StudentPaymentsPage() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["student", id, "balance"], queryFn: () => financeApi.balance(id) });
  const name = q.data?.invoices.find((i) => i.person_name)?.person_name ?? t("fin.student_payments");
  useDocumentTitle(name);
  return (
    <div className="space-y-5">
      <Link
        to="/finance/invoices"
        className="inline-flex min-h-11 items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        {t("fin.back_invoices")}
      </Link>
      <PageHeader title={name} />
      <StudentPayments studentId={id} />
    </div>
  );
}
