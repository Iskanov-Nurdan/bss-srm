import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { hrApi, type ChecklistKind, type RunStatus } from "@/api/hr";
import { usePageAction } from "@/app/pageAction";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Tabs } from "@/components/ui/tabs";
import { formatPlainDate } from "@/lib/dates";
import { useCan, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { RunBadges, runPath } from "./common";
import { StartRunDialog } from "./RunDialogs";

const PAGE_SIZE = 25;
const FILTERS = ["active", "done", "cancelled", "all"] as const;
type Filter = (typeof FILTERS)[number];
const DEFAULTS = { status: "active", page: "1" };

export function RunsPage({ kind }: { kind: ChecklistKind }) {
  const canCreate = useCan(`hr.${kind}.create`);
  const canUpdate = useCan(`hr.${kind}.update`);
  const own = kind === "onboarding" && !canCreate && !canUpdate;
  const title = t(own ? "hr.onboarding.own_title" : `hr.${kind}.title`);
  useDocumentTitle(title);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const url = useUrlState(DEFAULTS);
  const filter: Filter = FILTERS.includes(url.get("status") as Filter) ? (url.get("status") as Filter) : "active";
  const page = Math.max(1, Number(url.get("page")) || 1);
  const [creating, setCreating] = useState(false);
  const status: RunStatus | undefined = filter === "all" ? undefined : filter;
  const q = useQuery({
    queryKey: ["checklist-runs", kind, filter, page],
    queryFn: () => hrApi.runs({ kind, status, page, page_size: PAGE_SIZE }),
  });
  usePageAction(canCreate ? { icon: Plus, label: t(`hr.${kind}.start`), onClick: () => setCreating(true) } : null);

  return (
    <div className="space-y-4">
      <PageHeader
        title={title}
        description={t(own ? "hr.onboarding.own_description" : `hr.${kind}.description`)}
        actions={
          canCreate && (
            <Button className="max-md:hidden" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t(`hr.${kind}.start`)}
            </Button>
          )
        }
      />
      <Tabs
        label={title}
        items={FILTERS.map((f) => ({ value: f, label: t(`hr.status.${f}`) }))}
        value={filter}
        onChange={(v) => url.set({ status: v, page: "1" })}
      />
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data &&
        (q.data.results.length === 0 ? (
          <Card>
            <EmptyState title={t(`hr.${kind}.empty`)} />
          </Card>
        ) : (
          <ul className="grid gap-3 xl:grid-cols-2">
            {q.data.results.map((run) => (
              <li key={run.id} className="min-w-0">
                <Card className="h-full space-y-2 p-4">
                  <RunBadges run={run} />
                  <Link to={runPath(run)} className="flex min-h-11 items-center font-medium text-primary [overflow-wrap:anywhere] hover:underline">
                    {run.user_name}
                  </Link>
                  <p className="text-sm text-muted-foreground">
                    {kind === "offboarding" ? t("hr.ends_on") : t("hr.starts_on")}:{" "}
                    <span className="tabular-nums">{formatPlainDate(kind === "offboarding" ? run.ends_on : run.starts_on)}</span>
                  </p>
                  <p className="text-sm text-muted-foreground tabular-nums">{t("hr.progress", run.progress)}</p>
                </Card>
              </li>
            ))}
          </ul>
        ))}
      {q.data && q.data.count > PAGE_SIZE && (
        <Card>
          <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
        </Card>
      )}
      {creating && (
        <StartRunDialog
          kind={kind}
          canPickTemplate={canCreate}
          onClose={() => setCreating(false)}
          onStarted={(run) => {
            setCreating(false);
            qc.setQueryData(["checklist-run", run.id], run);
            void qc.invalidateQueries({ queryKey: ["checklist-runs"] });
            navigate(runPath(run));
          }}
        />
      )}
    </div>
  );
}

export function OffboardingPage() {
  return <RunsPage key="offboarding" kind="offboarding" />;
}

export function OnboardingPage() {
  return <RunsPage key="onboarding" kind="onboarding" />;
}
