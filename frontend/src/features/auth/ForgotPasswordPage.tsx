import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { authApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { Card } from "@/components/ui/misc";
import { applyApiErrors } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

const schema = z.object({
  email: z.string().min(1, t("validation.required")).email(t("validation.email")),
});
type Values = z.infer<typeof schema>;

/** Публичная страница «Забыли пароль?». Ответ одинаковый, есть ли адрес в системе (§5.7a). */
export function ForgotPasswordPage() {
  useDocumentTitle(t("auth.forgot_title"));
  const [sent, setSent] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    setFormError(null);
    try {
      await authApi.passwordReset({ email: v.email });
      setSent(true);
    } catch (e) {
      if (isApiError(e)) {
        if (e.code === "throttled") {
          setFormError(e.retryAfter ? t("auth.reset_throttled", { sec: e.retryAfter }) : t("auth.reset_throttled_generic"));
          return;
        }
        if (e.code === "validation_error") {
          applyApiErrors<Values>(e, setError);
          return;
        }
        setFormError(e.message);
        return;
      }
      setFormError(t("common.error_generic"));
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-10">
      <Card className="w-full max-w-md space-y-5 p-6">
        <div>
          <h1 className="text-xl font-semibold">{t("auth.forgot_title")}</h1>
          {!sent && <p className="mt-1 text-sm text-muted-foreground">{t("auth.forgot_subtitle")}</p>}
        </div>
        {sent ? (
          <p role="status" className="rounded-2xl bg-primary-soft/70 px-4 py-3 text-sm">
            {t("auth.forgot_sent")}
          </p>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
            {formError && (
              <div role="alert" className="rounded-2xl bg-destructive/10 px-4 py-3 text-sm text-destructive">
                {formError}
              </div>
            )}
            <Field label={t("auth.email")} error={errors.email?.message}>
              {(p) => <Input {...p} type="email" autoComplete="username" autoFocus {...register("email")} />}
            </Field>
            <Button type="submit" className="w-full" loading={isSubmitting}>
              {t("auth.forgot_submit")}
            </Button>
          </form>
        )}
        <Link to="/login" className="inline-flex min-h-11 items-center text-sm font-medium text-primary hover:underline">
          {t("auth.back_to_login")}
        </Link>
      </Card>
    </div>
  );
}
