import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { tasksApi } from "@/api/endpoints";
import { useIdempotencyKey } from "@/api/idempotency";
import { TASK_PRIORITIES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { UserIdPicker } from "@/components/UserPicker";
import { applyApiErrors } from "@/lib/form";
import { fromInputDateTime, useOrgTz } from "@/lib/dates";
import { useMe, useVisibleDepartments } from "@/lib/hooks";
import { taskCreateSchema, type TaskCreateValues } from "./schema";
import { t } from "@/i18n";

function Form({ onClose }: { onClose: () => void }) {
  const me = useMe();
  const tz = useOrgTz();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const departments = useVisibleDepartments();
  const idem = useIdempotencyKey();
  const defaultDept = me.department && me.visible_department_ids.includes(me.department.id) ? me.department.id : (me.visible_department_ids[0] ?? "");

  const {
    register,
    control,
    handleSubmit,
    setError,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<TaskCreateValues>({
    resolver: zodResolver(taskCreateSchema),
    defaultValues: {
      title: "",
      description: "",
      department_id: defaultDept,
      assignee_id: null,
      co_assignee_ids: [],
      watcher_ids: [],
      reviewer_id: null,
      requires_review: true,
      priority: "medium",
      deadline: "",
      complexity: "",
    },
  });

  const dept = watch("department_id");
  const assignee = watch("assignee_id");
  const requiresReview = watch("requires_review");
  const canAssign = me.managed_department_ids.includes(dept);
  const isMyDept = me.department?.id === dept;
  const canSelfAssign = !canAssign && isMyDept;

  useEffect(() => {
    // личная задача — без проверки
    if (canSelfAssign && assignee === me.id) setValue("requires_review", false);
  }, [canSelfAssign, assignee, me.id, setValue]);

  const create = useMutation({
    mutationFn: (v: TaskCreateValues) =>
      tasksApi.create(
        {
          title: v.title.trim(),
          description: v.description || undefined,
          department_id: v.department_id,
          assignee_id: v.assignee_id,
          co_assignee_ids: v.co_assignee_ids,
          watcher_ids: v.watcher_ids,
          reviewer_id: v.reviewer_id,
          requires_review: v.requires_review,
          priority: v.priority,
          deadline: fromInputDateTime(v.deadline, tz),
          complexity: v.complexity ? Number(v.complexity) : null,
        },
        idem.get(),
      ),
  });

  const onSubmit = async (v: TaskCreateValues) => {
    try {
      const task = await create.mutateAsync(v);
      idem.rotate(); // ключ обновляется после успеха; после 400 переиспользуется
      toast.success(t("task.created"));
      void qc.invalidateQueries({ queryKey: ["tasks"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
      navigate(`/tasks/task/${task.id}`);
    } catch (e) {
      applyApiErrors<TaskCreateValues>(e, setError);
    }
  };

  const hint = assignee
    ? null
    : canAssign
      ? t("task.hint_unassigned_manager")
      : isMyDept
        ? t("task.hint_to_head")
        : t("task.hint_request");

  return (
    <form id="task-create-form" onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      <Field label={t("task.title")} required error={errors.title?.message}>
        {(p) => <Input {...p} autoFocus maxLength={255} {...register("title")} />}
      </Field>
      <Field label={t("task.description")} error={errors.description?.message}>
        {(p) => <Textarea {...p} {...register("description")} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("task.department")} required error={errors.department_id?.message}>
          {(p) => (
            <Select {...p} {...register("department_id", { onChange: () => { setValue("assignee_id", null); setValue("co_assignee_ids", []); } })}>
              <option value="" disabled>
                {t("common.choose")}
              </option>
              {departments.data.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("task.priority")} error={errors.priority?.message}>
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
      </div>

      {(canAssign || canSelfAssign) && (
        <Field label={t("task.assignee")} error={errors.assignee_id?.message} hint={canSelfAssign ? t("task.self_assign_hint") : undefined}>
          {(p) => (
            <div className="space-y-1.5">
              <Controller
                control={control}
                name="assignee_id"
                render={({ field }) => (
                  <UserIdPicker
                    id={p.id}
                    aria-invalid={p["aria-invalid"]}
                    value={field.value ? [field.value] : []}
                    onChange={(ids) => field.onChange(ids[0] ?? null)}
                    department={dept}
                    known={canSelfAssign ? [] : []}
                  />
                )}
              />
              {canSelfAssign && (
                <Button type="button" variant="ghost" size="sm" onClick={() => setValue("assignee_id", me.id)}>
                  {t("task.assign_me")}
                </Button>
              )}
            </div>
          )}
        </Field>
      )}
      {hint && <p className="rounded-control bg-primary-soft px-3 py-2 text-sm text-primary">{hint}</p>}

      <Field label={t("task.deadline")} error={errors.deadline?.message} hint={t("task.deadline_tz", { tz })}>
        {(p) => <Input {...p} type="datetime-local" {...register("deadline")} />}
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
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
        <div className="flex items-end pb-2">
          <label className="flex items-center gap-2 text-sm">
            <Checkbox {...register("requires_review")} />
            {t("task.requires_review")}
          </label>
        </div>
      </div>

      {requiresReview && (
        <Field label={t("task.reviewer")} error={errors.reviewer_id?.message} hint={t("task.reviewer_hint")}>
          {(p) => (
            <Controller
              control={control}
              name="reviewer_id"
              render={({ field }) => (
                <UserIdPicker id={p.id} aria-invalid={p["aria-invalid"]} value={field.value ? [field.value] : []} onChange={(ids) => field.onChange(ids[0] ?? null)} />
              )}
            />
          )}
        </Field>
      )}
      {canAssign && assignee && (
        <Field label={t("task.co_assignees")} error={errors.co_assignee_ids?.message ?? firstError(errors.co_assignee_ids)}>
          {(p) => (
            <Controller
              control={control}
              name="co_assignee_ids"
              render={({ field }) => (
                <UserIdPicker id={p.id} multiple value={field.value} onChange={field.onChange} department={dept} exclude={assignee ? [assignee] : []} />
              )}
            />
          )}
        </Field>
      )}
      <Field label={t("task.watchers")} error={firstError(errors.watcher_ids)}>
        {(p) => (
          <Controller control={control} name="watcher_ids" render={({ field }) => <UserIdPicker id={p.id} multiple value={field.value} onChange={field.onChange} />} />
        )}
      </Field>
      <div className="flex flex-wrap justify-end gap-2 pt-2">
        <Button variant="outline" onClick={onClose}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" loading={isSubmitting}>
          {t("task.create")}
        </Button>
      </div>
    </form>
  );
}

function firstError(e: unknown): string | undefined {
  if (!e || typeof e !== "object") return undefined;
  if (Array.isArray(e)) return (e.find(Boolean) as { message?: string } | undefined)?.message;
  return (e as { message?: string }).message;
}

export function TaskCreateDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("task.create")} className="max-w-2xl">
      {open && <Form onClose={() => onOpenChange(false)} />}
    </Dialog>
  );
}
