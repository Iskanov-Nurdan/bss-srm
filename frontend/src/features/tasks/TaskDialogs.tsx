import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { tasksApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { TASK_PRIORITIES, type TaskDetail, type TaskPatch } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { StaleDataDialog } from "@/components/dialogs";
import { UserIdPicker } from "@/components/UserPicker";
import { applyApiErrors } from "@/lib/form";
import { fromInputDateTime, toInputDateTime, useOrgTz } from "@/lib/dates";
import { deadlineReasonError } from "./schema";
import { t } from "@/i18n";

const editSchema = z.object({
  title: z.string().trim().min(1, t("validation.required")).max(255, t("validation.max_255")),
  description: z.string().max(10000),
  priority: z.enum(["low", "medium", "high", "critical"]),
  deadline: z.string(),
  deadline_change_reason: z.string().max(1000, t("validation.max_1000")),
  complexity: z.string(),
  requires_review: z.boolean(),
  reviewer_id: z.string().nullable(),
});
type EditValues = z.infer<typeof editSchema>;

export function TaskEditDialog({ task, open, onOpenChange }: { task: TaskDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const tz = useOrgTz();
  const qc = useQueryClient();
  const [stale, setStale] = useState(false);
  const initialDeadline = toInputDateTime(task.deadline, tz);
  const {
    register,
    control,
    handleSubmit,
    setError,
    watch,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    values: {
      title: task.title,
      description: task.description,
      priority: task.priority,
      deadline: initialDeadline,
      deadline_change_reason: "",
      complexity: task.complexity ? String(task.complexity) : "",
      requires_review: task.requires_review,
      reviewer_id: task.reviewer?.id ?? null,
    },
  });
  const deadline = watch("deadline");
  const deadlineChanged = deadline !== initialDeadline;
  const showReason = !!task.deadline && deadlineChanged;
  const canReview = task.permissions.can_edit_review_settings;

  const patch = useMutation({ mutationFn: (body: TaskPatch) => tasksApi.patch(task.id, body) });

  const onSubmit = async (v: EditValues) => {
    const reasonErr = deadlineReasonError(!!task.deadline, deadlineChanged, v.deadline_change_reason);
    if (reasonErr) {
      setError("deadline_change_reason", { message: reasonErr });
      return;
    }
    const body: TaskPatch = { expected_updated_at: task.updated_at };
    if (v.title !== task.title) body.title = v.title.trim();
    if (v.description !== task.description) body.description = v.description;
    if (v.priority !== task.priority) body.priority = v.priority;
    if (deadlineChanged) {
      body.deadline = fromInputDateTime(v.deadline, tz);
      if (showReason) body.deadline_change_reason = v.deadline_change_reason.trim();
    }
    const cx = v.complexity ? Number(v.complexity) : null;
    if (cx !== task.complexity) body.complexity = cx;
    if (canReview) {
      if (v.requires_review !== task.requires_review) body.requires_review = v.requires_review;
      if (v.reviewer_id !== (task.reviewer?.id ?? null)) body.reviewer_id = v.reviewer_id;
    }
    try {
      const updated = await patch.mutateAsync(body);
      qc.setQueryData(["task", task.id], updated);
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["task", task.id, "history"] });
      toast.success(t("task.saved"));
      onOpenChange(false);
    } catch (e) {
      if (isApiError(e) && e.code === "stale_data") return setStale(true);
      applyApiErrors<EditValues>(e, setError);
    }
  };

  return (
    <>
      <Dialog open={open} onOpenChange={onOpenChange} title={t("task.edit")} className="max-w-2xl">
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <Field label={t("task.title")} required error={errors.title?.message}>
            {(p) => <Input {...p} {...register("title")} maxLength={255} />}
          </Field>
          <Field label={t("task.description")} error={errors.description?.message}>
            {(p) => <Textarea {...p} {...register("description")} />}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("task.priority")}>
              {(p) => (
                <Select {...p} {...register("priority")}>
                  {TASK_PRIORITIES.map((x) => (
                    <option key={x} value={x}>
                      {t(`priority.${x}`)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label={t("task.complexity")} error={errors.complexity?.message}>
              {(p) => (
                <Select {...p} {...register("complexity")}>
                  <option value="">—</option>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <Field label={t("task.deadline")} error={errors.deadline?.message} hint={t("task.deadline_tz", { tz })}>
            {(p) => <Input {...p} type="datetime-local" {...register("deadline")} />}
          </Field>
          {showReason && (
            <Field label={t("task.deadline_change_reason")} required error={errors.deadline_change_reason?.message}>
              {(p) => <Textarea {...p} {...register("deadline_change_reason")} />}
            </Field>
          )}
          {canReview && (
            <>
              <label className="flex items-center gap-2 text-sm">
                <Checkbox {...register("requires_review")} />
                {t("task.requires_review")}
              </label>
              <Field label={t("task.reviewer")} error={errors.reviewer_id?.message}>
                {(p) => (
                  <Controller
                    control={control}
                    name="reviewer_id"
                    render={({ field }) => (
                      <UserIdPicker id={p.id} aria-invalid={p["aria-invalid"]} value={field.value ? [field.value] : []} onChange={(ids) => field.onChange(ids[0] ?? null)} known={task.reviewer ? [task.reviewer] : []} />
                    )}
                  />
                )}
              </Field>
            </>
          )}
          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => onOpenChange(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" loading={isSubmitting}>
              {t("common.save")}
            </Button>
          </div>
        </form>
      </Dialog>
      <StaleDataDialog
        open={stale}
        onClose={() => setStale(false)}
        onRefresh={async () => {
          setStale(false);
          await qc.invalidateQueries({ queryKey: ["task", task.id] });
          reset();
        }}
      />
    </>
  );
}

const assignSchema = z.object({
  assignee_id: z.string().min(1, t("validation.required")),
  deadline: z.string(),
  deadline_change_reason: z.string().max(1000, t("validation.max_1000")),
  co_assignee_ids: z.array(z.string()),
  comment: z.string().max(1000, t("validation.max_1000")),
});
type AssignValues = z.infer<typeof assignSchema>;

export function AssignDialog({ task, open, onOpenChange }: { task: TaskDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const tz = useOrgTz();
  const qc = useQueryClient();
  const initialDeadline = toInputDateTime(task.deadline, tz);
  const {
    register,
    control,
    handleSubmit,
    setError,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<AssignValues>({
    resolver: zodResolver(assignSchema),
    values: {
      assignee_id: task.assignee?.id ?? "",
      deadline: initialDeadline,
      deadline_change_reason: "",
      co_assignee_ids: task.co_assignees.map((u) => u.id),
      comment: "",
    },
  });
  const deadline = watch("deadline");
  const assignee = watch("assignee_id");
  const changed = deadline !== initialDeadline;

  const onSubmit = async (v: AssignValues) => {
    if (!v.deadline) return setError("deadline", { message: t("validation.required") });
    const reasonErr = deadlineReasonError(!!task.deadline, changed, v.deadline_change_reason);
    if (reasonErr) return setError("deadline_change_reason", { message: reasonErr });
    try {
      const updated = await tasksApi.assign(task.id, {
        assignee_id: v.assignee_id,
        deadline: changed || !task.deadline ? (fromInputDateTime(v.deadline, tz) ?? undefined) : undefined,
        deadline_change_reason: task.deadline && changed ? v.deadline_change_reason.trim() : undefined,
        co_assignee_ids: v.co_assignee_ids,
        comment: v.comment.trim() || undefined,
        expected_status: task.status,
      });
      qc.setQueryData(["task", task.id], updated);
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["task", task.id, "history"] });
      toast.success(t("task.assigned_ok"));
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<AssignValues>(e, setError);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("task.assign")} className="max-w-xl">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Field label={t("task.assignee")} required error={errors.assignee_id?.message}>
          {(p) => (
            <Controller
              control={control}
              name="assignee_id"
              render={({ field }) => (
                <UserIdPicker id={p.id} aria-invalid={p["aria-invalid"]} department={task.department.id} value={field.value ? [field.value] : []} onChange={(ids) => field.onChange(ids[0] ?? "")} known={task.assignee ? [task.assignee] : []} />
              )}
            />
          )}
        </Field>
        <Field label={t("task.deadline")} required error={errors.deadline?.message} hint={t("task.deadline_tz", { tz })}>
          {(p) => <Input {...p} type="datetime-local" {...register("deadline")} />}
        </Field>
        {!!task.deadline && changed && (
          <Field label={t("task.deadline_change_reason")} required error={errors.deadline_change_reason?.message}>
            {(p) => <Textarea {...p} {...register("deadline_change_reason")} />}
          </Field>
        )}
        <Field label={t("task.co_assignees")} error={errors.co_assignee_ids?.message}>
          {(p) => (
            <Controller
              control={control}
              name="co_assignee_ids"
              render={({ field }) => (
                <UserIdPicker id={p.id} multiple department={task.department.id} exclude={assignee ? [assignee] : []} value={field.value} onChange={field.onChange} known={task.co_assignees} />
              )}
            />
          )}
        </Field>
        <Field label={t("task.comment_optional")} error={errors.comment?.message}>
          {(p) => <Textarea {...p} {...register("comment")} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {t("task.assign")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
