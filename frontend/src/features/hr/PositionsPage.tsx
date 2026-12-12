import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus, Trash2, UserMinus, UserPlus } from "lucide-react";
import { isApiError } from "@/api/errors";
import { hrApi, type Position, type PositionWrite } from "@/api/hr";
import type { Department, UserShort } from "@/api/types";
import { workforceApi, type Company } from "@/api/workforce";
import { usePageAction } from "@/app/pageAction";
import { UserPicker } from "@/components/UserPicker";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { toastError } from "@/lib/form";
import { useCan, useDepartments, useDocumentTitle, useMe, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";
import { ActionError } from "./errors";
import { Actions, fieldError } from "./form";

const PAGE_SIZE = 25;
const DEFAULTS = { department: "", state: "active", page: "1" };

type Open =
  | { type: "create" }
  | { type: "edit" | "assign" | "unassign" | "delete"; position: Position }
  | null;

function useCompanies() {
  return useQuery({ queryKey: ["companies", "active"], queryFn: () => workforceApi.companies({ is_active: true }), staleTime: 60_000 });
}

export default function PositionsPage() {
  useDocumentTitle(t("hr.pos.title"));
  const me = useMe();
  const qc = useQueryClient();
  const canCreate = useCan("hr.positions.create");
  const canUpdate = useCan("hr.positions.update");
  const canArchive = useCan("hr.positions.archive");
  const url = useUrlState(DEFAULTS);
  const department = url.get("department");
  const state = url.get("state");
  const page = Math.max(1, Number(url.get("page")) || 1);
  const [open, setOpen] = useState<Open>(null);

  const all = useDepartments();
  const companies = useCompanies();
  // создавать должности может только тот, кто видит всю организацию (§21): у HR visible_department_ids пуст
  const departments = (all.data ?? []).filter((d) => canCreate || me.visible_department_ids.includes(d.id));

  const q = useQuery({
    queryKey: ["positions", department, state, page],
    queryFn: () =>
      hrApi.positions({
        department_id: department || undefined,
        is_active: state === "active" ? true : state === "inactive" ? false : undefined,
        page,
        page_size: PAGE_SIZE,
      }),
  });
  usePageAction(canCreate ? { icon: Plus, label: t("hr.pos.add"), onClick: () => setOpen({ type: "create" }) } : null);

  const close = () => setOpen(null);
  const done = (message: string) => {
    toast.success(message);
    void qc.invalidateQueries({ queryKey: ["positions"] });
    close();
  };
  const place = (p: Position) =>
    [
      p.department_id ? (all.data?.find((d) => d.id === p.department_id)?.name ?? "—") : t("hr.pos.no_department"),
      p.company_id ? companies.data?.find((c) => c.id === p.company_id)?.name : null,
    ]
      .filter(Boolean)
      .join(" · ");

  return (
    <div className="space-y-4">
      <PageHeader
        title={t("hr.pos.title")}
        description={t("hr.pos.description")}
        actions={
          canCreate && (
            <Button className="max-md:hidden" onClick={() => setOpen({ type: "create" })}>
              <Plus className="size-4" aria-hidden />
              {t("hr.pos.add")}
            </Button>
          )
        }
      />
      <div className="grid gap-2 sm:flex sm:flex-wrap">
        {departments.length > 0 && (
          <Select aria-label={t("hr.pos.department")} className="sm:w-60" value={department} onChange={(e) => url.set({ department: e.target.value })}>
            <option value="">{t("hr.pos.all_departments")}</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
        )}
        <Select aria-label={t("hr.pos.state")} className="sm:w-52" value={state} onChange={(e) => url.set({ state: e.target.value })}>
          <option value="active">{t("hr.pos.active")}</option>
          <option value="inactive">{t("hr.pos.inactive")}</option>
          <option value="all">{t("hr.pos.all_states")}</option>
        </Select>
      </div>
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data &&
        (q.data.results.length === 0 ? (
          <Card>
            <EmptyState title={t("hr.pos.empty")} />
          </Card>
        ) : (
          <ul className="grid gap-3 xl:grid-cols-2">
            {q.data.results.map((p) => (
              <li key={p.id} className="min-w-0">
                <Card className="h-full space-y-2 p-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge>{t("hr.pos.filled", { filled: p.filled, headcount: p.headcount })}</Badge>
                    {p.filled > p.headcount && <Badge className="bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200">{t("hr.pos.over")}</Badge>}
                    {!p.is_active && <Badge className="bg-muted text-muted-foreground">{t("hr.pos.inactive_badge")}</Badge>}
                  </div>
                  <h2 className="font-medium [overflow-wrap:anywhere]">{p.title}</h2>
                  <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">{place(p)}</p>
                  {p.note && <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-line text-muted-foreground">{p.note}</p>}
                  {(canUpdate || canArchive) && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {canUpdate && p.is_active && (
                        <Button variant="secondary" size="sm" onClick={() => setOpen({ type: "assign", position: p })}>
                          <UserPlus className="size-4" aria-hidden />
                          {t("hr.pos.assign")}
                        </Button>
                      )}
                      {canUpdate && p.filled > 0 && (
                        <Button variant="outline" size="sm" onClick={() => setOpen({ type: "unassign", position: p })}>
                          <UserMinus className="size-4" aria-hidden />
                          {t("hr.pos.unassign")}
                        </Button>
                      )}
                      {canUpdate && (
                        <Button variant="outline" size="sm" onClick={() => setOpen({ type: "edit", position: p })}>
                          <Pencil className="size-4" aria-hidden />
                          {t("common.change")}
                        </Button>
                      )}
                      {canArchive && (
                        <Button variant="ghost" size="sm" onClick={() => setOpen({ type: "delete", position: p })}>
                          <Trash2 className="size-4" aria-hidden />
                          {t("hr.pos.delete")}
                        </Button>
                      )}
                    </div>
                  )}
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
        <PositionDialog
          position={open.type === "edit" ? open.position : null}
          departments={departments.filter((d) => d.is_active)}
          companies={companies.data ?? []}
          onClose={close}
          onSaved={() => done(t("common.saved"))}
        />
      )}
      {(open?.type === "assign" || open?.type === "unassign") && (
        <HolderDialog mode={open.type} position={open.position} onClose={close} onDone={done} />
      )}
      {open?.type === "delete" && <DeleteDialog position={open.position} onClose={close} onDone={() => done(t("hr.pos.deleted"))} />}
    </div>
  );
}

const nonApiToast = (e: unknown) => {
  if (!isApiError(e)) toastError(e);
};

function PositionDialog({ position, departments, companies, onClose, onSaved }: { position: Position | null; departments: Department[]; companies: Company[]; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(position?.title ?? "");
  const [companyId, setCompanyId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [headcount, setHeadcount] = useState(String(position?.headcount ?? 1));
  const [note, setNote] = useState(position?.note ?? "");
  const [active, setActive] = useState(position?.is_active ?? true);
  const [submitted, setSubmitted] = useState(false);
  const count = Number(headcount);
  const badCount = !Number.isInteger(count) || count < 1 || count > 1000;
  const save = useMutation({
    mutationFn: () => {
      const body: PositionWrite = { title: title.trim(), headcount: count, note: note.trim() };
      // компанию и отдел после создания менять нельзя (§21)
      if (position) return hrApi.patchPosition(position.id, { ...body, is_active: active });
      return hrApi.createPosition({ ...body, company_id: companyId || undefined, department_id: departmentId || undefined });
    },
    onSuccess: onSaved,
    onError: nonApiToast,
  });
  const error = isApiError(save.error) ? save.error : null;

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={position ? t("hr.pos.edit") : t("hr.pos.add")}>
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(true);
          if (!title.trim() || badCount) return;
          save.mutate();
        }}
      >
        <Field label={t("hr.pos.name")} required error={submitted && !title.trim() ? t("validation.required") : fieldError(error, "title")}>
          {(p) => <Input {...p} maxLength={150} value={title} onChange={(e) => setTitle(e.target.value)} />}
        </Field>
        {!position && (
          <>
            <Field label={t("hr.pos.department")} error={fieldError(error, "department_id")}>
              {(p) => (
                <Select {...p} value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
                  <option value="">{t("hr.pos.no_department")}</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            {companies.length > 0 && (
              <Field label={t("hr.pos.company")} error={fieldError(error, "company_id")}>
                {(p) => (
                  <Select {...p} value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
                    <option value="">{t("hr.pos.no_company")}</option>
                    {companies.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            )}
          </>
        )}
        <Field label={t("hr.pos.headcount")} required error={badCount ? t("hr.pos.headcount_range") : fieldError(error, "headcount")}>
          {(p) => <Input {...p} type="number" inputMode="numeric" min={1} max={1000} value={headcount} onChange={(e) => setHeadcount(e.target.value)} />}
        </Field>
        <Field label={t("hr.note")}>
          {(p) => <Textarea {...p} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
        {position && (
          <label className="flex min-h-11 items-center gap-3 text-sm">
            <Checkbox checked={active} onChange={(e) => setActive(e.target.checked)} />
            {t("hr.pos.is_active")}
          </label>
        )}
        {error && <ActionError error={error} />}
        <Actions onClose={onClose} loading={save.isPending} submit={t("common.save")} />
      </form>
    </Dialog>
  );
}

function HolderDialog({ mode, position, onClose, onDone }: { mode: "assign" | "unassign"; position: Position; onClose: () => void; onDone: (message: string) => void }) {
  const [users, setUsers] = useState<UserShort[]>([]);
  const [submitted, setSubmitted] = useState(false);
  const save = useMutation({
    mutationFn: async () => {
      if (mode === "unassign") {
        await hrApi.unassignPosition(position.id, users[0].id);
        return t("hr.pos.unassigned");
      }
      const res = await hrApi.assignPosition(position.id, users[0].id);
      return res.warnings?.includes("over_headcount") ? t("hr.pos.over_warning") : t("hr.pos.assigned");
    },
    onSuccess: onDone,
    onError: nonApiToast,
  });
  const error = isApiError(save.error) ? save.error : null;
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t(`hr.pos.${mode}_title`)}
      description={mode === "unassign" ? t("hr.pos.unassign_hint") : position.title}
    >
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(true);
          if (users.length) save.mutate();
        }}
      >
        <Field label={t("hr.employee")} required error={submitted && !users.length ? t("validation.required") : fieldError(error, "user_id")}>
          {(p) => <UserPicker {...p} value={users} onChange={setUsers} department={position.department_id ?? undefined} />}
        </Field>
        {error && <ActionError error={error} />}
        <Actions onClose={onClose} loading={save.isPending} submit={t(`hr.pos.${mode}`)} />
      </form>
    </Dialog>
  );
}

function DeleteDialog({ position, onClose, onDone }: { position: Position; onClose: () => void; onDone: () => void }) {
  const remove = useMutation({ mutationFn: () => hrApi.archivePosition(position.id), onSuccess: onDone, onError: nonApiToast });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t("hr.pos.delete_title")} description={t("hr.pos.delete_text", { name: position.title })}>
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
