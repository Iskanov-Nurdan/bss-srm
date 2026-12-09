import { useEffect, useRef } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { tasksApi } from "@/api/endpoints";
import type { DeadlineBucket, TaskListItem } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, Spinner } from "@/components/ui/misc";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { OPEN_STATUSES, TasksTable } from "./common";
import { useUiStore } from "@/stores/ui";
import { useCan } from "@/lib/hooks";
import { t } from "@/i18n";

const BUCKETS: DeadlineBucket[] = ["overdue", "today", "week", "later", "none"];

export default function MyTasksPage() {
  useDocumentTitle(t("nav.my_tasks"));
  const url = useUrlState({ bucket: "" });
  const only = url.get("bucket") as DeadlineBucket | "";
  const canCreate = useCan("tasks.create");
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);

  const q = useInfiniteQuery({
    queryKey: ["tasks", "my", only],
    queryFn: ({ pageParam }) =>
      tasksApi.list({ scope: "my", status: OPEN_STATUSES, ordering: "deadline", deadline_bucket: only || undefined, page: pageParam, page_size: 25 }),
    initialPageParam: 1,
    getNextPageParam: (last, all) => (last.next ? all.length + 1 : undefined),
  });

  // infinite scroll
  const sentinel = useRef<HTMLDivElement>(null);
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = q;
  useEffect(() => {
    const el = sentinel.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting && hasNextPage && !isFetchingNextPage) void fetchNextPage();
    });
    io.observe(el);
    return () => io.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  const all: TaskListItem[] = q.data?.pages.flatMap((p) => p.results) ?? [];
  const total = q.data?.pages[0]?.count ?? 0;
  const groups = BUCKETS.map((b) => ({ bucket: b, items: all.filter((x) => x.deadline_bucket === b) })).filter((g) => g.items.length);

  return (
    <div>
      <PageHeader
        title={t("nav.my_tasks")}
        description={q.data ? t("task.open_count", { count: total }) : undefined}
        actions={
          <>
            {only && (
              <Button variant="outline" onClick={() => url.set({ bucket: "" })}>
                {t("task.show_all_groups")}
              </Button>
            )}
            {canCreate && <Button className="max-md:hidden!" onClick={() => setTaskDialog(true)}>{t("task.create")}</Button>}
          </>
        }
      />
      {q.isLoading && (
        <div className="space-y-3">
          <Skeleton className="h-8 w-40" />
          <Skeleton className="h-40" />
        </div>
      )}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data && all.length === 0 && (
        <Card>
          <EmptyState title={t("task.my_empty")} description={t("task.my_empty_hint")} />
        </Card>
      )}
      <div className="space-y-6">
        {groups.map((g) => (
          <section key={g.bucket} aria-labelledby={`g-${g.bucket}`}>
            <h2 id={`g-${g.bucket}`} className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <span className={g.bucket === "overdue" ? "text-destructive" : undefined}>{t(`bucket.${g.bucket}`)}</span>
              <span className="rounded-full bg-muted px-2 text-xs font-medium text-muted-foreground">{g.items.length}</span>
            </h2>
            <Card className="overflow-hidden">
              <TasksTable tasks={g.items} />
            </Card>
          </section>
        ))}
      </div>
      <div ref={sentinel} className="flex h-12 items-center justify-center">
        {isFetchingNextPage && <Spinner label={t("common.loading")} />}
        {hasNextPage && !isFetchingNextPage && (
          <Button variant="ghost" size="sm" onClick={() => void fetchNextPage()}>
            {t("common.load_more")}
          </Button>
        )}
      </div>
    </div>
  );
}
