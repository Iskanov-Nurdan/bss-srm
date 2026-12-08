import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { t } from "@/i18n";

function Box({ code, title, text }: { code: string; title: string; text: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-4 py-24 text-center">
      <p className="font-mono text-6xl font-semibold text-primary/80">{code}</p>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="max-w-sm text-sm text-muted-foreground">{text}</p>
      <Link to="/dashboard">
        <Button variant="outline">{t("errors.home")}</Button>
      </Link>
    </div>
  );
}

export const ForbiddenPage = () => <Box code="403" title={t("errors.403_title")} text={t("errors.403_text")} />;
export const NotFoundPage = () => <Box code="404" title={t("errors.404_title")} text={t("errors.404_text")} />;
