import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { usersApi } from "@/api/endpoints";
import { ROLE_CODES, type UserListItem } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Badge, PageHeader } from "@/components/ui/misc";
import { DataTable, type Column, type SortState } from "@/components/DataTable";
import { UserAvatar } from "@/components/UserAvatar";
import { useCan, useDebouncedValue, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { UserFormDialog } from "./UserFormDialog";
import { t } from "@/i18n";

const PAGE_SIZE = 25;
const DEFAULTS = { search: "", department: "", role: "", is_active: "true", page: "1", ordering: "" };

export default function EmployeesPage() {
  useDocumentTitle(t("nav.employees"));
  const url = useUrlState(DEFAULTS);
  const canManage = useCan("users.manage");
  const departments = useVisibleDepartments();
  const [creating, setCreating] = useState(false);
  usePageAction(canManage ? { icon: Plus, label: t("emp.create"), onClick: () => setCreating(true) } : null);
  const [text, setText] = useState(url.get("search"));
  const debounced = useDebouncedValue(text, 300);
  const urlSearch = url.get("search");
  const setUrl = url.set;
  useEffect(() => {
    if (debounced !== urlSearch) setUrl({ search: debounced });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);
  const page = Number(url.get("page")) || 1;

  const params = { ordering: url.get("ordering") || undefined, search: urlSearch, department: url.get("department"), role: url.get("role"), is_active: url.get("is_active"), page, page_size: PAGE_SIZE };
  const q = useQuery({ queryKey: ["users", params], queryFn: () => usersApi.list(params), placeholderData: (p) => p });

  const ordering = url.get("ordering");
  const sort: SortState | null = ordering ? { id: ordering.replace(/^-/, ""), dir: ordering.startsWith("-") ? "desc" : "asc" } : null;
  const columns: Column<UserListItem>[] = [
    {
      id: "last_name",
      header: t("emp.name"),
      sortable: true,
      primary: true,
      cell: (u) => (
        <Link to={`/employees/employee/${u.id}`} className="flex items-center gap-3 hover:text-primary">
          <UserAvatar name={u.full_name} src={u.avatar_url} size={32} />
          <span className="min-w-0">
            <span className="block font-medium">{u.full_name}</span>
            <span className="block text-xs break-all text-muted-foreground">{u.email}</span>
          </span>
          {!u.is_active && <Badge className="text-muted-foreground">{t("emp.blocked")}</Badge>}
        </Link>
      ),
    },
    { id: "position", header: t("emp.position"), cell: (u) => u.position ?? "—" },
    { id: "department", header: t("task.department"), sortable: true, cell: (u) => u.department?.name ?? "—" },
    { id: "role", header: t("emp.role"), cell: (u) => u.role.name },
    { id: "manager", header: t("emp.manager"), cell: (u) => u.manager?.full_name ?? "—" },
  ];

  return (
    <div>
      <PageHeader
        title={t("nav.employees")}
        actions={
          canManage && (
            <Button className="max-md:hidden!" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t("emp.create")}
            </Button>
          )
        }
      />
      <DataTable
        label={t("nav.employees")}
        rows={q.data?.results}
        getRowId={(u) => u.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("emp.empty")}
        emptyDescription={t("common.empty_filtered")}
        sort={sort}
        onSortChange={(next) => url.set({ ordering: next ? `${next.dir === "desc" ? "-" : ""}${next.id}` : "" })}
        toolbar={
          <>
        <Input type="search" aria-label={t("common.search")} placeholder={t("emp.search_placeholder")} className="max-w-xs min-w-48 flex-1" value={text} onChange={(e) => setText(e.target.value)} />
        <Select aria-label={t("task.department")} className="w-auto" value={url.get("department")} onChange={(e) => url.set({ department: e.target.value })}>
          <option value="">{t("task.all_departments")}</option>
          {departments.data.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
        <Select aria-label={t("emp.role")} className="w-auto" value={url.get("role")} onChange={(e) => url.set({ role: e.target.value })}>
          <option value="">{t("emp.all_roles")}</option>
          {ROLE_CODES.map((r) => (
            <option key={r} value={r}>
              {t(`role.${r}`)}
            </option>
          ))}
        </Select>
        <Select aria-label={t("emp.activity")} className="w-auto" value={url.get("is_active")} onChange={(e) => url.set({ is_active: e.target.value })}>
          <option value="true">{t("emp.active_only")}</option>
          <option value="false">{t("emp.inactive_only")}</option>
          <option value="all">{t("common.all")}</option>
        </Select>
          </>
        }
        columns={columns}
        pagination={q.data ? { page, pageSize: PAGE_SIZE, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) } : undefined}
      />
      {canManage && <UserFormDialog open={creating} onOpenChange={setCreating} />}
    </div>
  );
}
