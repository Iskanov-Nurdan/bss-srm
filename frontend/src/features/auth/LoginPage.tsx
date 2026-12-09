import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ClipboardList } from "lucide-react";
import { authApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { useAuthStore } from "@/stores/auth";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

// Подсказка с демо-аккаунтами: только для локальной сборки (VITE_DEMO_LOGINS=true), в проде не собирается.
const DEMO_ENABLED = import.meta.env.VITE_DEMO_LOGINS === "true";
const DEMO_PASSWORD = import.meta.env.VITE_DEMO_PASSWORD ?? "";
const DEMO_ACCOUNTS: { label: string; email: string }[] = [
  { label: "Директор", email: "director@corp.kg" },
  { label: "Super Admin", email: "admin@corp.kg" },
  { label: "Заместитель", email: "deputy@corp.kg" },
  { label: "Начальник IT", email: "head.it@corp.kg" },
  { label: "Начальник бухгалтерии", email: "head.accounting@corp.kg" },
  { label: "Начальник юристов", email: "head.legal@corp.kg" },
  { label: "Сотрудник IT", email: "emp1.it@corp.kg" },
  { label: "Бухгалтер", email: "emp1.accounting@corp.kg" },
  { label: "Юрист", email: "emp1.legal@corp.kg" },
  { label: "Наблюдатель", email: "observer@corp.kg" },
];

const schema = z.object({
  email: z.string().min(1, t("validation.required")).email(t("validation.email")),
  password: z.string().min(1, t("validation.required")),
});
type Values = z.infer<typeof schema>;

export function LoginPage() {
  useDocumentTitle(t("auth.login_title"));
  const navigate = useNavigate();
  const location = useLocation();
  const status = useAuthStore((s) => s.status);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    setValue,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const from = (location.state as { from?: string } | null)?.from ?? "/dashboard";
  if (status === "authenticated") return <Navigate to={from} replace />;

  const onSubmit = async (values: Values) => {
    setFormError(null);
    try {
      const res = await authApi.login(values);
      useAuthStore.getState().setSession(res.access, res.access_expires_at, res.user);
      navigate(from, { replace: true });
    } catch (e) {
      if (isApiError(e)) {
        if (e.code === "invalid_credentials") return setFormError(t("auth.invalid_credentials"));
        if (e.code === "account_disabled") return setFormError(t("auth.account_disabled"));
        if (e.code === "throttled")
          return setFormError(e.retryAfter ? t("auth.throttled", { sec: e.retryAfter }) : t("auth.throttled_generic"));
        if (e.code === "validation_error") {
          applyApiErrors(e, setError);
          return;
        }
        return setFormError(e.message);
      }
      setFormError(t("common.error_generic"));
    }
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-primary-soft p-12 text-sidebar-foreground lg:flex lg:flex-col lg:justify-between">
        <div
          aria-hidden
          className="absolute inset-0"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, oklch(0.88 0.06 235 / .9), transparent 50%), radial-gradient(circle at 85% 80%, oklch(0.9 0.05 255 / .8), transparent 55%)",
          }}
        />
        <div
          aria-hidden
          className="absolute inset-0 opacity-[0.05]"
          style={{ backgroundImage: "linear-gradient(currentColor 1px, transparent 1px), linear-gradient(90deg, currentColor 1px, transparent 1px)", backgroundSize: "48px 48px" }}
        />
        <div className="relative flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <ClipboardList className="size-5" aria-hidden />
          </span>
          <span className="text-lg font-semibold tracking-tight">{t("app.name")}</span>
        </div>
        <div className="relative max-w-md">
          <p className="text-4xl leading-tight font-semibold tracking-tight">{t("auth.hero_title")}</p>
          <p className="mt-4 text-base text-sidebar-muted">{t("auth.hero_text")}</p>
        </div>
        <p className="relative text-sm text-sidebar-muted">{t("auth.hero_footer")}</p>
      </aside>
      <main className="flex items-center justify-center px-5 py-10">
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="w-full max-w-sm space-y-5">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{t("auth.login_title")}</h1>
            <p className="mt-1 text-sm text-muted-foreground">{t("auth.login_subtitle")}</p>
          </div>
          {formError && (
            <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2.5 text-sm text-destructive">
              {formError}
            </div>
          )}
          <Field label={t("auth.email")} error={errors.email?.message}>
            {(p) => <Input {...p} type="email" autoComplete="username" autoFocus {...register("email")} />}
          </Field>
          <Field label={t("auth.password")} error={errors.password?.message}>
            {(p) => <Input {...p} type="password" autoComplete="current-password" {...register("password")} />}
          </Field>
          <Button type="submit" className="w-full" loading={isSubmitting}>
            {t("auth.sign_in")}
          </Button>
          {DEMO_ENABLED && (
            <div className="rounded-xl border border-border bg-primary-soft/60 p-3">
              <p className="mb-2 text-xs font-medium text-muted-foreground">Демо-аккаунты (нажмите, чтобы подставить)</p>
              <div className="flex flex-wrap gap-1.5">
                {DEMO_ACCOUNTS.map((a) => (
                  <button
                    key={a.email}
                    type="button"
                    title={a.email}
                    onClick={() => {
                      setValue("email", a.email, { shouldValidate: true });
                      setValue("password", DEMO_PASSWORD, { shouldValidate: true });
                    }}
                    className="rounded-md border border-border bg-card px-2 py-1 text-xs text-foreground transition hover:border-primary hover:text-primary"
                  >
                    {a.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </form>
      </main>
    </div>
  );
}
