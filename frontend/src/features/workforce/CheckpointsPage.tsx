import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { KeyRound, MapPin, Pencil, Plus, QrCode as QrIcon } from "lucide-react";
import { workforceApi, type Checkpoint } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ConfirmDialog } from "@/components/dialogs";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { applyApiErrors, toastError } from "@/lib/form";
import { useCan, useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";
import { useBranches } from "./common";

const coord = (min: number, max: number) =>
  z
    .string()
    .trim()
    .refine(
      (v) => v === "" || (!Number.isNaN(Number(v)) && Number(v) >= min && Number(v) <= max),
      `${min}…${max}`,
    );

const schema = z.object({
  branch_id: z.string().min(1, t("validation.required")),
  name: z.string().trim().min(1, t("validation.required")).max(150),
  latitude: coord(-90, 90),
  longitude: coord(-180, 180),
  radius_m: z.coerce.number().int().min(20).max(5000),
  is_active: z.boolean(),
});
type Values = z.input<typeof schema>;
type Parsed = z.output<typeof schema>;

function CheckpointDialog({
  cp,
  open,
  onOpenChange,
}: {
  cp?: Checkpoint;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const branches = useBranches();
  const { register, handleSubmit, setError, formState } = useForm<Values, unknown, Parsed>({
    resolver: zodResolver(schema),
    values: {
      branch_id: cp?.branch.id ?? branches.data?.[0]?.id ?? "",
      name: cp?.name ?? "",
      latitude: cp?.latitude != null ? String(cp.latitude) : "",
      longitude: cp?.longitude != null ? String(cp.longitude) : "",
      radius_m: cp?.radius_m ?? 150,
      is_active: cp?.is_active ?? true,
    },
  });
  const e = formState.errors;
  const submit = async (v: Parsed) => {
    const body = {
      ...v,
      latitude: v.latitude === "" ? null : Number(v.latitude),
      longitude: v.longitude === "" ? null : Number(v.longitude),
    };
    try {
      if (cp) await workforceApi.patchCheckpoint(cp.id, body);
      else await workforceApi.createCheckpoint(body);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["checkpoints"] });
      onOpenChange(false);
    } catch (err) {
      applyApiErrors<Values>(err, setError);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={cp ? t("cp.edit") : t("cp.create")}>
      <form onSubmit={handleSubmit(submit)} noValidate className="space-y-4">
        <Field label={t("wf.branch")} required error={e.branch_id?.message}>
          {(p) => (
            <Select {...p} {...register("branch_id")}>
              {branches.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("cp.name")} required error={e.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("cp.lat")} error={e.latitude?.message}>
            {(p) => <Input {...p} inputMode="decimal" placeholder="42.8746" {...register("latitude")} />}
          </Field>
          <Field label={t("cp.lon")} error={e.longitude?.message}>
            {(p) => <Input {...p} inputMode="decimal" placeholder="74.6120" {...register("longitude")} />}
          </Field>
        </div>
        <Field label={t("cp.radius")} error={e.radius_m?.message} hint={t("cp.radius_hint")}>
          {(p) => <Input {...p} type="number" min={20} max={5000} {...register("radius_m")} />}
        </Field>
        {cp && (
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
            {cp ? t("wf.save") : t("wf.create")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export default function CheckpointsPage() {
  useDocumentTitle(t("nav.checkpoints"));
  const qc = useQueryClient();
  const canDisplay = useCan("checkpoints.display");
  const branches = useBranches();
  const [editing, setEditing] = useState<Checkpoint | "new" | null>(null);
  const [rotating, setRotating] = useState<Checkpoint | null>(null);
  const canCreate = !!branches.data?.length;
  usePageAction(canCreate ? { icon: Plus, label: t("cp.create"), onClick: () => setEditing("new") } : null);
  const q = useQuery({ queryKey: ["checkpoints"], queryFn: () => workforceApi.checkpoints() });
  const rotate = useMutation({
    mutationFn: (id: string) => workforceApi.rotateCheckpoint(id),
    onSuccess: () => {
      toast.success(t("cp.rotated"));
      setRotating(null);
      void qc.invalidateQueries({ queryKey: ["checkpoint-qr"] });
    },
    onError: toastError,
  });
  return (
    <div>
      <PageHeader
        title={t("nav.checkpoints")}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden />
              {t("cp.create")}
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
          <EmptyState title={t("cp.empty")} description={canCreate ? undefined : t("cp.need_branch")} />
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {q.data?.map((c) => (
          <Card key={c.id} className="flex flex-col gap-3 p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-lg font-semibold">{c.name}</p>
                <p className="truncate text-sm text-muted-foreground">{c.branch.name}</p>
              </div>
              <Badge
                className={
                  c.is_active ? "border-success/30 bg-success/12 text-success" : "text-muted-foreground"
                }
              >
                {c.is_active ? t("wf.active") : t("wf.inactive")}
              </Badge>
            </div>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <MapPin className="size-3.5 shrink-0" aria-hidden />
              {c.latitude != null && c.longitude != null
                ? `${c.latitude}, ${c.longitude} · ${c.radius_m} м`
                : "—"}
            </p>
            <div className="mt-auto flex flex-wrap gap-2 border-t pt-3">
              <Button variant="ghost" size="sm" onClick={() => setEditing(c)}>
                <Pencil className="size-4" aria-hidden />
                {t("wf.edit")}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setRotating(c)}>
                <KeyRound className="size-4" aria-hidden />
                {t("cp.rotate")}
              </Button>
              {canDisplay && c.is_active && (
                <Link
                  to={`/work/qr?point=${c.id}`}
                  className="inline-flex h-9 items-center gap-1.5 rounded-full px-4 text-sm font-medium text-primary hover:bg-primary-soft/70 max-md:h-11"
                >
                  <QrIcon className="size-4" aria-hidden />
                  {t("cp.show_qr")}
                </Link>
              )}
            </div>
          </Card>
        ))}
      </div>
      <CheckpointDialog
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        cp={editing && editing !== "new" ? editing : undefined}
      />
      <ConfirmDialog
        open={!!rotating}
        onOpenChange={(o) => !o && setRotating(null)}
        title={t("cp.rotate")}
        description={t("cp.rotate_confirm")}
        destructive
        loading={rotate.isPending}
        onConfirm={() => rotating && rotate.mutate(rotating.id)}
      />
    </div>
  );
}
