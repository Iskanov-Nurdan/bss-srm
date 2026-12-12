import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowUp, Pencil, Plus, Trash2, X } from "lucide-react";
import { isApiError } from "@/api/errors";
import { hrApi, type AssigneeKind, type ChecklistKind, type ChecklistTemplate, type ChecklistTemplateItem, type ItemAction, type TemplateWrite } from "@/api/hr";
import { usePageAction } from "@/app/pageAction";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Tabs } from "@/components/ui/tabs";
import { toastError } from "@/lib/form";
import { useCan, useDepartments, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { ActionError } from "./errors";
import { Actions, fieldError } from "./form";

const PAGE_SIZE = 25;
const DEFAULTS = { kind: "onboarding", page: "1" };
const ASSIGNEES: AssigneeKind[] = ["hr", "manager", "it", "employee"];
const ACTIONS: ItemAction[] = ["assets", "handover_tasks", "revoke_access"];

type Open = { type: "create" } | { type: "edit" | "delete"; template: ChecklistTemplate } | null;

export default function TemplatesPage() {
  useDocumentTitle(t("hr.tpl.title"));
  const qc = useQueryClient();
  const url = useUrlState(DEFAULTS);
  const kind: ChecklistKind = url.get("kind") === "offboarding" ? "offboarding" : "onboarding";
  const page = Math.max(1, Number(url.get("page")) || 1);
  const canCreate = useCan(`hr.${kind}.create`);
  const canUpdate = useCan(`hr.${kind}.update`);
  const canDelete = useCan(kind === "onboarding" ? "hr.onboarding.archive" : "hr.offboarding.approve");
  const [open, setOpen] = useState<Open>(null);
  const departments = useDepartments();
  const q = useQuery({
    queryKey: ["checklist-templates", kind, page],
    queryFn: () => hrApi.templates({ kind, page, page_size: PAGE_SIZE }),
  });
  usePageAction(canCreate ? { icon: Plus, label: t("hr.tpl.add"), onClick: () => setOpen({ type: "create" }) } : null);

  const done = (message: string) => {
    toast.success(message);
    void qc.invalidateQueries({ queryKey: ["checklist-templates"] });
    setOpen(null);
  };
  const departmentName = (id: string | null) =>
    id ? (departments.data?.find((d) => d.id === id)?.name ?? "—") : t("hr.tpl.common");

  return (
    <div className="space-y-4">
      <PageHeader
        title={t("hr.tpl.title")}
        description={t("hr.tpl.description")}
        actions={
          canCreate && (
            <Button className="max-md:hidden" onClick={() => setOpen({ type: "create" })}>
              <Plus className="size-4" aria-hidden />
              {t("hr.tpl.add")}
            </Button>
          )
        }
      />
      <Tabs
        label={t("hr.tpl.kind")}
        items={[
          { value: "onboarding", label: t("nav.hr_onboarding") },
          { value: "offboarding", label: t("nav.hr_offboarding") },
        ]}
        value={kind}
        onChange={(v) => url.set({ kind: v, page: "1" })}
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
            <EmptyState title={t("hr.tpl.empty")} />
          </Card>
        ) : (
          <ul className="grid gap-3 xl:grid-cols-2">
            {q.data.results.map((tpl) => (
              <li key={tpl.id} className="min-w-0">
                <Card className="h-full space-y-2 p-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge>{t("hr.tpl.items_count", { count: tpl.items.length })}</Badge>
                    {!tpl.is_active && <Badge className="bg-muted text-muted-foreground">{t("hr.tpl.inactive")}</Badge>}
                  </div>
                  <h2 className="font-medium [overflow-wrap:anywhere]">{tpl.title}</h2>
                  <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">{departmentName(tpl.department_id)}</p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {canUpdate && (
                      <Button variant="outline" size="sm" onClick={() => setOpen({ type: "edit", template: tpl })}>
                        <Pencil className="size-4" aria-hidden />
                        {t("common.change")}
                      </Button>
                    )}
                    {canDelete && (
                      <Button variant="ghost" size="sm" onClick={() => setOpen({ type: "delete", template: tpl })}>
                        <Trash2 className="size-4" aria-hidden />
                        {t("hr.pos.delete")}
                      </Button>
                    )}
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        ))}
      {q.data && q.data.count > PAGE_SIZE && (
        <Card>
          <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(n) => url.set({ page: String(n) }, false)} />
        </Card>
      )}
      {(open?.type === "create" || open?.type === "edit") && (
        <TemplateDialog
          kind={kind}
          template={open.type === "edit" ? open.template : null}
          departments={(departments.data ?? []).filter((d) => d.is_active)}
          onClose={() => setOpen(null)}
          onSaved={() => done(t("common.saved"))}
        />
      )}
      {open?.type === "delete" && <DeleteDialog template={open.template} onClose={() => setOpen(null)} onDone={() => done(t("hr.tpl.deleted"))} />}
    </div>
  );
}

