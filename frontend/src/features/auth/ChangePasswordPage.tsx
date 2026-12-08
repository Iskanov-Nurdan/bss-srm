import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { authApi } from "@/api/endpoints";
import { useAuthStore } from "@/stores/auth";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { Card } from "@/components/ui/misc";
import { applyApiErrors } from "@/lib/form";
import { useLogout } from "@/app/AppShell";
import { t } from "@/i18n";

const schema = z
  .object({
    current_password: z.string().min(1, t("validation.required")),
    new_password: z.string().min(8, t("validation.password_min")),
    confirm: z.string().min(1, t("validation.required")),
  })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: t("validation.password_match") });
type Values = z.infer<typeof schema>;

export function ChangePasswordForm({ onDone }: { onDone?: () => void }) {
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    try {
      await authApi.changePassword({ current_password: v.current_password, new_password: v.new_password });
      toast.success(t("auth.password_changed"));
      reset();
      const me = await authApi.me();
      useAuthStore.getState().setMe(me);
      onDone?.();
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      <Field label={t("auth.current_password")} error={errors.current_password?.message}>
        {(p) => <Input {...p} type="password" autoComplete="current-password" {...register("current_password")} />}
      </Field>
      <Field label={t("auth.new_password")} error={errors.new_password?.message}>
        {(p) => <Input {...p} type="password" autoComplete="new-password" {...register("new_password")} />}
      </Field>
      <Field label={t("auth.confirm_password")} error={errors.confirm?.message}>
        {(p) => <Input {...p} type="password" autoComplete="new-password" {...register("confirm")} />}
      </Field>
      <Button type="submit" loading={isSubmitting}>
        {t("auth.change_password")}
      </Button>
    </form>
  );
}

/** Принудительный экран при must_change_password: прочие запросы не отправляются. */
export function ChangePasswordPage({ forced }: { forced?: boolean }) {
  const logout = useLogout();
  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-10">
      <Card className="w-full max-w-md space-y-5 p-6">
        <div>
          <h1 className="text-xl font-semibold">{t("auth.forced_title")}</h1>
          {forced && <p className="mt-1 text-sm text-muted-foreground">{t("auth.forced_text")}</p>}
        </div>
        <ChangePasswordForm />
        <Button variant="ghost" size="sm" onClick={() => void logout()}>
          {t("auth.logout")}
        </Button>
      </Card>
    </div>
  );
}
