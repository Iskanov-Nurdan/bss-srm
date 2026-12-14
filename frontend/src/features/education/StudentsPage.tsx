import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { educationApi, STUDENT_STATUSES, type StudentListItem } from "@/api/education";
import { DataTable, type Column, type SortState } from "@/components/DataTable";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { PageHeader } from "@/components/ui/misc";
import { formatDate } from "@/lib/dates";
import { useDebouncedValue, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { EduBadge, useBranches, useEduCan } from "./common";
import { StudentCreateDrawer } from "./StudentCreateDrawer";
import { t } from "@/i18n";

const PAGE_SIZE = 25;
const DEFAULTS = { search: "", status: "", branch: "", page: "1", ordering: "" };

export default function StudentsPage() {
  useDocumentTitle(t("nav.students"));
  const url = useUrlState(DEFAULTS);
  const can = useEduCan();
  const branches = useBranches();
  const [creating, setCreating] = useState(false);
  usePageAction(can.createStudent ? { icon: Plus, label: t("edu.students.register"), onClick: () => setCreating(true) } : null);
  const [text, setText] = useState(url.get("search"));
  const debounced = useDebouncedValue(text, 300);
  const urlSearch = url.get("search");
  const setUrl = url.set;
  useEffect(() => {
    if (debounced !== urlSearch) setUrl({ search: debounced });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);
  const page = Number(url.get("page")) || 1;
  const ordering = url.get("ordering");
  const sort: SortState | null = ordering ? { id: ordering.replace(/^-/, ""), dir: ordering.startsWith("-") ? "desc" : "asc" } : null;
  const params = { search: urlSearch, status: url.get("status"), branch: url.get("branch"), ordering: ordering || undefined, page, page_size: PAGE_SIZE };
  const q = useQuery({ queryKey: ["students", params], queryFn: () => educationApi.students(params), placeholderData: (p) => p });

  const columns: Column<StudentListItem>[] = [
    {
      id: "name",
      header: t("edu.student.name"),
      sortable: true,
      primary: true,
      cell: (s) => (
        <Link to={`/education/students/student/${s.id}`} className="font-medium hover:text-primary hover:underline">
          {s.full_name}
        </Link>
      ),
    },
    { id: "phones", header: t("edu.student.phones"), cell: (s) => (s.phones.length ? s.phones.join(", ") : "—") },
    { id: "branch", header: t("edu.branch"), cell: (s) => s.branch.name },
    { id: "status", header: t("edu.status"), cell: (s) => <EduBadge kind="student" status={s.status} /> },
    { id: "created_at", header: t("edu.created"), sortable: true, cell: (s) => formatDate(s.created_at) },
  ];

  return (
    <div>
      <PageHeader
        title={t("nav.students")}
        actions={
          can.createStudent && (
            <Button className="max-md:hidden!" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t("edu.students.register")}
            </Button>
          )
        }
      />
      <DataTable
        label={t("nav.students")}
        rows={q.data?.results}
        getRowId={(s) => s.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("edu.students.empty")}
        emptyDescription={t("common.empty_filtered")}
        sort={sort}
        onSortChange={(next) => url.set({ ordering: next ? `${next.dir === "desc" ? "-" : ""}${next.id}` : "" })}
        toolbar={
          <>
            <Input type="search" aria-label={t("common.search")} placeholder={t("edu.students.search")} className="max-w-xs min-w-48 flex-1" value={text} onChange={(e) => setText(e.target.value)} />
            <Select aria-label={t("edu.branch")} className="w-auto" value={url.get("branch")} onChange={(e) => url.set({ branch: e.target.value })}>
              <option value="">{t("edu.all_branches")}</option>
              {branches.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </Select>
            <Select aria-label={t("edu.status")} className="w-auto" value={url.get("status")} onChange={(e) => url.set({ status: e.target.value })}>
              <option value="">{t("edu.all_statuses")}</option>
              {STUDENT_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`edu.student.status.${s}`)}
                </option>
              ))}
            </Select>
          </>
        }
        columns={columns}
        pagination={q.data ? { page, pageSize: PAGE_SIZE, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) } : undefined}
      />
      {can.createStudent && <StudentCreateDrawer open={creating} onOpenChange={setCreating} />}
    </div>
  );
}
