import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { MapPin, Pencil, Plus, Users } from "lucide-react";
import { workforceApi, type Branch } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { applyApiErrors } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

const schema = z.object({
  company_id: z.string().min(1, t("validation.required")),
  name: z.string().trim().min(1, t("validation.required")).max(150),
  address: z.string().trim().max(255),
  timezone: z.string().trim().max(64),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

function BranchDialog({
  branch,
  open,
  onOpenChange,
}: {
  branch?: Branch;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => workforceApi.companies() });
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      company_id: branch?.company.id ?? companies.data?.find((c) => c.is_active)?.id ?? "",
      name: branch?.name ?? "",
      address: branch?.address ?? "",
      timezone: branch?.timezone ?? "",
      is_active: branch?.is_active ?? true,
    },
  });
  const e = formState.errors;
  const submit = async (v: Values) => {
    const body = { ...v, timezone: v.timezone || null };
    try {
      if (branch) await workforceApi.patchBranch(branch.id, body);
      else await workforceApi.createBranch(body);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["branches"] });
      void qc.invalidateQueries({ queryKey: ["companies"] });
      onOpenChange(false);
    } catch (err) {
      applyApiErrors<Values>(err, setError);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={branch ? t("branch.edit") : t("branch.create")}>
      <form onSubmit={handleSubmit(submit)} noValidate className="space-y-4">
        <Field label={t("branch.company")} required error={e.company_id?.message}>
          {(p) => (
            <Select {...p} {...register("company_id")}>
              <option value="">—</option>
              {companies.data?.map((c) => (
                <option key={c.id} value={c.id} disabled={!c.is_active}>
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("company.name")} required error={e.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <Field label={t("branch.address")} error={e.address?.message}>
          {(p) => <Input {...p} {...register("address")} />}
        </Field>
        <Field label={t("branch.timezone")} error={e.timezone?.message} hint={t("branch.timezone_hint")}>
          {(p) => <Input {...p} placeholder="Asia/Bishkek" {...register("timezone")} />}
        </Field>
        {branch && (
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <Checkbox {...register("is_active")} />
            {t("wf.is_active")}
          </label>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={formState.isSubmitting}>
            {branch ? t("wf.save") : t("wf.create")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export default function BranchesPage() {
  useDocumentTitle(t("nav.branches"));
  const [editing, setEditing] = useState<Branch | "new" | null>(null);
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => workforceApi.companies() });
  const canCreate = !!companies.data?.some((c) => c.is_active);
  usePageAction(
    canCreate ? { icon: Plus, label: t("branch.create"), onClick: () => setEditing("new") } : null,
  );
  const q = useQuery({ queryKey: ["branches", "all"], queryFn: () => workforceApi.branches() });
  return (
    <div>
      <PageHeader
        title={t("nav.branches")}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden />
              {t("branch.create")}
            </Button>
          )
        }
      />
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data?.length === 0 && (
        <Card>
          <EmptyState
            title={t("branch.empty")}
            description={canCreate ? undefined : t("branch.need_company")}
          />
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {q.data?.map((b) => (
          <Card key={b.id} className="flex items-start justify-between gap-3 p-5">
            <div className="min-w-0 space-y-1.5">
              <p className="truncate text-lg font-semibold">{b.name}</p>
              <p className="truncate text-sm text-muted-foreground">{b.company.name}</p>
              {b.address && (
                <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <MapPin className="size-3.5 shrink-0" aria-hidden />
                  <span className="truncate">{b.address}</span>
                </p>
              )}
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Users className="size-3.5" aria-hidden />
                {t("branch.employees")}: {b.employees_count ?? "—"}
                {b.timezone ? ` · ${b.timezone}` : ""}
              </p>
              {!b.is_active && <Badge className="text-muted-foreground">{t("wf.inactive")}</Badge>}
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label={`${t("wf.edit")}: ${b.name}`}
              onClick={() => setEditing(b)}
            >
              <Pencil className="size-4" aria-hidden />
            </Button>
          </Card>
        ))}
      </div>
      <BranchDialog
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        branch={editing && editing !== "new" ? editing : undefined}
      />
    </div>
  );
}
