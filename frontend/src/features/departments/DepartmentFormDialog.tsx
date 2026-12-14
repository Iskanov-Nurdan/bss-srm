import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { departmentsApi } from "@/api/endpoints";
import type { Department } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input } from "@/components/ui/form";
import { UserIdPicker } from "@/components/UserPicker";
import { applyApiErrors } from "@/lib/form";
import { t } from "@/i18n";

const schema = z.object({
  name: z.string().trim().min(1, t("validation.required")).max(255, t("validation.max_255")),
  code: z.string().trim().min(1, t("validation.required")).regex(/^[a-z0-9_-]+$/i, t("dept.code_format")),
  head_id: z.string().nullable(),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

export function DepartmentFormDialog({ open, onOpenChange, department }: { open: boolean; onOpenChange: (o: boolean) => void; department?: Department }) {
  const qc = useQueryClient();
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: { name: department?.name ?? "", code: department?.code ?? "", head_id: department?.head?.id ?? null, is_active: department?.is_active ?? true },
  });

  const onSubmit = async (v: Values) => {
    try {
      const res = department
        ? await departmentsApi.patch(department.id, { name: v.name.trim(), head_id: v.head_id, is_active: v.is_active })
        : await departmentsApi.create({ name: v.name.trim(), code: v.code.trim().toLowerCase(), head_id: null });
      if (res.warnings?.includes("department_head_cleared")) toast.warning(t("dept.head_cleared"));
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["departments"] });
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={department ? t("dept.edit") : t("dept.create")}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Field label={t("dept.name")} required error={errors.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <Field label={t("dept.code")} required error={errors.code?.message} hint={department ? t("dept.code_readonly") : t("dept.code_hint")}>
          {(p) => <Input {...p} {...register("code")} disabled={!!department} />}
        </Field>
        {department && (
          <>
            <Field label={t("dept.head")} error={errors.head_id?.message} hint={t("dept.head_hint")}>
              {(p) => (
                <Controller
                  control={control}
                  name="head_id"
                  render={({ field }) => (
                    <UserIdPicker id={p.id} aria-invalid={p["aria-invalid"]} department={department.id} value={field.value ? [field.value] : []} onChange={(ids) => field.onChange(ids[0] ?? null)} known={department.head ? [department.head] : []} />
                  )}
                />
              )}
            </Field>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox {...register("is_active")} />
              {t("dept.active")}
            </label>
          </>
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
