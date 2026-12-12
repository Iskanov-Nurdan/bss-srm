import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Maximize2, Minimize2 } from "lucide-react";
import { fetchKioskQr, readKioskKey } from "@/api/kiosk";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/misc";
import { useDocumentTitle } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { QrCode } from "./QrCode";

const REFRESH_MS = 25_000;

/** Экран у входа. Работает без входа в систему: устройство подключают ссылкой с ключом точки. */
export default function KioskPage() {
  useDocumentTitle(t("qr.title"));
  const [key] = useState(readKioskKey);
  const qr = useQuery({
    queryKey: ["kiosk-qr", key],
    queryFn: () => fetchKioskQr(key!),
    enabled: !!key,
    refetchInterval: REFRESH_MS,
    refetchIntervalInBackground: true,
    staleTime: 0,
    gcTime: 0,
  });
  const [left, setLeft] = useState(REFRESH_MS / 1000);
  useEffect(() => {
    setLeft(REFRESH_MS / 1000);
    const id = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(id);
  }, [qr.dataUpdatedAt]);

  const box = useRef<HTMLDivElement>(null);
  const [full, setFull] = useState(false);
  useEffect(() => {
    const on = () => setFull(document.fullscreenElement === box.current);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);
  const toggleFull = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void box.current?.requestFullscreen?.();
  };

  const rejected = !key || (isApiError(qr.error) && qr.error.status === 401);
  // при ошибке старый код не показываем: он уже не действует
  const data = qr.isError ? undefined : qr.data;
  return (
    <main
      ref={box}
      className="relative flex min-h-dvh flex-col items-center justify-center gap-6 bg-white p-6 text-center text-black"
    >
      {rejected ? (
        <EmptyState title={t("kiosk.not_connected")} description={t("kiosk.not_connected_hint")} />
      ) : (
        <>
          {typeof document !== "undefined" && document.fullscreenEnabled && (
            <Button
              variant="outline"
              size="icon"
              className="absolute top-4 right-4 max-md:size-11"
              aria-label={full ? t("qr.exit_fullscreen") : t("qr.fullscreen")}
              onClick={toggleFull}
            >
              {full ? <Minimize2 className="size-4" aria-hidden /> : <Maximize2 className="size-4" aria-hidden />}
            </Button>
          )}
          {qr.isError && (
            <ErrorState
              message={isApiError(qr.error) && qr.error.status === 400 ? t("kiosk.disabled") : t("qr.error")}
              onRetry={() => qr.refetch()}
            />
          )}
          {qr.isLoading && <Skeleton className="size-80 max-w-full" />}
          {data && (
            <>
              <h1 className="max-w-full px-12 text-3xl font-semibold tracking-tight break-words md:text-4xl">
                {data.checkpoint.name}
              </h1>
              <QrCode
                value={`${window.location.origin}${data.path}`}
                size={full ? 560 : 400}
                label={t("qr.hint")}
              />
              <p className={cn("max-w-md text-base text-black/70", full && "text-lg")}>{t("qr.hint")}</p>
              <p className="text-sm text-black/60 tabular-nums" aria-live="off">
                {t("qr.refresh_in", { s: left })}
              </p>
            </>
          )}
        </>
      )}
    </main>
  );
}
