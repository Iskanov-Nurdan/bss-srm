import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { financeApi, INVOICE_STATUSES, type Invoice } from "@/api/finance";
import { DataTable, type Column } from "@/components/DataTable";
import { Input, Select } from "@/components/ui/form";
import { PageHeader } from "@/components/ui/misc";
import { money } from "@/features/education/common";
import { formatPlainDate } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { FinBadge, useFinCan } from "./common";
import { t } from "@/i18n";

const DEFAULTS = { status: "", search: "", page: "1" };

export default function InvoicesPage() {
  useDocumentTitle(t("nav.invoices"));
  const url = useUrlState(DEFAULTS);
  const can = useFinCan();
  const [search, setSearch] = useState(url.get("search"));
  useEffect(() => {
    if (search.trim() === url.get("search")) return;
    const id = setTimeout(() => url.set({ search: search.trim() }), 300);
    return () => clearTimeout(id);
  }, [search, url]);
  const page = Number(url.get("page")) || 1;
  const params = {
    status: url.get("status"),
    search: url.get("search"),
    ordering: "due_on",
    page,
    page_size: 25,
  };
  const q = useQuery({
    queryKey: ["invoices", params],
    queryFn: () => financeApi.invoices(params),
    placeholderData: (p) => p,
  });

  const columns: Column<Invoice>[] = [
    {
      id: "party",
      header: t("fin.payer"),
      primary: true,
      cell: (i) => {
        const name = i.person_name ?? i.party_name ?? "—";
        return i.student_id && can.viewBalance ? (
          <Link
            to={`/finance/students/${i.student_id}`}
            className="font-medium hover:text-primary hover:underline"
          >
            {name}
          </Link>
        ) : (
          <span className="font-medium">{name}</span>
        );
      },
    },
    {
      id: "number",
      header: t("fin.number"),
      cell: (i) => <span className="whitespace-nowrap">{i.number ?? "—"}</span>,
    },
    {
      id: "due",
      header: t("fin.due_on"),
      cell: (i) => <span className="whitespace-nowrap">{formatPlainDate(i.due_on)}</span>,
    },
    {
      id: "total",
      header: t("fin.total"),
      cell: (i) => <span className="whitespace-nowrap">{money(i.total)}</span>,
    },
    {
      id: "rest",
      header: t("fin.balance_due"),
      cell: (i) => <span className="whitespace-nowrap">{money(i.balance_due)}</span>,
    },
    { id: "status", header: t("edu.status"), cell: (i) => <FinBadge kind="invoice" status={i.status} /> },
  ];

  return (
    <div>
      <PageHeader title={t("nav.invoices")} />
      <DataTable
        label={t("nav.invoices")}
        rows={q.data?.results}
        getRowId={(i) => i.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("fin.invoices_empty")}
        emptyDescription={t("common.empty_filtered")}
        toolbar={
          <>
            <Input
              aria-label={t("fin.search")}
              placeholder={t("fin.search")}
              className="w-full sm:w-64"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <Select
              aria-label={t("edu.status")}
              className="w-auto"
              value={url.get("status")}
              onChange={(e) => url.set({ status: e.target.value })}
            >
              <option value="">{t("edu.all_statuses")}</option>
              {INVOICE_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`fin.invoice.status.${s}`)}
                </option>
              ))}
            </Select>
          </>
        }
        columns={columns}
        pagination={
          q.data
            ? { page, pageSize: 25, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) }
            : undefined
        }
      />
    </div>
  );
}
