import { useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { authApi, orgApi, rolesApi } from "@/api/endpoints";
import type { Organization, PermissionCode, Role } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Card, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { ChangePasswordForm } from "@/features/auth/ChangePasswordPage";
import { applyApiErrors, toastError } from "@/lib/form";
import { useCan, useDocumentTitle, useMe, useOrganization, useUrlState } from "@/lib/hooks";
import { useAuthStore } from "@/stores/auth";
import { useUiStore, type ThemeMode } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

type Tab = "profile" | "organization" | "roles";

const profileSchema = z.object({
  last_name: z.string().trim().min(1, t("validation.required")).max(150),
  first_name: z.string().trim().min(1, t("validation.required")).max(150),
  middle_name: z.string().max(150),
  phone: z.string().max(32),
  email_notifications: z.boolean(),
});
type ProfileValues = z.infer<typeof profileSchema>;

function ProfileTab() {
  const me = useMe();
  const theme = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    values: { last_name: me.last_name, first_name: me.first_name, middle_name: me.middle_name ?? "", phone: me.phone ?? "", email_notifications: me.email_notifications },
  });
  const onSubmit = async (v: ProfileValues) => {
    try {
      const updated = await authApi.patchMe({ first_name: v.first_name.trim(), last_name: v.last_name.trim(), middle_name: v.middle_name.trim() || null, phone: v.phone.trim() || null, email_notifications: v.email_notifications });
      useAuthStore.getState().setMe(updated);
      toast.success(t("common.saved"));
    } catch (e) {
      applyApiErrors<ProfileValues>(e, setError);
    }
  };
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2">
      <Card className="p-5">
        <h2 className="mb-4 text-base font-semibold">{t("settings.profile")}</h2>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("emp.last_name")} required error={errors.last_name?.message}>
              {(p) => <Input {...p} {...register("last_name")} />}
            </Field>
            <Field label={t("emp.first_name")} required error={errors.first_name?.message}>
              {(p) => <Input {...p} {...register("first_name")} />}
            </Field>
            <Field label={t("emp.middle_name")} error={errors.middle_name?.message}>
              {(p) => <Input {...p} {...register("middle_name")} />}
            </Field>
            <Field label={t("emp.phone")} error={errors.phone?.message}>
              {(p) => <Input {...p} type="tel" {...register("phone")} />}
            </Field>
          </div>
          <p className="text-sm text-muted-foreground">
            {t("auth.email")}: {me.email} · {me.role.name}
          </p>
          <label className="flex items-center gap-2 text-sm">
            <Checkbox {...register("email_notifications")} />
            {t("settings.email_notifications")}
          </label>
          <Button type="submit" loading={isSubmitting} disabled={!isDirty}>
            {t("common.save")}
          </Button>
        </form>
      </Card>
      <div className="space-y-5">
        <Card className="p-5">
          <h2 className="mb-4 text-base font-semibold">{t("settings.theme")}</h2>
          <div role="radiogroup" aria-label={t("settings.theme")} className="flex gap-2">
            {(["light", "dark", "system"] as ThemeMode[]).map((m) => (
              <button
                key={m}
                role="radio"
                aria-checked={theme === m}
                onClick={() => setTheme(m)}
                className={cn("flex-1 rounded-control border px-3 py-2 text-sm font-medium max-md:min-h-11", theme === m ? "border-primary bg-primary-soft text-primary" : "hover:bg-muted")}
              >
                {t(`theme.${m}`)}
              </button>
            ))}
          </div>
        </Card>
        <Card className="p-5">
          <h2 className="mb-4 text-base font-semibold">{t("auth.change_password")}</h2>
          <ChangePasswordForm />
        </Card>
      </div>
    </div>
  );
}

const orgSchema = z
  .object({
    name: z.string().trim().min(1, t("validation.required")).max(255),
    timezone: z.string().min(1, t("validation.required")),
    working_days: z.array(z.number()).min(1, t("settings.err_days")),
    workday_start: z.string().min(1, t("validation.required")),
    workday_end: z.string().min(1, t("validation.required")),
  })
  .refine((v) => v.workday_end > v.workday_start, { path: ["workday_end"], message: t("settings.err_hours") });
type OrgValues = z.infer<typeof orgSchema>;

const DAYS = [1, 2, 3, 4, 5, 6, 7];

