import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Paperclip, MessageSquare, Repeat } from "lucide-react";
import { tasksApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import type { TaskDetail, TaskListItem, TaskTransition, TransitionOption } from "@/api/types";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Field, Select, Textarea } from "@/components/ui/form";
import { toastError } from "@/lib/form";
import { UserChip } from "@/components/UserAvatar";
import { DeadlineIndicator, PriorityBadge, StatusBadge } from "@/components/badges";
import { Badge, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { t } from "@/i18n";

export const OPEN_STATUSES = "new,assigned,in_progress,on_review,paused";

export function taskNumber(n: number) {
  return `T-${n}`;
}

/** Смена статуса: общая логика для карточки задачи и Kanban. 409 -> тост + обновление данных. */
export function useTransition() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: TaskTransition }) => tasksApi.transition(id, body),
    onSuccess: (task) => {
      qc.setQueryData(["task", task.id], task);
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["task", task.id, "history"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => {
      if (isApiError(e) && (e.code === "invalid_transition" || e.code === "status_conflict")) {
        toast.error(t("task.state_changed"));
        void qc.invalidateQueries({ queryKey: ["tasks"] });
        void qc.invalidateQueries({ queryKey: ["task"] });
      } else toastError(e);
    },
  });
}

/** Нужна ли модалка для действия (причина или оценка). */
export function needsDialog(o: TransitionOption) {
  return o.requires_reason || o.accepts_quality_score;
}

/** Модалка перехода: обязательная причина (requires_reason) и/или оценка качества (approve). */
export function TransitionDialog({
  option,
  open,
  onOpenChange,
  loading,
  onSubmit,
}: {
  option: TransitionOption | null;
  open: boolean;
  onOpenChange: (o: boolean) => void;
  loading?: boolean;
  onSubmit: (v: { reason?: string; comment?: string; quality_score?: number }) => void;
}) {
  const [text, setText] = useState("");
  const [score, setScore] = useState("");
  const [touched, setTouched] = useState(false);
  if (!option) return null;
  const invalid = option.requires_reason && text.trim().length === 0;
  const tooLong = text.length > 1000;
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setText("");
          setScore("");
          setTouched(false);
        }
        onOpenChange(o);
      }}
      title={t(`action.${option.action}`)}
      description={t("task.transition_to", { status: t(`status.${option.to_status}`) })}
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          setTouched(true);
          if (invalid || tooLong) return;
          const v: { reason?: string; comment?: string; quality_score?: number } = {};
          if (option.requires_reason) v.reason = text.trim();
          else if (text.trim()) v.comment = text.trim();
          if (option.accepts_quality_score && score) v.quality_score = Number(score);
          onSubmit(v);
        }}
      >
        {option.accepts_quality_score && (
          <Field label={t("task.quality_score")} hint={t("task.quality_hint")}>
            {(p) => (
              <Select {...p} value={score} onChange={(e) => setScore(e.target.value)}>
                <option value="">{t("task.no_score")}</option>
                {[1, 2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        <Field
          label={option.requires_reason ? t("task.reason") : t("task.comment_optional")}
          required={option.requires_reason}
          error={touched && invalid ? t("validation.required") : tooLong ? t("validation.max_1000") : undefined}
        >
          {(p) => <Textarea {...p} value={text} onChange={(e) => setText(e.target.value)} />}
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={loading}>
            {t(`action.${option.action}`)}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function TasksTable({ tasks, showDepartment = true }: { tasks: TaskListItem[] | TaskDetail[]; showDepartment?: boolean }) {
  return (
    <>
      <ul className="divide-y md:hidden">
        {tasks.map((x) => (
          <li key={x.id}>
            <Link to={`/tasks/task/${x.id}`} className="block space-y-2 px-4 py-3 hover:bg-muted/50">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <span className="font-mono">{taskNumber(x.number)}</span>
                <StatusBadge status={x.status} />
                <PriorityBadge priority={x.priority} />
              </div>
              <p className="font-medium">{x.title}</p>
              <div className="flex items-center justify-between gap-2 text-sm text-muted-foreground">
                {x.assignee ? <UserChip user={x.assignee} size={20} /> : <span>{t("task.no_assignee")}</span>}
                <DeadlineIndicator deadline={x.deadline} isOverdue={x.is_overdue} status={x.status} />
              </div>
            </Link>
          </li>
        ))}
      </ul>
      <TableWrap>
        <table className="hidden w-full text-sm md:table">
          <thead className="border-b bg-muted/40">
            <tr>
              <th className={thCls}>№</th>
              <th className={thCls}>{t("task.title")}</th>
              {showDepartment && <th className={thCls}>{t("task.department")}</th>}
              <th className={thCls}>{t("task.assignee")}</th>
              <th className={thCls}>{t("task.priority")}</th>
              <th className={thCls}>{t("task.status")}</th>
              <th className={thCls}>{t("task.deadline")}</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {tasks.map((x) => (
              <tr key={x.id} className="hover:bg-muted/40">
                <td className={`${tdCls} font-mono text-xs text-muted-foreground`}>{taskNumber(x.number)}</td>
                <td className={`${tdCls} max-w-[22rem]`}>
                  <Link to={`/tasks/task/${x.id}`} className="font-medium hover:text-primary hover:underline">
                    {x.title}
                  </Link>
                  <span className="mt-0.5 flex items-center gap-2 text-xs text-muted-foreground">
                    {x.is_request && (
                      <Badge className="border-info/30 bg-info/10 text-info">
                        <Repeat className="size-3" aria-hidden />
                        {t("task.request")}
                      </Badge>
                    )}
                    {x.comments_count > 0 && (
                      <span className="inline-flex items-center gap-0.5" title={t("task.comments")}>
                        <MessageSquare className="size-3" aria-hidden />
                        {x.comments_count}
                      </span>
                    )}
                    {x.attachments_count > 0 && (
                      <span className="inline-flex items-center gap-0.5" title={t("task.attachments")}>
                        <Paperclip className="size-3" aria-hidden />
                        {x.attachments_count}
                      </span>
                    )}
                  </span>
                </td>
                {showDepartment && <td className={tdCls}>{x.department.name}</td>}
                <td className={tdCls}>{x.assignee ? <UserChip user={x.assignee} /> : <span className="text-muted-foreground">—</span>}</td>
                <td className={tdCls}>
                  <PriorityBadge priority={x.priority} />
                </td>
                <td className={tdCls}>
                  <StatusBadge status={x.status} />
                </td>
                <td className={tdCls}>
                  <DeadlineIndicator deadline={x.deadline} isOverdue={x.is_overdue} status={x.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
    </>
  );
}

