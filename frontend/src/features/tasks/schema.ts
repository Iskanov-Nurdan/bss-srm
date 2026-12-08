import { z } from "zod";
import { t } from "@/i18n";

/** Правила контракта §6.3. */
export const taskCreateSchema = z
  .object({
    title: z.string().trim().min(1, t("validation.required")).max(255, t("validation.max_255")),
    description: z.string().max(10000).optional(),
    department_id: z.string().min(1, t("validation.required")),
    assignee_id: z.string().nullable(),
    co_assignee_ids: z.array(z.string()),
    watcher_ids: z.array(z.string()),
    reviewer_id: z.string().nullable(),
    requires_review: z.boolean(),
    priority: z.enum(["low", "medium", "high", "critical"]),
    deadline: z.string(), // datetime-local в поясе организации
    complexity: z.string(),
  })
  .superRefine((v, ctx) => {
    if (v.assignee_id && !v.deadline) ctx.addIssue({ code: "custom", path: ["deadline"], message: t("task.err_deadline_with_assignee") });
    if (v.deadline && !v.assignee_id) ctx.addIssue({ code: "custom", path: ["assignee_id"], message: t("task.err_assignee_with_deadline") });
    if (v.requires_review && v.reviewer_id && v.reviewer_id === v.assignee_id)
      ctx.addIssue({ code: "custom", path: ["reviewer_id"], message: t("task.err_reviewer_is_assignee") });
    if (v.assignee_id && v.co_assignee_ids.includes(v.assignee_id))
      ctx.addIssue({ code: "custom", path: ["co_assignee_ids"], message: t("task.err_assignee_is_co") });
  });
export type TaskCreateValues = z.infer<typeof taskCreateSchema>;

/** Для PATCH: при смене существующего дедлайна обязательна причина (1..1000). */
export function deadlineReasonError(hadDeadline: boolean, changed: boolean, reason: string): string | null {
  if (!hadDeadline || !changed) return null;
  const r = reason.trim();
  if (r.length === 0) return t("validation.required");
  if (r.length > 1000) return t("validation.max_1000");
  return null;
}
