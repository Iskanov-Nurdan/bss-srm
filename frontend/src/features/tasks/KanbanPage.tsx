import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { GripVertical, MoreHorizontal, Repeat } from "lucide-react";
import { toast } from "sonner";
import { tasksApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import type { TaskBoard, TaskBoardItem, TaskListItem, TaskStatus, TransitionOption } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { DropdownContent, DropdownItem, DropdownMenu, DropdownTrigger } from "@/components/ui/dropdown";
import { EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { DeadlineIndicator, PriorityBadge } from "@/components/badges";
import { UserAvatar } from "@/components/UserAvatar";
import { toastError } from "@/lib/form";
import { useDebouncedValue, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { needsDialog, taskNumber, TransitionDialog } from "./common";
import { canDropTo, findTransition, moveCard } from "./kanban-utils";
import { t } from "@/i18n";

const PAGE = 50;

type Card = TaskBoardItem | TaskListItem;
const hasTransitions = (c: Card): c is TaskBoardItem => "allowed_transitions" in c && Array.isArray(c.allowed_transitions);

function KanbanCard({
  card,
  onDragStart,
  onDragEnd,
  onAction,
}: {
  card: Card;
  onDragStart: (c: TaskBoardItem) => void;
  onDragEnd: () => void;
  onAction: (c: TaskBoardItem, o: TransitionOption) => void;
}) {
  const draggable = hasTransitions(card) && card.allowed_transitions.length > 0;
  return (
    <div
      draggable={draggable}
      onDragStart={(e) => {
        if (!hasTransitions(card)) return;
        e.dataTransfer?.setData("text/plain", card.id);
        if (e.dataTransfer) e.dataTransfer.effectAllowed = "move";
        onDragStart(card);
      }}
      onDragEnd={onDragEnd}
      data-testid={`card-${card.id}`}
      className={cn("lift group rounded-2xl border border-border/40 bg-card p-3.5 shadow-soft", draggable && "cursor-grab active:cursor-grabbing")}
    >
      <div className="flex items-start gap-1.5">
        {draggable && <GripVertical className="mt-0.5 size-4 shrink-0 text-muted-foreground/60" aria-hidden />}
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground">
            <span className="font-mono">{taskNumber(card.number)}</span>
            <PriorityBadge priority={card.priority} />
            {card.is_request && <Repeat className="size-3 text-info" aria-label={t("task.request")} />}
          </div>
          <Link to={`/tasks/task/${card.id}`} className="block text-[15px] leading-snug font-medium hover:text-primary">
            {card.title}
          </Link>
          <div className="mt-3 flex items-center justify-between gap-2">
            <DeadlineIndicator deadline={card.deadline} isOverdue={card.is_overdue} status={card.status} className="text-xs" />
            {card.assignee && <UserAvatar name={card.assignee.full_name} src={card.assignee.avatar_url} size={26} className="ring-2 ring-card" />}
          </div>
        </div>
        {hasTransitions(card) && card.allowed_transitions.length > 0 && (
          <DropdownMenu>
            <DropdownTrigger asChild>
              <button className="rounded-full p-1.5 max-md:p-3.5 text-muted-foreground transition hover:bg-primary-soft hover:text-primary" aria-label={t("kanban.actions", { title: card.title })}>
                <MoreHorizontal className="size-4" aria-hidden />
              </button>
            </DropdownTrigger>
            <DropdownContent>
              {card.allowed_transitions.map((o) => (
                <DropdownItem key={o.action} onSelect={() => onAction(card, o)}>
                  {t(`action.${o.action}`)}
                  <span className="ml-auto text-xs text-muted-foreground">→ {t(`status.${o.to_status}`)}</span>
                </DropdownItem>
              ))}
            </DropdownContent>
          </DropdownMenu>
        )}
      </div>
    </div>
  );
}

export default function KanbanPage() {
  useDocumentTitle(t("nav.kanban"));
  const qc = useQueryClient();
  const departments = useVisibleDepartments();
  const url = useUrlState({ department: "", scope: "", search: "" });
  const [searchText, setSearchText] = useState(url.get("search"));
  const search = useDebouncedValue(searchText, 300);
  const [dragging, setDragging] = useState<TaskBoardItem | null>(null);
  const [pending, setPending] = useState<{ card: TaskBoardItem; option: TransitionOption } | null>(null);
  const [extra, setExtra] = useState<Record<string, { items: TaskListItem[]; page: number }>>({});
  const [loadingMore, setLoadingMore] = useState<string | null>(null);

  const filters = { department: url.get("department"), scope: url.get("scope") || undefined, search, limit: PAGE };
  const boardKey = ["tasks", "board", filters];
  const q = useQuery({ queryKey: boardKey, queryFn: () => tasksApi.board(filters) });

  const move = useMutation({
    mutationFn: (v: { card: TaskBoardItem; option: TransitionOption; reason?: string; comment?: string; quality_score?: number }) =>
      tasksApi.transition(v.card.id, {
        action: v.option.action,
        reason: v.reason,
        comment: v.comment,
        quality_score: v.quality_score,
        expected_status: v.card.status,
      }),
    onMutate: async (v) => {
      await qc.cancelQueries({ queryKey: ["tasks", "board"] });
      const prev = qc.getQueryData<TaskBoard>(boardKey);
      if (prev) qc.setQueryData(boardKey, moveCard(prev, v.card.id, v.option.to_status));
      return { prev };
    },
    onError: (e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(boardKey, ctx.prev);
      if (isApiError(e) && (e.status === 409 || e.code === "permission_denied")) toast.error(t("task.state_changed"));
      else toastError(e);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const run = (card: TaskBoardItem, option: TransitionOption) => {
    if (needsDialog(option)) setPending({ card, option });
    else move.mutate({ card, option });
  };

  const onDrop = (status: TaskStatus) => {
    const card = dragging;
    setDragging(null);
    if (!card) return;
    const option = findTransition(card, status);
    if (!option || card.status === status) return; // колонка без подходящего to_status — API не вызывается
    run(card, option);
  };

  const loadMore = async (status: TaskStatus) => {
    const cur = extra[status];
    const page = (cur?.page ?? 1) + 1;
    setLoadingMore(status);
    try {
      const res = await tasksApi.list({
        ...filters,
        limit: undefined,
        status,
        ordering: "board",
        page,
        page_size: PAGE,
        completed_after: status === "done" ? q.data?.done_since : undefined,
      });
      setExtra((e) => ({ ...e, [status]: { page, items: [...(e[status]?.items ?? []), ...res.results] } }));
    } catch (e) {
      toastError(e);
    } finally {
      setLoadingMore(null);
    }
  };

  return (
    <div>
      <PageHeader title={t("nav.kanban")} description={t("kanban.hint")} />
      <div className="mb-5 flex flex-wrap items-center gap-2.5">
        <Input
          type="search"
          aria-label={t("common.search")}
          placeholder={t("task.search_placeholder")}
          className="max-w-xs"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
        />
        <Select aria-label={t("task.department")} className="w-auto" value={url.get("department")} onChange={(e) => { setExtra({}); url.set({ department: e.target.value }); }}>
          <option value="">{t("task.all_departments")}</option>
          {departments.data.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
        <Select aria-label={t("task.scope")} className="w-auto" value={url.get("scope")} onChange={(e) => { setExtra({}); url.set({ scope: e.target.value }); }}>
          <option value="">{t("task.scope_all")}</option>
          <option value="my">{t("task.scope_my")}</option>
          <option value="department">{t("task.scope_department")}</option>
        </Select>
      </div>
      {q.isLoading && (
        <div className="grid gap-3 md:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-72" />
          ))}
        </div>
      )}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && (
        <div className="relative -mx-3 flex snap-x gap-3 overflow-x-auto px-3 pb-4 md:mx-0 md:px-0">
          {q.data.columns.map((col) => {
            const allowed = dragging ? canDropTo(dragging, col.status) : false;
            const ex = extra[col.status]?.items ?? [];
            const cards: Card[] = [...col.results, ...ex];
            const shown = cards.length;
            return (
              <section
                key={col.status}
                aria-label={t(`status.${col.status}`)}
                data-testid={`col-${col.status}`}
                onDragOver={(e) => {
                  if (allowed) e.preventDefault();
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  onDrop(col.status);
                }}
                className={cn(
                  "flex w-[17rem] shrink-0 snap-start flex-col rounded-panel bg-primary-soft/50 p-3 transition md:w-0 md:min-w-[16.5rem] md:flex-1",
                  dragging && allowed && "bg-primary-soft ring-2 ring-primary/60",
                  dragging && !allowed && "opacity-45",
                )}
              >
                <header className="mb-3 flex items-center justify-between px-2 pt-1">
                  <h2 className="text-[15px] font-semibold">{t(`status.${col.status}`)}</h2>
                  <span className="rounded-full bg-card px-2.5 py-0.5 text-xs font-semibold text-primary shadow-soft" title={t("kanban.shown_of", { shown, count: col.count })}>
                    {col.count}
                  </span>
                </header>
                <div className="flex min-h-24 flex-1 flex-col gap-3">
                  {cards.length === 0 && <p className="px-2 py-6 text-center text-xs text-muted-foreground">{t("kanban.empty_column")}</p>}
                  {cards.map((c) => (
                    <KanbanCard key={c.id} card={c} onDragStart={setDragging} onDragEnd={() => setDragging(null)} onAction={run} />
                  ))}
                </div>
                {col.count > 0 && (
                  <div className="mt-2 px-1 text-center text-xs text-muted-foreground">
                    {t("kanban.shown_of", { shown, count: col.count })}
                    {shown < col.count && (
                      <Button variant="ghost" size="sm" className="mt-1 w-full" loading={loadingMore === col.status} onClick={() => void loadMore(col.status)}>
                        {t("kanban.show_more")}
                      </Button>
                    )}
                    {col.status === "done" && <p className="mt-1">{t("kanban.done_window")}</p>}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}
      {q.data && q.data.columns.every((c) => c.count === 0) && <EmptyState title={t("task.empty")} />}
      <TransitionDialog
        option={pending?.option ?? null}
        open={!!pending}
        onOpenChange={(o) => !o && setPending(null)}
        loading={move.isPending}
        onSubmit={(v) => {
          if (!pending) return;
          move.mutate({ ...pending, ...v });
          setPending(null);
        }}
      />
    </div>
  );
}
