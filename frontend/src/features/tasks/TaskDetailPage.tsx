import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Pencil, Trash2, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { tasksApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import type { TransitionOption } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Badge, Card, ErrorState, PageLoader } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { ConfirmDialog } from "@/components/dialogs";
import { DeadlineIndicator, PriorityBadge, StatusBadge } from "@/components/badges";
import { UserChip } from "@/components/UserAvatar";
import { UserPicker } from "@/components/UserPicker";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { usePageAction } from "@/app/pageAction";
import { useDocumentTitle, useMe, useUrlState } from "@/lib/hooks";
import { needsDialog, taskNumber, TransitionDialog, useTransition } from "./common";
import { AssignDialog, TaskEditDialog } from "./TaskDialogs";
import { AttachmentsTab, CommentsTab, DocumentsTab, HistoryTab } from "./TaskTabs";
import { t } from "@/i18n";

type Tab = "comments" | "history" | "attachments" | "documents";

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 text-sm">{children}</dd>
    </div>
  );
}

export default function TaskDetailPage() {
  const { id = "" } = useParams();
  const me = useMe();
  const tz = useOrgTz();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const url = useUrlState({ tab: "comments" });
  const tab = url.get("tab") as Tab;
  const [editOpen, setEditOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [pending, setPending] = useState<TransitionOption | null>(null);
  const [addWatcher, setAddWatcher] = useState(false);

  const q = useQuery({ queryKey: ["task", id], queryFn: () => tasksApi.get(id) });
  const task = q.data;
  usePageAction(null);
  useDocumentTitle(task ? `${taskNumber(task.number)} ${task.title}` : t("nav.all_tasks"));
  const transition = useTransition();

  const del = useMutation({
    mutationFn: () => tasksApi.remove(id),
    onSuccess: () => {
      toast.success(t("task.deleted"));
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      navigate("/tasks/all", { replace: true });
    },
    onError: toastError,
  });
  const watchers = useMutation({
    mutationFn: async (v: { add?: string[]; remove?: string }) => {
      if (v.add) await tasksApi.addWatchers(id, v.add);
      if (v.remove) await tasksApi.removeWatcher(id, v.remove);
    },
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["task", id] }),
    onError: toastError,
  });

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !task) {
    const notFound = isApiError(q.error) && q.error.status === 404;
    return (
      <Card>
        <ErrorState message={notFound ? t("task.not_found") : undefined} onRetry={notFound ? undefined : () => q.refetch()} />
        <div className="pb-6 text-center">
          <Link to="/tasks/all" className="text-sm text-primary hover:underline">
            {t("task.back_to_list")}
          </Link>
        </div>
      </Card>
    );
  }

  const run = (o: TransitionOption) => {
    if (needsDialog(o)) setPending(o);
    else transition.mutate({ id, body: { action: o.action, expected_status: task.status } });
  };
  const isWatcher = task.watchers.some((w) => w.id === me.id);
  const tabs: { value: Tab; label: string }[] = [
    { value: "comments", label: `${t("task.comments")} (${task.comments_count})` },
    { value: "history", label: t("task.history") },
    { value: "attachments", label: `${t("task.attachments")} (${task.attachments.length})` },
    { value: "documents", label: `${t("task.documents")} (${task.linked_documents.length})` },
  ];

  return (
    <div className="space-y-5">
      <Link to="/tasks/all" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("task.back_to_list")}
      </Link>

      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm text-muted-foreground">{taskNumber(task.number)}</span>
          <StatusBadge status={task.status} />
          <PriorityBadge priority={task.priority} />
          {task.is_request && <Badge className="border-info/30 bg-info/10 text-info">{t("task.request")}</Badge>}
        </div>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight break-words">{task.title}</h1>
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t("task.actions")}>
          {task.allowed_transitions.map((o, i) => (
            <Button key={o.action} variant={i === 0 ? "default" : "outline"} size="sm" loading={transition.isPending && transition.variables?.body.action === o.action} onClick={() => run(o)}>
              {t(`action.${o.action}`)}
            </Button>
          ))}
          {task.permissions.can_assign && (
            <Button variant="outline" size="sm" onClick={() => setAssignOpen(true)}>
              <UserPlus className="size-4" aria-hidden />
              {task.assignee ? t("task.reassign") : t("task.assign")}
            </Button>
          )}
          {task.permissions.can_edit && (
            <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil className="size-4" aria-hidden />
              {t("common.edit")}
            </Button>
          )}
          {task.permissions.can_delete && (
            <Button variant="ghost" size="sm" className="text-destructive" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="size-4" aria-hidden />
              {t("common.delete")}
            </Button>
          )}
        </div>
      </header>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-5">
          <Card className="p-5">
            <h2 className="mb-2 text-sm font-semibold">{t("task.description")}</h2>
            {task.description ? <p className="text-sm break-words whitespace-pre-wrap">{task.description}</p> : <p className="text-sm text-muted-foreground">{t("task.no_description")}</p>}
          </Card>
          <Card className="p-5">
            <Tabs label={t("task.sections")} items={tabs} value={tab} onChange={(v) => url.set({ tab: v })} className="mb-4" />
            {tab === "comments" && <CommentsTab task={task} />}
            {tab === "history" && <HistoryTab task={task} />}
            {tab === "attachments" && <AttachmentsTab task={task} />}
            {tab === "documents" && <DocumentsTab task={task} />}
          </Card>
        </div>

        <aside className="space-y-5">
          <Card className="p-5">
            <dl className="space-y-3.5">
              <Meta label={t("task.deadline")}>
                <DeadlineIndicator deadline={task.deadline} isOverdue={task.is_overdue} status={task.status} />
              </Meta>
              <Meta label={t("task.department")}>
                {task.department.name}
                {task.is_request && task.source_department && <span className="block text-xs text-muted-foreground">{t("task.from_department", { name: task.source_department.name })}</span>}
              </Meta>
              <Meta label={t("task.assignee")}>{task.assignee ? <UserChip user={task.assignee} /> : <span className="text-muted-foreground">{t("task.no_assignee")}</span>}</Meta>
              <Meta label={t("task.creator")}>
                <UserChip user={task.creator} />
              </Meta>
              {task.requires_review && <Meta label={t("task.reviewer")}>{task.reviewer ? <UserChip user={task.reviewer} /> : "—"}</Meta>}
              {task.complexity && <Meta label={t("task.complexity")}>{task.complexity} / 5</Meta>}
              {task.quality_score && <Meta label={t("task.quality_score")}>{task.quality_score} / 5</Meta>}
              <Meta label={t("task.created_at")}>{formatDateTime(task.created_at, tz)}</Meta>
              {task.started_at && <Meta label={t("task.started_at")}>{formatDateTime(task.started_at, tz)}</Meta>}
              {task.completed_at && <Meta label={t("task.completed_at")}>{formatDateTime(task.completed_at, tz)}</Meta>}
            </dl>
          </Card>
          <Card className="space-y-4 p-5">
            <div>
              <h2 className="mb-2 text-sm font-semibold">{t("task.co_assignees")}</h2>
              {task.co_assignees.length ? (
                <ul className="space-y-1.5 text-sm">
                  {task.co_assignees.map((u) => (
                    <li key={u.id}>
                      <UserChip user={u} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">—</p>
              )}
            </div>
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-sm font-semibold">{t("task.watchers")}</h2>
                <Button
                  variant="ghost"
                  size="sm"
                  loading={watchers.isPending}
                  onClick={() => (isWatcher ? watchers.mutate({ remove: me.id }) : watchers.mutate({ add: [me.id] }))}
                >
                  {isWatcher ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                  {isWatcher ? t("task.unfollow") : t("task.follow")}
                </Button>
              </div>
              {task.watchers.length ? (
                <ul className="space-y-1.5 text-sm">
                  {task.watchers.map((u) => (
                    <li key={u.id} className="flex items-center justify-between gap-2">
                      <UserChip user={u} />
                      {task.permissions.can_manage_watchers && u.id !== me.id && (
                        <button className="text-xs text-muted-foreground hover:text-destructive" aria-label={t("task.remove_watcher", { name: u.full_name })} onClick={() => watchers.mutate({ remove: u.id })}>
                          ✕
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">—</p>
              )}
              {task.permissions.can_manage_watchers && (
                <div className="mt-2">
                  {addWatcher ? (
                    <UserPicker
                      value={[]}
                      onChange={(list) => {
                        if (list[0]) watchers.mutate({ add: [list[0].id] });
                        setAddWatcher(false);
                      }}
                      exclude={task.watchers.map((w) => w.id)}
                      placeholder={t("task.add_watcher")}
                    />
                  ) : (
                    <Button variant="ghost" size="sm" onClick={() => setAddWatcher(true)}>
                      {t("task.add_watcher")}
                    </Button>
                  )}
                </div>
              )}
            </div>
          </Card>
        </aside>
      </div>

      <TransitionDialog
        option={pending}
        open={!!pending}
        onOpenChange={(o) => !o && setPending(null)}
        loading={transition.isPending}
        onSubmit={(v) => {
          if (!pending) return;
          transition.mutate(
            { id, body: { action: pending.action, expected_status: task.status, ...v } },
            { onSuccess: () => setPending(null) },
          );
        }}
      />
      {task.permissions.can_edit && <TaskEditDialog task={task} open={editOpen} onOpenChange={setEditOpen} />}
      {task.permissions.can_assign && <AssignDialog task={task} open={assignOpen} onOpenChange={setAssignOpen} />}
      <ConfirmDialog open={deleteOpen} onOpenChange={setDeleteOpen} title={t("task.delete_title")} description={t("task.delete_text")} destructive confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => del.mutate()} />
    </div>
  );
}
