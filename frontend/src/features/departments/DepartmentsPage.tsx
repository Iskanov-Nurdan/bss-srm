import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Pencil, Plus, Users } from "lucide-react";
import { departmentsApi } from "@/api/endpoints";
import type { Department } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { UserChip } from "@/components/UserAvatar";
import { useCan, useDocumentTitle } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { DepartmentFormDialog } from "./DepartmentFormDialog";
import { t } from "@/i18n";

export default function DepartmentsPage() {
  useDocumentTitle(t("nav.departments"));
  const canManage = useCan("departments.manage");
  const [editing, setEditing] = useState<Department | "new" | null>(null);
  usePageAction(canManage ? { icon: Plus, label: t("dept.create"), onClick: () => setEditing("new") } : null);
  const q = useQuery({ queryKey: ["departments"], queryFn: () => departmentsApi.list() });

  return (
    <div>
      <PageHeader
        title={t("nav.departments")}
        actions={
          canManage && (
            <Button className="max-md:hidden!" onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden />
              {t("dept.create")}
            </Button>
          )
        }
      />
      {q.isLoading && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      )}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data && q.data.length === 0 && (
        <Card>
          <EmptyState title={t("dept.empty")} />
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {q.data?.map((d) => (
          <Card key={d.id} className="flex flex-col gap-4 p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <Link to={`/departments/department/${d.id}`} className="text-lg font-semibold hover:text-primary hover:underline">
                  {d.name}
                </Link>
                <p className="font-mono text-xs text-muted-foreground">{d.code}</p>
              </div>
              <div className="flex items-center gap-1">
                {!d.is_active && <Badge className="text-muted-foreground">{t("dept.inactive")}</Badge>}
                {canManage && (
                  <Button variant="ghost" size="icon" aria-label={t("dept.edit_named", { name: d.name })} onClick={() => setEditing(d)}>
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                )}
              </div>
            </div>
            <div className="text-sm">
              <p className="mb-1 text-xs text-muted-foreground">{t("dept.head")}</p>
              {d.head ? <UserChip user={d.head} size={26} /> : <span className="text-muted-foreground">{t("dept.no_head")}</span>}
            </div>
            <dl className="mt-auto grid grid-cols-3 gap-2 border-t pt-4 text-center">
              <div>
                <dt className="flex items-center justify-center gap-1 text-xs text-muted-foreground">
                  <Users className="size-3" aria-hidden />
                  {t("dept.employees")}
                </dt>
                <dd className="text-lg font-semibold tabular-nums">{d.employees_count}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">{t("dept.active_tasks")}</dt>
                <dd className="text-lg font-semibold tabular-nums">{d.active_tasks_count ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">{t("dept.overdue_tasks")}</dt>
                <dd className={`text-lg font-semibold tabular-nums ${d.overdue_tasks_count ? "text-destructive" : ""}`}>{d.overdue_tasks_count ?? "—"}</dd>
              </div>
            </dl>
          </Card>
        ))}
      </div>
      <DepartmentFormDialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)} department={editing && editing !== "new" ? editing : undefined} />
    </div>
  );
}
