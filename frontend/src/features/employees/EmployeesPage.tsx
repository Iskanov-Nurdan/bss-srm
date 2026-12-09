import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { usersApi } from "@/api/endpoints";
import { ROLE_CODES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { UserAvatar } from "@/components/UserAvatar";
import { useCan, useDebouncedValue, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { UserFormDialog } from "./UserFormDialog";
import { t } from "@/i18n";

const PAGE_SIZE = 25;
const DEFAULTS = { search: "", department: "", role: "", is_active: "true", page: "1" };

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

  const params = { search: urlSearch, department: url.get("department"), role: url.get("role"), is_active: url.get("is_active"), page, page_size: PAGE_SIZE };
  const q = useQuery({ queryKey: ["users", params], queryFn: () => usersApi.list(params), placeholderData: (p) => p });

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
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b p-3">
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
        </div>
        {q.isLoading && (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-11" />
            ))}
          </div>
        )}
        {q.isError && <ErrorState onRetry={() => q.refetch()} />}
        {q.data && q.data.results.length === 0 && <EmptyState title={t("emp.empty")} description={t("common.empty_filtered")} />}
        {q.data && q.data.results.length > 0 && (
          <>
            <TableWrap>
              <table className="w-full text-sm">
                <thead>
                  <tr>
                    <th className={thCls}>{t("emp.name")}</th>
                    <th className={thCls}>{t("emp.position")}</th>
                    <th className={thCls}>{t("task.department")}</th>
                    <th className={thCls}>{t("emp.role")}</th>
                    <th className={thCls}>{t("emp.manager")}</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.results.map((u) => (
                    <tr key={u.id} className="hover:bg-muted/40">
                      <td className={tdCls}>
                        <Link to={`/employees/employee/${u.id}`} className="flex items-center gap-3 hover:text-primary">
                          <UserAvatar name={u.full_name} src={u.avatar_url} size={32} />
                          <span className="min-w-0">
                            <span className="block font-medium">{u.full_name}</span>
                            <span className="block text-xs text-muted-foreground">{u.email}</span>
                          </span>
                          {!u.is_active && <Badge className="text-muted-foreground">{t("emp.blocked")}</Badge>}
                        </Link>
                      </td>
                      <td className={tdCls}>{u.position ?? "—"}</td>
                      <td className={tdCls}>{u.department?.name ?? "—"}</td>
                      <td className={tdCls}>{u.role.name}</td>
                      <td className={tdCls}>{u.manager?.full_name ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
            <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
          </>
        )}
      </Card>
      {canManage && <UserFormDialog open={creating} onOpenChange={setCreating} />}
    </div>
  );
}