type Row = ChecklistTemplateItem & { key: number };
let nextKey = 0;
const row = (item?: ChecklistTemplateItem): Row => ({
  title: "",
  assignee_kind: "hr",
  is_blocking: false,
  action: null,
  due_offset_days: 0,
  ...item,
  key: ++nextKey,
});

function TemplateDialog({ kind, template, departments, onClose, onSaved }: { kind: ChecklistKind; template: ChecklistTemplate | null; departments: { id: string; name: string }[]; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(template?.title ?? "");
  const [departmentId, setDepartmentId] = useState(template?.department_id ?? "");
  const [active, setActive] = useState(template?.is_active ?? true);
  const [items, setItems] = useState<Row[]>(() => (template ? template.items.map((i) => row(i)) : [row()]));
  const [submitted, setSubmitted] = useState(false);
  const save = useMutation({
    mutationFn: () => {
      const body: TemplateWrite = {
        title: title.trim(),
        department_id: departmentId || null,
        items: items.map((i) => ({
          title: i.title.trim(),
          assignee_kind: i.assignee_kind,
          is_blocking: i.is_blocking,
          // пустая строка означает «без действия»
          action: i.action || ("" as unknown as null),
          due_offset_days: i.due_offset_days,
        })),
      };
      return template
        ? hrApi.patchTemplate(template.id, { ...body, is_active: active })
        : hrApi.createTemplate({ ...body, kind });
    },
    onSuccess: onSaved,
    onError: (e) => {
      if (!isApiError(e)) toastError(e);
    },
  });
  const error = isApiError(save.error) ? save.error : null;
  const change = (key: number, patch: Partial<Row>) => setItems((list) => list.map((i) => (i.key === key ? { ...i, ...patch } : i)));
  const moveUp = (index: number) =>
    setItems((list) => list.map((i, n) => (n === index - 1 ? list[index] : n === index ? list[index - 1] : i)));
  const required = (missing: boolean) => (submitted && missing ? t("validation.required") : undefined);

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={template ? t("hr.tpl.edit") : t("hr.tpl.add")}>
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(true);
          if (!title.trim() || !items.length || items.some((i) => !i.title.trim())) return;
          save.mutate();
        }}
      >
        <Field label={t("hr.tpl.name")} required error={required(!title.trim()) ?? fieldError(error, "title")}>
          {(p) => <Input {...p} maxLength={150} value={title} onChange={(e) => setTitle(e.target.value)} />}
        </Field>
        <Field label={t("hr.pos.department")} error={fieldError(error, "department_id")}>
          {(p) => (
            <Select {...p} value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
              <option value="">{t("hr.tpl.common")}</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {template && (
          <label className="flex min-h-11 items-center gap-3 text-sm">
            <Checkbox checked={active} onChange={(e) => setActive(e.target.checked)} />
            {t("hr.tpl.is_active")}
          </label>
        )}
        {items.map((item, index) => (
          <fieldset key={item.key} className="min-w-0 space-y-3 rounded-xl border p-3">
            <legend className="px-1 text-sm font-medium">{t("hr.tpl.item", { n: index + 1 })}</legend>
            <Field label={t("hr.tpl.item_title")} required error={required(!item.title.trim()) ?? fieldError(error, `items.${index}.title`)}>
              {(p) => <Input {...p} maxLength={255} value={item.title} onChange={(e) => change(item.key, { title: e.target.value })} />}
            </Field>
            <Field label={t("hr.tpl.assignee")}>
              {(p) => (
                <Select {...p} value={item.assignee_kind} onChange={(e) => change(item.key, { assignee_kind: e.target.value as AssigneeKind })}>
                  {ASSIGNEES.map((a) => (
                    <option key={a} value={a}>
                      {t(`hr.assignee.${a}`)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            {kind === "offboarding" && (
              <Field label={t("hr.tpl.action")} error={fieldError(error, `items.${index}.action`)}>
                {(p) => (
                  <Select {...p} value={item.action ?? ""} onChange={(e) => change(item.key, { action: (e.target.value || null) as ItemAction | null })}>
                    <option value="">{t("hr.tpl.action_none")}</option>
                    {ACTIONS.map((a) => (
                      <option key={a} value={a}>
                        {t(`hr.tpl.action.${a}`)}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            )}
            <Field label={t("hr.tpl.due")}>
              {(p) => (
                <Input
                  {...p}
                  type="number"
                  inputMode="numeric"
                  min={0}
                  max={365}
                  value={item.due_offset_days}
                  onChange={(e) => change(item.key, { due_offset_days: Math.min(365, Math.max(0, Math.trunc(Number(e.target.value) || 0))) })}
                />
              )}
            </Field>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="flex min-h-11 items-center gap-3 text-sm">
                <Checkbox checked={item.is_blocking} onChange={(e) => change(item.key, { is_blocking: e.target.checked })} />
                {t("hr.item.blocking")}
              </label>
              <div className="flex gap-2">
                <Button variant="ghost" size="icon" aria-label={t("hr.tpl.move_up", { n: index + 1 })} disabled={index === 0} onClick={() => moveUp(index)}>
                  <ArrowUp className="size-4" aria-hidden />
                </Button>
                <Button variant="ghost" size="icon" aria-label={t("hr.tpl.remove_item", { n: index + 1 })} onClick={() => setItems((list) => list.filter((i) => i.key !== item.key))}>
                  <X className="size-4" aria-hidden />
                </Button>
              </div>
            </div>
          </fieldset>
        ))}
        {submitted && !items.length && (
          <p role="alert" className="text-xs text-destructive">
            {t("hr.tpl.need_items")}
          </p>
        )}
        <Button variant="secondary" onClick={() => setItems((list) => [...list, row()])}>
          <Plus className="size-4" aria-hidden />
          {t("hr.tpl.add_item")}
        </Button>
        {error && <ActionError error={error} />}
        <Actions onClose={onClose} loading={save.isPending} submit={t("common.save")} />
      </form>
    </Dialog>
  );
}

function DeleteDialog({ template, onClose, onDone }: { template: ChecklistTemplate; onClose: () => void; onDone: () => void }) {
  const remove = useMutation({
    mutationFn: () => hrApi.archiveTemplate(template.id),
    onSuccess: onDone,
    onError: (e) => {
      if (!isApiError(e)) toastError(e);
    },
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t("hr.tpl.delete_title")} description={t("hr.tpl.delete_text", { name: template.title })}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          remove.mutate();
        }}
      >
        {isApiError(remove.error) && <ActionError error={remove.error} />}
        <Actions onClose={onClose} loading={remove.isPending} destructive submit={t("hr.pos.delete")} />
      </form>
    </Dialog>
  );
}
