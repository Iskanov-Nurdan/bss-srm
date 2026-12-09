import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Filter, Plus, X } from "lucide-react";
import { tasksApi } from "@/api/endpoints";
import { TASK_PRIORITIES, TASK_STATUSES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox, Input, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Tabs } from "@/components/ui/tabs";
import { UserIdPicker } from "@/components/UserPicker";
import { useCan, useDebouncedValue, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui";
import { TasksTable } from "./common";
import { t } from "@/i18n";

const PAGE_SIZE = 25;
const DEFAULTS = { scope: "", search: "", status: "", priority: "", department: "", assignee: "", overdue: "", is_request: "", deadline_after: "", deadline_before: "", ordering: "-created_at", page: "1" };

function Toggle({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn("rounded-full border px-3 py-1 text-xs font-medium transition", active ? "border-primary bg-primary-soft text-primary" : "hover:bg-muted")}
    >
      {children}
    </button>
  );
}

const csv = (s: string) => (s ? s.split(",") : []);

export default function TasksAllPage() {
  useDocumentTitle(t("nav.all_tasks"));
  const url = useUrlState(DEFAULTS);
  const departments = useVisibleDepartments();
  const canCreate = useCan("tasks.create");
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);
  const [showFilters, setShowFilters] = useState(false);
  const [searchText, setSearchText] = useState(url.get("search"));
  const debouncedSearch = useDebouncedValue(searchText, 300);
  const urlSearch = url.get("search");
  const setUrl = url.set;
  useEffect(() => {
    if (debouncedSearch !== urlSearch) setUrl({ search: debouncedSearch });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch]);

  const scope = url.get("scope");
  const status = csv(url.get("status"));
  const priority = csv(url.get("priority"));
  const page = Number(url.get("page")) || 1;
  const ordering = url.get("ordering");

  const params = {
    scope: scope || undefined,
    search: url.get("search"),
    status,
    priority,
    department: url.get("department"),
    assignee: url.get("assignee"),
    overdue: url.get("overdue") === "1" ? true : undefined,
    is_request: url.get("is_request") === "1" ? true : undefined,
    deadline_after: url.get("deadline_after"),
    deadline_before: url.get("deadline_before"),
    ordering,
    page,
    page_size: PAGE_SIZE,
  };
  const q = useQuery({ queryKey: ["tasks", params], queryFn: () => tasksApi.list(params), placeholderData: (p) => p });

  const toggle = (key: "status" | "priority", list: string[], v: string) => {
    const next = list.includes(v) ? list.filter((x) => x !== v) : [...list, v];
    url.set({ [key]: next.join(",") });
  };
  const activeCount = ["status", "priority", "department", "assignee", "overdue", "is_request", "deadline_after", "deadline_before"].filter((k) => url.get(k as keyof typeof DEFAULTS)).length;

  return (
    <div>
      <PageHeader
        title={t("nav.all_tasks")}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setTaskDialog(true)}>
              <Plus className="size-4" aria-hidden />
              {t("task.create")}
            </Button>
          )
        }
      />
      <Tabs
        label={t("task.scope")}
        value={(scope || "all") as "all" | "department"}
        onChange={(v) => url.set({ scope: v === "all" ? "" : v })}
        items={[
          { value: "all", label: t("task.scope_all") },
          { value: "department", label: t("task.scope_department") },
        ]}
        className="mb-4"
      />
      <Card>
        <div className="space-y-3 border-b p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="search"
              aria-label={t("common.search")}
              placeholder={t("task.search_placeholder")}
              className="max-w-sm min-w-48 flex-1"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
            <Select aria-label={t("common.sort")} className="w-auto" value={ordering} onChange={(e) => url.set({ ordering: e.target.value })}>
              <option value="-created_at">{t("task.sort.newest")}</option>
              <option value="deadline">{t("task.sort.deadline")}</option>
              <option value="-priority">{t("task.sort.priority")}</option>
              <option value="number">{t("task.sort.number")}</option>
              <option value="-updated_at">{t("task.sort.updated")}</option>
            </Select>
            <Button variant="outline" onClick={() => setShowFilters((v) => !v)} aria-expanded={showFilters}>
              <Filter className="size-4" aria-hidden />
              {t("common.filters")}
              {activeCount > 0 && <span className="rounded-full bg-primary px-1.5 text-xs text-primary-foreground">{activeCount}</span>}
            </Button>
            {activeCount > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => url.set({ status: "", priority: "", department: "", assignee: "", overdue: "", is_request: "", deadline_after: "", deadline_before: "" })}
              >
                <X className="size-4" aria-hidden />
                {t("common.reset")}
              </Button>
            )}
          </div>
          {showFilters && (
            <div className="grid gap-3 rounded-control bg-muted/40 p-3 md:grid-cols-2 xl:grid-cols-3">
              <fieldset>
                <legend className="mb-1.5 text-xs font-medium text-muted-foreground">{t("task.status")}</legend>
                <div className="flex flex-wrap gap-1.5">
                  {TASK_STATUSES.map((s) => (
                    <Toggle key={s} active={status.includes(s)} onClick={() => toggle("status", status, s)}>
                      {t(`status.${s}`)}
                    </Toggle>
                  ))}
                </div>
              </fieldset>
              <fieldset>
                <legend className="mb-1.5 text-xs font-medium text-muted-foreground">{t("task.priority")}</legend>
                <div className="flex flex-wrap gap-1.5">
                  {TASK_PRIORITIES.map((s) => (
                    <Toggle key={s} active={priority.includes(s)} onClick={() => toggle("priority", priority, s)}>
                      {t(`priority.${s}`)}
                    </Toggle>
                  ))}
                </div>
              </fieldset>
              <label className="block text-xs font-medium text-muted-foreground">
                {t("task.department")}
                <Select className="mt-1.5 text-foreground" value={url.get("department")} onChange={(e) => url.set({ department: e.target.value })}>
                  <option value="">{t("common.all")}</option>
                  {departments.data.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </Select>
              </label>
              <div className="text-xs font-medium text-muted-foreground">
                <label htmlFor="flt-assignee">{t("task.assignee")}</label>
                <div className="mt-1.5">
                  <UserIdPicker
                    id="flt-assignee"
                    value={url.get("assignee") ? [url.get("assignee")] : []}
                    onChange={(ids) => url.set({ assignee: ids[0] ?? "" })}
                  />
                </div>
              </div>
              <label className="block text-xs font-medium text-muted-foreground">
                {t("task.deadline_from")}
                <Input type="date" className="mt-1.5 text-foreground" value={url.get("deadline_after")} onChange={(e) => url.set({ deadline_after: e.target.value })} />
              </label>
              <label className="block text-xs font-medium text-muted-foreground">
                {t("task.deadline_to")}
                <Input type="date" className="mt-1.5 text-foreground" value={url.get("deadline_before")} onChange={(e) => url.set({ deadline_before: e.target.value })} />
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox checked={url.get("overdue") === "1"} onChange={(e) => url.set({ overdue: e.target.checked ? "1" : "" })} />
                {t("task.only_overdue")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox checked={url.get("is_request") === "1"} onChange={(e) => url.set({ is_request: e.target.checked ? "1" : "" })} />
                {t("task.only_requests")}
              </label>
            </div>
          )}
        </div>
        {q.isLoading && (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-11" />
            ))}
          </div>
        )}
        {q.isError && <ErrorState onRetry={() => q.refetch()} />}
        {q.data && q.data.results.length === 0 && (
          <EmptyState
            title={t("task.empty")}
            description={activeCount || url.get("search") ? t("common.empty_filtered") : undefined}
            action={canCreate && !activeCount ? <Button onClick={() => setTaskDialog(true)}>{t("task.create")}</Button> : undefined}
          />
        )}
        {q.data && q.data.results.length > 0 && (
          <>
            <div className={cn(q.isPlaceholderData && "opacity-60 transition")}>
              <TasksTable tasks={q.data.results} />
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
          </>
        )}
      </Card>
    </div>
  );
}