function HolidaysCard() {
  const qc = useQueryClient();
  const [year, setYear] = useState(new Date().getFullYear());
  const [rows, setRows] = useState<{ date: string; name: string }[] | null>(null);
  const q = useQuery({ queryKey: ["holidays", year], queryFn: () => orgApi.holidays(year) });
  const current = rows ?? q.data?.map((h) => ({ date: h.date, name: h.name })) ?? [];
  const save = useMutation({
    mutationFn: () => orgApi.putHolidays({ year, holidays: current.filter((r) => r.date) }),
    onSuccess: () => {
      toast.success(t("common.saved"));
      setRows(null);
      void qc.invalidateQueries({ queryKey: ["holidays"] });
    },
    onError: (e) => applyApiErrors(e),
  });
  const years = [year - 1, year, year + 1];
  const dup = new Set(current.map((r) => r.date)).size !== current.length;
  const wrongYear = current.some((r) => r.date && Number(r.date.slice(0, 4)) !== year);
  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{t("settings.holidays")}</h2>
        <Select aria-label={t("settings.year")} className="w-28" value={year} onChange={(e) => { setYear(Number(e.target.value)); setRows(null); }}>
          {years.map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </Select>
      </div>
      {q.isLoading && <Skeleton className="h-20" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && (
        <div className="space-y-2">
          {current.length === 0 && <p className="text-sm text-muted-foreground">{t("settings.no_holidays")}</p>}
          {current.map((r, i) => (
            <div key={i} className="flex gap-2">
              <Input aria-label={t("settings.holiday_date")} type="date" className="w-44" value={r.date} onChange={(e) => setRows(current.map((x, j) => (j === i ? { ...x, date: e.target.value } : x)))} />
              <Input aria-label={t("settings.holiday_name")} className="flex-1" value={r.name} onChange={(e) => setRows(current.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
              <Button variant="ghost" size="icon" aria-label={t("common.delete")} onClick={() => setRows(current.filter((_, j) => j !== i))}>
                <Trash2 className="size-4" aria-hidden />
              </Button>
            </div>
          ))}
          {dup && <p role="alert" className="text-xs text-destructive">{t("settings.err_dup")}</p>}
          {wrongYear && <p role="alert" className="text-xs text-destructive">{t("settings.err_year", { year })}</p>}
          <div className="flex gap-2 pt-1">
            <Button variant="outline" size="sm" onClick={() => setRows([...current, { date: `${year}-01-01`, name: "" }])}>
              {t("settings.add_holiday")}
            </Button>
            <Button size="sm" loading={save.isPending} disabled={rows === null || dup || wrongYear || current.some((r) => !r.name.trim())} onClick={() => save.mutate()}>
              {t("common.save")}
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function OrganizationTab() {
  const org = useOrganization();
  if (org.isLoading) return <Skeleton className="h-48" />;
  if (org.isError || !org.data) return <ErrorState onRetry={() => org.refetch()} />;
  return <OrganizationForm org={org.data} />;
}

function orgFormValues(o: Organization): OrgValues {
  return { name: o.name, timezone: o.timezone, working_days: [...o.working_days], workday_start: o.workday_start.slice(0, 5), workday_end: o.workday_end.slice(0, 5) };
}

// Форма монтируется только с загруженной организацией: defaultValues заполнены с первого рендера
// (раньше `values` применялся в эффекте и working_days был undefined -> TypeError, пустая страница).
function OrganizationForm({ org }: { org: Organization }) {
  const qc = useQueryClient();
  const formValues = useMemo(() => orgFormValues(org), [org]);
  const zones: string[] = typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : ["Asia/Bishkek", "UTC"];
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<OrgValues>({
    resolver: zodResolver(orgSchema),
    defaultValues: formValues,
    values: formValues,
  });
  const onSubmit = async (v: OrgValues) => {
    try {
      const updated = await orgApi.patch({ ...v, name: v.name.trim() });
      qc.setQueryData(["organization"], updated);
      const me = await authApi.me();
      useAuthStore.getState().setMe(me);
      toast.success(t("common.saved"));
    } catch (e) {
      applyApiErrors<OrgValues>(e, setError);
    }
  };
  return (
    <div className="space-y-5">
      <Card className="p-5">
        <h2 className="mb-4 text-base font-semibold">{t("settings.org")}</h2>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("dept.name")} required error={errors.name?.message}>
              {(p) => <Input {...p} {...register("name")} />}
            </Field>
            <Field label={t("settings.timezone")} required error={errors.timezone?.message}>
              {(p) => (
                <>
                  <Input {...p} list="tz-list" {...register("timezone")} />
                  <datalist id="tz-list">
                    {zones.map((z) => (
                      <option key={z} value={z} />
                    ))}
                  </datalist>
                </>
              )}
            </Field>
            <Field label={t("settings.workday_start")} required error={errors.workday_start?.message}>
              {(p) => <Input {...p} type="time" {...register("workday_start")} />}
            </Field>
            <Field label={t("settings.workday_end")} required error={errors.workday_end?.message}>
              {(p) => <Input {...p} type="time" {...register("workday_end")} />}
            </Field>
          </div>
          <fieldset>
            <legend className="mb-1.5 text-sm font-medium">{t("settings.working_days")}</legend>
            <Controller
              control={control}
              name="working_days"
              render={({ field }) => (
                <div className="flex flex-wrap gap-x-4">
                  {DAYS.map((d) => (
                    <label key={d} className="flex min-h-11 min-w-11 cursor-pointer items-center gap-1.5 text-sm">
                      <Checkbox checked={field.value.includes(d)} onChange={(e) => field.onChange(e.target.checked ? [...field.value, d].sort((a, b) => a - b) : field.value.filter((x) => x !== d))} />
                      {t(`day.${d}`)}
                    </label>
                  ))}
                </div>
              )}
            />
            {errors.working_days && <p role="alert" className="mt-1 text-xs text-destructive">{errors.working_days.message}</p>}
          </fieldset>
          <Button type="submit" loading={isSubmitting} disabled={!isDirty}>
            {t("common.save")}
          </Button>
        </form>
      </Card>
      <HolidaysCard />
    </div>
  );
}

function RolesTab() {
  const canEdit = useCan("roles.manage");
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["roles"], queryFn: rolesApi.list });
  const [draft, setDraft] = useState<Record<string, PermissionCode[]>>({});
  const save = useMutation({
    mutationFn: (r: Role) => rolesApi.putPermissions(r.code, draft[r.code]),
    onSuccess: (_res, r) => {
      toast.success(t("settings.role_saved", { name: r.name }));
      setDraft((d) => {
        const n = { ...d };
        delete n[r.code];
        return n;
      });
      void qc.invalidateQueries({ queryKey: ["roles"] });
    },
    onError: toastError,
  });
  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.isError || !q.data) return <ErrorState onRetry={() => q.refetch()} />;
  const { roles, permissions } = q.data;
  const perms = (r: Role) => draft[r.code] ?? r.permissions;
  return (
    <Card className="relative overflow-x-auto">
      <p className="p-5 pb-2 text-sm text-muted-foreground">{canEdit ? t("settings.roles_edit_hint") : t("settings.roles_view_hint")}</p>
      <table className="w-full text-sm">
        <thead>
          <tr>
            <th scope="col" className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground uppercase">
              {t("settings.permission")}
            </th>
            {roles.map((r) => (
              <th key={r.code} scope="col" className="px-3 py-2.5 text-center text-xs font-medium text-muted-foreground uppercase">
                {r.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {permissions.map((p) => (
            <tr key={p.codename}>
              <th scope="row" className="px-4 py-2.5 text-left font-normal">
                <span className="block font-medium">{p.name}</span>
                <span className="block text-xs text-muted-foreground">{p.description}</span>
              </th>
              {roles.map((r) => {
                const checked = perms(r).includes(p.codename);
                const locked = r.code === "super_admin" && p.codename === "roles.manage";
                return (
                  <td key={r.code} className="px-3 py-2.5 max-md:py-3.5 text-center">
                    <Checkbox
                      aria-label={`${r.name}: ${p.name}`}
                      checked={checked}
                      disabled={!canEdit || locked}
                      onChange={(e) => {
                        const cur = perms(r);
                        setDraft((d) => ({ ...d, [r.code]: e.target.checked ? [...cur, p.codename] : cur.filter((x) => x !== p.codename) }));
                      }}
                    />
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
        {canEdit && (
          <tfoot>
            <tr className="border-t">
              <td className="px-4 py-3" />
              {roles.map((r) => (
                <td key={r.code} className="px-3 py-3 text-center">
                  <Button size="sm" disabled={!draft[r.code]} loading={save.isPending && save.variables?.code === r.code} onClick={() => save.mutate(r)}>
                    {t("common.save")}
                  </Button>
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </Card>
  );
}

export default function SettingsPage() {
  useDocumentTitle(t("nav.settings"));
  const canOrg = useCan("org.manage");
  const canRoles = useCan("users.view");
  const url = useUrlState({ tab: "profile" });
  const tab = url.get("tab") as Tab;
  const items: { value: Tab; label: string }[] = [
    { value: "profile", label: t("settings.tab_profile") },
    ...(canOrg ? [{ value: "organization" as Tab, label: t("settings.tab_org") }] : []),
    ...(canRoles ? [{ value: "roles" as Tab, label: t("settings.tab_roles") }] : []),
  ];
  const active = items.some((i) => i.value === tab) ? tab : "profile";
  return (
    <div>
      <PageHeader title={t("nav.settings")} />
      <Tabs label={t("settings.sections")} items={items} value={active} onChange={(v) => url.set({ tab: v })} className="mb-5" />
      {active === "profile" && <ProfileTab />}
      {active === "organization" && canOrg && <OrganizationTab />}
      {active === "roles" && canRoles && <RolesTab />}
    </div>
  );
}
