import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { educationApi, GROUP_STATUSES, type EduGroup } from "@/api/education";
import { DataTable, type Column } from "@/components/DataTable";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { PageHeader } from "@/components/ui/misc";
import { formatPlainDate } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { EduBadge, useBranches, useEduCan } from "./common";
import { GroupFormDrawer } from "./GroupFormDrawer";
import { t } from "@/i18n";

const DEFAULTS = { status: "", branch: "", course: "", page: "1" };

export default function GroupsPage() {
  useDocumentTitle(t("nav.groups"));
  const url = useUrlState(DEFAULTS);
  const can = useEduCan();
  const branches = useBranches();
  const courses = useQuery({ queryKey: ["courses", "all"], queryFn: () => educationApi.courses({ page_size: 100 }), staleTime: 60_000 });
  const [creating, setCreating] = useState(false);
  usePageAction(can.manageGroups ? { icon: Plus, label: t("edu.groups.create"), onClick: () => setCreating(true) } : null);
  const page = Number(url.get("page")) || 1;
  const params = { status: url.get("status"), branch: url.get("branch"), course: url.get("course"), page, page_size: 25 };
  const q = useQuery({ queryKey: ["groups", params], queryFn: () => educationApi.groups(params), placeholderData: (p) => p });

  const columns: Column<EduGroup>[] = [
    {
      id: "name",
      header: t("edu.group.name"),
      primary: true,
      cell: (g) => (
        <Link to={`/education/groups/group/${g.id}`} className="font-medium hover:text-primary hover:underline">
          {g.name}
        </Link>
      ),
    },
    { id: "course", header: t("edu.group.course"), cell: (g) => g.course.name },
    { id: "branch", header: t("edu.branch"), cell: (g) => g.branch.name },
    { id: "places", header: t("edu.group.places"), cell: (g) => `${g.taken} / ${g.capacity}` },
    { id: "start", header: t("edu.group.start"), cell: (g) => formatPlainDate(g.start_date) },
    { id: "status", header: t("edu.status"), cell: (g) => <EduBadge kind="group" status={g.status} /> },
  ];

  return (
    <div>
      <PageHeader
        title={t("nav.groups")}
        actions={
          can.manageGroups && (
            <Button className="max-md:hidden!" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t("edu.groups.create")}
            </Button>
          )
        }
      />
      <DataTable
        label={t("nav.groups")}
        rows={q.data?.results}
        getRowId={(g) => g.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("edu.groups.empty")}
        emptyDescription={t("common.empty_filtered")}
        toolbar={
          <>
            <Select aria-label={t("edu.group.course")} className="w-auto" value={url.get("course")} onChange={(e) => url.set({ course: e.target.value })}>
              <option value="">{t("edu.groups.all_courses")}</option>
              {courses.data?.results.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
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
              {GROUP_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`edu.group.status.${s}`)}
                </option>
              ))}
            </Select>
          </>
        }
        columns={columns}
        pagination={q.data ? { page, pageSize: 25, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) } : undefined}
      />
      {can.manageGroups && <GroupFormDrawer group={null} open={creating} onOpenChange={setCreating} />}
    </div>
  );
}
