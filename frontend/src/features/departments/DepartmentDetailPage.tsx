import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FileText, ListChecks, PieChart } from "lucide-react";
import { departmentsApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageLoader } from "@/components/ui/misc";
import { UserAvatar, UserChip } from "@/components/UserAvatar";
import { useCan, useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

export default function DepartmentDetailPage() {
  const { id = "" } = useParams();
  const canReports = useCan("reports.view");
  const canUsers = useCan("users.view");
  const q = useQuery({ queryKey: ["departments", id], queryFn: () => departmentsApi.get(id) });
  useDocumentTitle(q.data?.name ?? t("nav.departments"));

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !q.data)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("dept.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );
  const d = q.data;
  return (
    <div className="space-y-5">
      <Link to="/departments" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("nav.departments")}
      </Link>
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{d.name}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("dept.head")}: {d.head ? d.head.full_name : t("dept.no_head")}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to={`/tasks/all?department=${d.id}`}>
            <Button variant="outline" size="sm">
              <ListChecks className="size-4" aria-hidden />
              {t("dept.tasks")}
            </Button>
          </Link>
          <Link to={`/documents?department=${d.id}`}>
            <Button variant="outline" size="sm">
              <FileText className="size-4" aria-hidden />
              {t("dept.documents")}
            </Button>
          </Link>
          {canReports && (
            <Link to={`/reports?tab=departments&department=${d.id}`}>
              <Button variant="outline" size="sm">
                <PieChart className="size-4" aria-hidden />
                {t("dept.report")}
              </Button>
            </Link>
          )}
        </div>
      </header>
      <div className="grid grid-cols-3 gap-3">
        {[
          [t("dept.employees"), d.employees_count],
          [t("dept.active_tasks"), d.active_tasks_count ?? "—"],
          [t("dept.overdue_tasks"), d.overdue_tasks_count ?? "—"],
        ].map(([label, v]) => (
          <Card key={String(label)} className="p-4">
            <p className="text-xs text-muted-foreground">{label}</p>
            <p className="text-2xl font-semibold tabular-nums">{v}</p>
          </Card>
        ))}
      </div>
      <Card className="p-5">
        <h2 className="mb-3 text-base font-semibold">{t("dept.members")}</h2>
        {d.members.length === 0 ? (
          <EmptyState title={t("dept.no_members")} />
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {d.members.map((m) => (
              <li key={m.id}>
                {canUsers ? (
                  <Link to={`/employees/employee/${m.id}`} className="flex items-center gap-3 rounded-control border p-3 hover:bg-muted/50">
                    <UserAvatar name={m.full_name} src={m.avatar_url} size={36} />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{m.full_name}</span>
                      <span className="block truncate text-xs text-muted-foreground">{m.position}</span>
                    </span>
                  </Link>
                ) : (
                  <div className="rounded-control border p-3">
                    <UserChip user={m} size={32} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
