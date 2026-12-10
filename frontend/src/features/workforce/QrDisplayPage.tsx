import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Maximize2, Minimize2 } from "lucide-react";
import { workforceApi } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { usePageAction } from "@/app/pageAction";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { QrCode } from "./QrCode";

const REFRESH_MS = 25_000;

export default function QrDisplayPage() {
  useDocumentTitle(t("qr.title"));
  usePageAction(null);
  const url = useUrlState<"point">();
  const points = useQuery({
    queryKey: ["checkpoints", "active"],
    queryFn: () => workforceApi.checkpoints({ is_active: true }),
  });
  const pointId = url.get("point") || points.data?.[0]?.id || "";
  const qr = useQuery({
    queryKey: ["checkpoint-qr", pointId],
    queryFn: () => workforceApi.checkpointQr(pointId),
    enabled: !!pointId,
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

  const value = qr.data ? `${window.location.origin}${qr.data.path}` : "";
  return (
    <div>
      <PageHeader title={t("qr.title")} />
      {points.isLoading && <Skeleton className="h-96" />}
      {points.data?.length === 0 && (
        <Card>
          <EmptyState title={t("qr.no_points")} />
        </Card>
      )}
      {!!points.data?.length && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label={t("qr.pick")}
              className="w-full sm:w-72"
              value={pointId}
              onChange={(e) => url.set({ point: e.target.value })}
            >
              {points.data.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {p.branch.name}
                </option>
              ))}
            </Select>
            {typeof document !== "undefined" && document.fullscreenEnabled && (
              <Button variant="outline" onClick={toggleFull}>
                <Maximize2 className="size-4" aria-hidden />
                {t("qr.fullscreen")}
              </Button>
            )}
          </div>
          <div
            ref={box}
            className={cn(
              "flex flex-col items-center gap-5 rounded-3xl bg-card p-6 text-center shadow-soft sm:p-10",
              full && "justify-center bg-white text-black",
            )}
          >
            {full && (
              <Button
                variant="outline"
                size="icon"
                className="absolute top-4 right-4"
                aria-label={t("qr.exit_fullscreen")}
                onClick={toggleFull}
              >
                <Minimize2 className="size-4" aria-hidden />
              </Button>
            )}
            {qr.data && (
              <p className={cn("text-2xl font-semibold tracking-tight", full && "text-4xl")}>
                {qr.data.checkpoint.name}
              </p>
            )}
            {qr.isError && <ErrorState message={t("qr.error")} onRetry={() => qr.refetch()} />}
            {!qr.data && qr.isLoading && <Skeleton className="size-80 max-w-full" />}
            {value && <QrCode value={value} size={full ? 560 : 320} label={t("qr.hint")} />}
            <p className={cn("max-w-md text-sm text-muted-foreground", full && "text-lg text-black/70")}>
              {t("qr.hint")}
            </p>
            {qr.data && (
              <p className="text-xs text-muted-foreground tabular-nums" aria-live="off">
                {t("qr.refresh_in", { s: left })}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
