import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus } from "lucide-react";
import { workforceApi, type Company } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { applyApiErrors } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

const schema = z.object({
  name: z.string().trim().min(1, t("validation.required")).max(255),
  legal_name: z.string().trim().max(255),
  inn: z
    .string()
    .trim()
    .regex(/^(\d{14})?$/, t("company.inn_hint")),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

function CompanyDialog({
  company,
  open,
  onOpenChange,
}: {
  company?: Company;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      name: company?.name ?? "",
      legal_name: company?.legal_name ?? "",
      inn: company?.inn ?? "",
      is_active: company?.is_active ?? true,
    },
  });
  const e = formState.errors;
  const submit = async (v: Values) => {
    try {
      if (company) await workforceApi.patchCompany(company.id, v);
      else await workforceApi.createCompany(v);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["companies"] });
      onOpenChange(false);
    } catch (err) {
      applyApiErrors<Values>(err, setError);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={company ? t("company.edit") : t("company.create")}>
      <form onSubmit={handleSubmit(submit)} noValidate className="space-y-4">
        <Field label={t("company.name")} required error={e.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <Field label={t("company.legal_name")} error={e.legal_name?.message}>
          {(p) => <Input {...p} {...register("legal_name")} />}
        </Field>
        <Field label={t("company.inn")} error={e.inn?.message} hint={t("company.inn_hint")}>
          {(p) => <Input {...p} inputMode="numeric" maxLength={14} {...register("inn")} />}
        </Field>
        {company && (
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
            {company ? t("wf.save") : t("wf.create")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export default function CompaniesPage() {
  useDocumentTitle(t("nav.companies"));
  const [editing, setEditing] = useState<Company | "new" | null>(null);
  usePageAction({ icon: Plus, label: t("company.create"), onClick: () => setEditing("new") });
  const q = useQuery({ queryKey: ["companies"], queryFn: () => workforceApi.companies() });
  return (
    <div>
      <PageHeader
        title={t("nav.companies")}
        actions={
          <Button className="max-md:hidden!" onClick={() => setEditing("new")}>
            <Plus className="size-4" aria-hidden />
            {t("company.create")}
          </Button>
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
          <EmptyState title={t("company.empty")} />
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {q.data?.map((c) => (
          <Card key={c.id} className="flex items-start justify-between gap-3 p-5">
            <div className="min-w-0 space-y-1">
              <p className="truncate text-lg font-semibold">{c.name}</p>
              {c.legal_name && <p className="truncate text-sm text-muted-foreground">{c.legal_name}</p>}
              <p className="text-xs text-muted-foreground">
                {c.inn ? `${t("company.inn")}: ${c.inn} · ` : ""}
                {t("company.branches")}: {c.branches_count}
              </p>
              {!c.is_active && <Badge className="text-muted-foreground">{t("wf.inactive")}</Badge>}
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label={`${t("wf.edit")}: ${c.name}`}
              onClick={() => setEditing(c)}
            >
              <Pencil className="size-4" aria-hidden />
            </Button>
          </Card>
        ))}
      </div>
      <CompanyDialog
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        company={editing && editing !== "new" ? editing : undefined}
      />
    </div>
  );
}
