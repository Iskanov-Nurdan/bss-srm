import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowLeft, KeyRound, Pencil, Plus, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { categoriesApi } from "@/api/endpoints";
import { ACCESS_LEVELS, CONFIDENTIALITIES, type AccessLevel, type Category, type Confidentiality } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { UserIdPicker } from "@/components/UserPicker";
import { applyApiErrors } from "@/lib/form";
import { useCan, useDepartments, useDocumentTitle } from "@/lib/hooks";
import { ConfidentialityBadge } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  name: z.string().trim().min(1, t("validation.required")).max(255),
  code: z.string().trim().min(1, t("validation.required")).regex(/^[a-z0-9_]+$/i, t("cat.code_format")),
  department_id: z.string(),
  default_confidentiality: z.enum(CONFIDENTIALITIES),
  sort_order: z.string().regex(/^\d*$/, t("validation.number")),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

function CategoryDialog({ open, onOpenChange, category }: { open: boolean; onOpenChange: (o: boolean) => void; category?: Category }) {
  const qc = useQueryClient();
  const depts = useDepartments();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      name: category?.name ?? "",
      code: category?.code ?? "",
      department_id: category?.department?.id ?? "",
      default_confidentiality: (category?.default_confidentiality ?? "department") as Confidentiality,
      sort_order: String(category?.sort_order ?? 100),
      is_active: category?.is_active ?? true,
    },
  });
  const onSubmit = async (v: Values) => {
    try {
      if (category)
        await categoriesApi.patch(category.id, {
          name: v.name.trim(),
          default_confidentiality: v.default_confidentiality,
          is_active: v.is_active,
          sort_order: Number(v.sort_order || 0),
        });
      else
        await categoriesApi.create({
          name: v.name.trim(),
          code: v.code.trim().toLowerCase(),
          department_id: v.department_id || null,
          default_confidentiality: v.default_confidentiality,
          sort_order: Number(v.sort_order || 0),
        });
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["categories"] });
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={category ? t("cat.edit") : t("cat.create")}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Field label={t("dept.name")} required error={errors.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("dept.code")} required error={errors.code?.message} hint={category ? t("dept.code_readonly") : undefined}>
            {(p) => <Input {...p} {...register("code")} disabled={!!category} />}
          </Field>
          <Field label={t("task.department")} error={errors.department_id?.message} hint={category ? t("dept.code_readonly") : t("cat.dept_hint")}>
            {(p) => (
              <Select {...p} {...register("department_id")} disabled={!!category}>
                <option value="">{t("cat.common")}</option>
                {depts.data?.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("cat.default_conf")} error={errors.default_confidentiality?.message} hint={t("cat.default_conf_hint")}>
            {(p) => (
              <Select {...p} {...register("default_confidentiality")}>
                {CONFIDENTIALITIES.map((c) => (
                  <option key={c} value={c}>
                    {t(`conf.${c}`)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("cat.sort")} error={errors.sort_order?.message}>
            {(p) => <Input {...p} inputMode="numeric" {...register("sort_order")} />}
          </Field>
        </div>
        {category && (
          <label className="flex items-center gap-2 text-sm">
            <Checkbox {...register("is_active")} />
            {t("dept.active")}
          </label>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {t("common.save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

type GrantRow = { key: string; user_id?: string; department_id?: string; level: AccessLevel };

function GrantsDialog({ category, open, onOpenChange }: { category: Category; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const depts = useDepartments();
  const [rows, setRows] = useState<GrantRow[] | null>(null);
  const q = useQuery({ queryKey: ["categories", category.id, "access"], queryFn: () => categoriesApi.access(category.id), enabled: open });
  const known = useMemo(() => q.data?.grants.flatMap((g) => (g.user ? [g.user] : [])) ?? [], [q.data]);
  const current: GrantRow[] =
    rows ?? q.data?.grants.map((g) => ({ key: g.id, user_id: g.user?.id, department_id: g.department?.id, level: g.level })) ?? [];

  const save = useMutation({
    mutationFn: () =>
      categoriesApi.putAccess(category.id, {
        grants: current.map((r) => (r.user_id ? { user_id: r.user_id, level: r.level } : { department_id: r.department_id!, level: r.level })),
      }),
    onSuccess: () => {
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["categories", category.id, "access"] });
      onOpenChange(false);
      setRows(null);
    },
    onError: (e) => applyApiErrors(e),
  });
  const update = (key: string, patch: Partial<GrantRow>) => setRows(current.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  const complete = current.every((r) => r.user_id || r.department_id);

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        onOpenChange(o);
        if (!o) setRows(null);
      }}
      title={t("cat.access_title", { name: category.name })}
      description={t("cat.access_hint")}
      className="max-w-2xl"
    >
      {q.isLoading && <Skeleton className="h-24" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && (
        <div className="space-y-3">
          {current.length === 0 && <p className="text-sm text-muted-foreground">{t("cat.no_grants")}</p>}
          {current.map((r) => (
            <div key={r.key} className="flex flex-wrap items-start gap-2 rounded-control border p-2.5">
              <div className="min-w-48 flex-1">
                {r.department_id !== undefined ? (
                  <Select aria-label={t("task.department")} value={r.department_id} onChange={(e) => update(r.key, { department_id: e.target.value })}>
                    <option value="">{t("common.choose")}</option>
                    {depts.data?.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </Select>
                ) : (
                  <UserIdPicker value={r.user_id ? [r.user_id] : []} onChange={(ids) => update(r.key, { user_id: ids[0] })} known={known} />
                )}
              </div>
              <Select aria-label={t("docs.access_level")} className="w-36" value={r.level} onChange={(e) => update(r.key, { level: e.target.value as AccessLevel })}>
                {ACCESS_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {t(`level.${l}`)}
                  </option>
                ))}
              </Select>
              <Button variant="ghost" size="icon" aria-label={t("common.delete")} onClick={() => setRows(current.filter((x) => x.key !== r.key))}>
                <Trash2 className="size-4" aria-hidden />
              </Button>
            </div>
          ))}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => setRows([...current, { key: crypto.randomUUID(), user_id: "", level: "view" }])}>
              {t("cat.add_user")}
            </Button>
            <Button variant="outline" size="sm" onClick={() => setRows([...current, { key: crypto.randomUUID(), department_id: "", level: "view" }])}>
              {t("cat.add_department")}
            </Button>
          </div>
          <div className="flex flex-wrap justify-end gap-2 border-t pt-3">
            <Button variant="outline" onClick={() => onOpenChange(false)}>
              {t("common.cancel")}
            </Button>
            <Button loading={save.isPending} disabled={!complete} onClick={() => save.mutate()}>
              {t("common.save")}
            </Button>
          </div>
        </div>
      )}
    </Dialog>
  );
}

export default function CategoriesPage() {
  useDocumentTitle(t("docs.categories"));
  const canManage = useCan("documents.manage_categories");
  const canRoles = useCan("roles.manage");
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Category | "new" | null>(null);
  const [grants, setGrants] = useState<Category | null>(null);
  const q = useQuery({
    queryKey: ["categories", { showInactive }],
    queryFn: () => categoriesApi.list({ is_active: showInactive ? undefined : true, ordering: "department,sort_order,name" }),
  });

  const groups = useMemo(() => {
    const m = new Map<string, { name: string; items: Category[] }>();
    q.data?.forEach((c) => {
      const key = c.department?.id ?? "common";
      if (!m.has(key)) m.set(key, { name: c.department?.name ?? t("cat.common"), items: [] });
      m.get(key)!.items.push(c);
    });
    return [...m.values()];
  }, [q.data]);

  return (
    <div>
      <Link to="/documents" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("nav.documents")}
      </Link>
      <PageHeader
        title={t("docs.categories")}
        actions={
          <>
            {canManage && (
              <label className="flex items-center gap-2 text-sm">
                <Checkbox checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
                {t("cat.show_inactive")}
              </label>
            )}
            {canManage && (
              <Button onClick={() => setEditing("new")}>
                <Plus className="size-4" aria-hidden />
                {t("cat.create")}
              </Button>
            )}
          </>
        }
      />
      {q.isLoading && <Skeleton className="h-48" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data && q.data.length === 0 && (
        <Card>
          <EmptyState title={t("cat.empty")} />
        </Card>
      )}
      <div className="space-y-6">
        {groups.map((g) => (
          <section key={g.name} aria-label={g.name}>
            <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{g.name}</h2>
            <Card className="divide-y divide-border/50">
              {g.items.map((c) => (
                <div key={c.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <div className="min-w-0 flex-1">
                    <Link to={`/documents?category=${c.id}`} className="font-medium hover:text-primary hover:underline">
                      {c.name}
                    </Link>
                    <div className="mt-1 flex items-center gap-2">
                      <ConfidentialityBadge value={c.default_confidentiality} />
                      {!c.is_active && <Badge className="text-muted-foreground">{t("dept.inactive")}</Badge>}
                    </div>
                  </div>
                  <span className="rounded-full bg-muted px-2.5 py-0.5 text-sm font-medium tabular-nums" title={t("cat.docs_count")}>
                    {c.documents_count}
                  </span>
                  {canManage && (
                    <Button variant="ghost" size="icon" aria-label={t("cat.edit_named", { name: c.name })} onClick={() => setEditing(c)}>
                      <Pencil className="size-4" aria-hidden />
                    </Button>
                  )}
                  {(canManage || canRoles) && (
                    <Button variant="ghost" size="icon" aria-label={t("cat.access_named", { name: c.name })} onClick={() => setGrants(c)}>
                      <KeyRound className="size-4" aria-hidden />
                    </Button>
                  )}
                </div>
              ))}
            </Card>
          </section>
        ))}
      </div>
      {canManage && <CategoryDialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)} category={editing && editing !== "new" ? editing : undefined} />}
      {grants && <GrantsDialog category={grants} open onOpenChange={(o) => !o && setGrants(null)} />}
    </div>
  );
}
