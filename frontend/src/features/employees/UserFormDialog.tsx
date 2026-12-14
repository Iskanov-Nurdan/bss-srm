import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { rolesApi, usersApi } from "@/api/endpoints";
import { workforceApi } from "@/api/workforce";
import { ROLE_CODES, type RoleCode, type UserDetail } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { UserIdPicker } from "@/components/UserPicker";
import { applyApiErrors } from "@/lib/form";
import { useCan, useDepartments, useMe } from "@/lib/hooks";
import { t } from "@/i18n";

const schema = z.object({
  email: z.string().min(1, t("validation.required")).email(t("validation.email")),
  last_name: z.string().trim().min(1, t("validation.required")).max(150),
  first_name: z.string().trim().min(1, t("validation.required")).max(150),
  middle_name: z.string().max(150),
  position: z.string().max(255),
  department_id: z.string(),
  company_id: z.string(),
  branch_id: z.string(),
  manager_id: z.string().nullable(),
  role: z.enum(ROLE_CODES),
  supervised_department_ids: z.array(z.string()),
  phone: z.string().max(32),
  hire_date: z.string(),
  password: z.string(),
});
type Values = z.infer<typeof schema>;

export function UserFormDialog({ open, onOpenChange, user }: { open: boolean; onOpenChange: (o: boolean) => void; user?: UserDetail }) {
  const me = useMe();
  const qc = useQueryClient();
  const canRoles = useCan("roles.manage");
  const departments = useDepartments();
  const roles = useQuery({ queryKey: ["roles"], queryFn: rolesApi.list, enabled: open && !user, staleTime: 5 * 60_000 });
  const editing = !!user;
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => workforceApi.companies(), enabled: open, staleTime: 5 * 60_000 });
  const branches = useQuery({ queryKey: ["branches"], queryFn: () => workforceApi.branches(), enabled: open, staleTime: 5 * 60_000 });

  const {
    register,
    control,
    handleSubmit,
    setError,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(
      schema.superRefine((v, ctx) => {
        if (!editing && v.password && v.password.length < 8) ctx.addIssue({ code: "custom", path: ["password"], message: t("validation.password_min") });
      }),
    ),
    values: {
      email: user?.email ?? "",
      last_name: user?.last_name ?? "",
      first_name: user?.first_name ?? "",
      middle_name: user?.middle_name ?? "",
      position: user?.position ?? "",
      department_id: user?.department?.id ?? "",
      company_id: user?.company?.id ?? "",
      branch_id: user?.branch?.id ?? "",
      manager_id: user?.manager?.id ?? null,
      role: (user?.role.code ?? "employee") as RoleCode,
      supervised_department_ids: user?.supervised_departments.map((d) => d.id) ?? [],
      phone: user?.phone ?? "",
      hire_date: user?.hire_date ?? "",
      password: "",
    },
  });

  // без roles.manage — только «Сотрудник» и «Наблюдатель»; с ним — роли строго ниже ранга актора
  const available = (roles.data?.roles ?? []).filter((r) => (canRoles ? me.role.code === "super_admin" || r.rank < me.role_rank : r.code === "employee" || r.code === "observer"));
  const roleOptions = available.length ? available.map((r) => ({ code: r.code, name: r.name })) : ROLE_CODES.filter((c) => canRoles || c === "employee" || c === "observer").map((c) => ({ code: c, name: t(`role.${c}`) }));
  const myDepts = (departments.data ?? []).filter((d) => me.visible_department_ids.includes(d.id));

  const companyId = useWatch({ control, name: "company_id" });
  // неактивные скрыты, но уже назначенное значение остаётся в списке
  const companyOptions = (companies.data ?? []).filter((c) => c.is_active || c.id === user?.company?.id);
  const branchOptions = (branches.data ?? []).filter((b) => b.company.id === companyId && (b.is_active || b.id === user?.branch?.id));

  const onSubmit = async (v: Values) => {
    try {
      if (editing) {
        const res = await usersApi.patch(user.id, {
          email: v.email,
          first_name: v.first_name.trim(),
          last_name: v.last_name.trim(),
          middle_name: v.middle_name.trim() || null,
          position: v.position.trim() || null,
          department_id: v.department_id || null,
          company_id: v.company_id || null,
          branch_id: v.branch_id || null,
          manager_id: v.manager_id,
          phone: v.phone.trim() || null,
          hire_date: v.hire_date || null,
        });
        if (res.warnings?.includes("department_head_cleared")) toast.warning(t("dept.head_cleared"));
      } else {
        await usersApi.create({
          email: v.email,
          first_name: v.first_name.trim(),
          last_name: v.last_name.trim(),
          middle_name: v.middle_name.trim() || null,
          position: v.position.trim() || null,
          department_id: v.department_id || null,
          company_id: v.company_id || null,
          branch_id: v.branch_id || null,
          manager_id: v.manager_id,
          role: v.role,
          supervised_department_ids: canRoles ? v.supervised_department_ids : [],
          phone: v.phone.trim() || null,
          hire_date: v.hire_date || null,
          // без пароля сотруднику уходит приглашение (§5.7a)
          ...(v.password ? { password: v.password } : {}),
        });
      }
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["users"] });
      void qc.invalidateQueries({ queryKey: ["user"] });
      void qc.invalidateQueries({ queryKey: ["departments"] });
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={editing ? t("emp.edit") : t("emp.create")} className="max-w-2xl">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={t("emp.last_name")} required error={errors.last_name?.message}>
            {(p) => <Input {...p} {...register("last_name")} />}
          </Field>
          <Field label={t("emp.first_name")} required error={errors.first_name?.message}>
            {(p) => <Input {...p} {...register("first_name")} />}
          </Field>
          <Field label={t("emp.middle_name")} error={errors.middle_name?.message}>
            {(p) => <Input {...p} {...register("middle_name")} />}
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("auth.email")} required error={errors.email?.message}>
            {(p) => <Input {...p} type="email" {...register("email")} />}
          </Field>
          <Field label={t("emp.phone")} error={errors.phone?.message}>
            {(p) => <Input {...p} type="tel" {...register("phone")} />}
          </Field>
          <Field label={t("emp.position")} error={errors.position?.message}>
            {(p) => <Input {...p} {...register("position")} />}
          </Field>
          <Field label={t("emp.hire_date")} error={errors.hire_date?.message}>
            {(p) => <Input {...p} type="date" {...register("hire_date")} />}
          </Field>
          <Field label={t("task.department")} error={errors.department_id?.message}>
            {(p) => (
              <Select {...p} {...register("department_id")}>
                <option value="">—</option>
                {myDepts.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("emp.company")} error={errors.company_id?.message}>
            {(p) => (
              <Select {...p} {...register("company_id", { onChange: () => setValue("branch_id", "") })}>
                <option value="">—</option>
                {companyOptions.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("emp.branch")} error={errors.branch_id?.message}>
            {(p) => (
              <Select {...p} {...register("branch_id")} disabled={!companyId}>
                <option value="">—</option>
                {branchOptions.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("emp.manager")} error={errors.manager_id?.message}>
            {(p) => (
              <Controller control={control} name="manager_id" render={({ field }) => <UserIdPicker id={p.id} aria-invalid={p["aria-invalid"]} value={field.value ? [field.value] : []} onChange={(ids) => field.onChange(ids[0] ?? null)} known={user?.manager ? [user.manager] : []} />} />
            )}
          </Field>
        </div>
        {!editing && (
          <>
            <Field label={t("emp.role")} error={errors.role?.message} hint={!canRoles ? t("emp.role_limited") : undefined}>
              {(p) => (
                <Select {...p} {...register("role")}>
                  {roleOptions.map((r) => (
                    <option key={r.code} value={r.code}>
                      {r.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            {canRoles && (
              <fieldset>
                <legend className="mb-1.5 text-sm font-medium">{t("emp.supervised")}</legend>
                <Controller
                  control={control}
                  name="supervised_department_ids"
                  render={({ field }) => (
                    <div className="flex flex-wrap gap-3">
                      {myDepts.map((d) => (
                        <label key={d.id} className="flex items-center gap-2 text-sm">
                          <Checkbox
                            checked={field.value.includes(d.id)}
                            onChange={(e) => field.onChange(e.target.checked ? [...field.value, d.id] : field.value.filter((x) => x !== d.id))}
                          />
                          {d.name}
                        </label>
                      ))}
                    </div>
                  )}
                />
              </fieldset>
            )}
            <Field label={t("emp.password_optional")} error={errors.password?.message} hint={t("emp.password_optional_hint")}>
              {(p) => <Input {...p} type="password" autoComplete="new-password" {...register("password")} />}
            </Field>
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
