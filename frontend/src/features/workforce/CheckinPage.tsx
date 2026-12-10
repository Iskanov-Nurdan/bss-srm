import { useEffect, useRef } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, LogIn, LogOut, XCircle } from "lucide-react";
import { workforceApi } from "@/api/workforce";
import { errorMessage, isApiError } from "@/api/errors";
import { Card, PageHeader, Spinner } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { describeError } from "@/lib/form";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { useDocumentTitle } from "@/lib/hooks";
import { t } from "@/i18n";
import { TodayCard } from "./MySchedulePage";

const UUID_RE = /^[0-9a-f-]{36}$/i;

/** Посадочная страница QR у входа: /checkin?c=<checkpoint>&t=<token>. Отметка отправляется один раз. */
export default function CheckinPage() {
  useDocumentTitle(t("checkin.title"));
  usePageAction(null);
  const tz = useOrgTz();
  const qc = useQueryClient();
  const [sp] = useSearchParams();
  const c = sp.get("c") ?? "";
  const token = sp.get("t") ?? "";
  const valid = UUID_RE.test(c) && token.length === 16;
  const scan = useMutation({
    mutationFn: () => workforceApi.scan({ checkpoint_id: c, token }),
    onSuccess: (res) => {
      qc.setQueryData(["attendance", "today"], res.today);
      void qc.invalidateQueries({ queryKey: ["timesheet"] });
    },
  });
  const sent = useRef(false);
  useEffect(() => {
    if (valid && !sent.current) {
      sent.current = true;
      scan.mutate();
    }
  }, [valid, scan]);

  const err = scan.error;
  const stale = isApiError(err) && err.code === "validation_error" && "token" in err.details;
  return (
    <div className="mx-auto max-w-lg">
      <PageHeader title={t("checkin.title")} />
      <Card className="flex flex-col items-center gap-3 p-8 text-center" aria-live="polite">
        {!valid && (
          <>
            <XCircle className="size-12 text-destructive" aria-hidden />
            <p className="text-lg font-semibold">{t("checkin.failed")}</p>
            <p className="text-sm text-muted-foreground">{t("checkin.bad_link")}</p>
          </>
        )}
        {valid && scan.isPending && <Spinner label={t("checkin.processing")} />}
        {scan.isSuccess && (
          <>
            <span className="flex size-16 items-center justify-center rounded-full bg-success/12 text-success">
              {scan.data.mark.kind === "in" ? (
                <LogIn className="size-8" aria-hidden />
              ) : (
                <LogOut className="size-8" aria-hidden />
              )}
            </span>
            <p className="flex items-center gap-2 text-xl font-semibold">
              <CheckCircle2 className="size-5 text-success" aria-hidden />
              {scan.data.mark.kind === "in" ? t("checkin.done_in") : t("checkin.done_out")}
            </p>
            <p className="text-muted-foreground">
              {t("checkin.at", { time: formatDateTime(scan.data.mark.at, tz, "HH:mm") })}
              {scan.data.mark.checkpoint ? ` · ${scan.data.mark.checkpoint.name}` : ""}
            </p>
          </>
        )}
        {scan.isError && (
          <>
            <XCircle className="size-12 text-destructive" aria-hidden />
            <p className="text-lg font-semibold">{t("checkin.failed")}</p>
            <p className="text-sm text-muted-foreground">
              {isApiError(err) ? describeError(err) : errorMessage(err)}
              {stale ? ` ${t("checkin.rescan")}` : ""}
            </p>
          </>
        )}
        <Link
          to="/me/schedule"
          className="mt-2 inline-flex h-11 items-center rounded-full px-5 text-sm font-medium text-primary hover:bg-primary-soft/70"
        >
          {t("checkin.to_schedule")}
        </Link>
      </Card>
      {scan.isSuccess && <TodayCard today={scan.data.today} className="mt-4" />}
    </div>
  );
}
