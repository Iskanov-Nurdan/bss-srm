import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { authApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { Card } from "@/components/ui/misc";
import { applyApiErrors } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";

interface LinkParams {
  uid: string;
  token: string;
}

/**
 * uid и token приходят во фрагменте (#uid=…&token=…): фрагмент не отправляется на сервер и не попадает в Referer.
 * Значения нигде не логируются и не сохраняются.
 */
function readLink(hash: string): LinkParams | null {
  const params = new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash);
  const uid = params.get("uid");
  const token = params.get("token");
  return uid && token ? { uid, token } : null;
}

const schema = z
  .object({
    new_password: z.string().min(8, t("validation.password_min")),
    confirm: z.string().min(1, t("validation.required")),
  })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: t("validation.password_match") });
type Values = z.infer<typeof schema>;

const linkButtonClass =
  "inline-flex h-11 w-full items-center justify-center rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground shadow-[0_6px_16px_-6px_var(--primary)] transition hover:brightness-110";

/** Публичная страница «Задайте пароль» по ссылке из письма (приглашение или сброс, §5.7a). */
export function SetPasswordPage() {
  useDocumentTitle(t("auth.set_password_title"));
  const navigate = useNavigate();
  // Ссылка читается один раз при монтировании; сам фрагмент убирается из адресной строки эффектом ниже.
  const [link] = useState<LinkParams | null>(() => readLink(window.location.hash));
  const [invalid, setInvalid] = useState(!link);

  useEffect(() => {
    if (window.location.hash) window.history.replaceState(null, "", window.location.pathname + window.location.search);
  }, []);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    if (!link) return;
    try {
      await authApi.passwordResetConfirm({ uid: link.uid, token: link.token, new_password: v.new_password });
      toast.success(t("auth.set_password_done"));
      navigate("/login", { replace: true });
    } catch (e) {
      if (isApiError(e) && e.code === "link_invalid") {
        setInvalid(true);
        return;
      }
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-10">
      <Card className="w-full max-w-md space-y-5 p-6">
        {invalid ? (
          <>
            <div>
              <h1 className="text-xl font-semibold">{t("auth.link_invalid_title")}</h1>
              <p className="mt-1 text-sm text-muted-foreground">{t("auth.link_invalid_text")}</p>
            </div>
            <Link to="/forgot-password" className={linkButtonClass}>
              {t("auth.request_new_link")}
            </Link>
          </>
        ) : (
          <>
            <div>
              <h1 className="text-xl font-semibold">{t("auth.set_password_title")}</h1>
              <p className="mt-1 text-sm text-muted-foreground">{t("auth.set_password_subtitle")}</p>
            </div>
            <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
              <Field label={t("auth.new_password")} error={errors.new_password?.message}>
                {(p) => <Input {...p} type="password" autoComplete="new-password" autoFocus {...register("new_password")} />}
              </Field>
              <Field label={t("auth.confirm_password")} error={errors.confirm?.message}>
                {(p) => <Input {...p} type="password" autoComplete="new-password" {...register("confirm")} />}
              </Field>
              <Button type="submit" className="w-full" loading={isSubmitting}>
                {t("auth.set_password_submit")}
              </Button>
            </form>
          </>
        )}
      </Card>
    </div>
  );
}
