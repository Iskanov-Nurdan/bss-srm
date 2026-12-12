import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, MonitorSmartphone, Unplug } from "lucide-react";
import { workforceApi, type Checkpoint, type Kiosk } from "@/api/workforce";
import { kioskLink } from "@/api/kiosk";
import { ConfirmDialog } from "@/components/dialogs";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/form";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/misc";
import { formatDateTime } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { t } from "@/i18n";

/** Экраны точки: подключение по одноразово показанной ссылке и отключение. */
export function KiosksDialog({ cp, onClose }: { cp: Checkpoint; onClose: () => void }) {
  const qc = useQueryClient();
  const queryKey = ["kiosks", cp.id];
  const q = useQuery({ queryKey, queryFn: () => workforceApi.kiosks(cp.id) });
  const [name, setName] = useState("");
  const [link, setLink] = useState("");
  const [revoking, setRevoking] = useState<Kiosk | null>(null);
  const add = useMutation({
    mutationFn: () => workforceApi.addKiosk(cp.id, name.trim()),
    onSuccess: (k) => {
      setLink(kioskLink(k.key));
      setName("");
      void qc.invalidateQueries({ queryKey });
    },
    onError: toastError,
  });
  const revoke = useMutation({
    mutationFn: (id: string) => workforceApi.revokeKiosk(cp.id, id),
    onSuccess: () => {
      toast.success(t("kiosk.revoked"));
      setRevoking(null);
      void qc.invalidateQueries({ queryKey });
    },
    onError: toastError,
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim()) add.mutate();
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      toast.success(t("kiosk.copied"));
    } catch {
      toast.error(t("kiosk.copy_failed"));
    }
  };
  return (
    <>
      <Dialog open onOpenChange={(o) => !o && onClose()} title={`${t("kiosk.title")}: ${cp.name}`}>
        <div className="space-y-5">
          <p className="text-sm text-muted-foreground">{t("kiosk.about")}</p>
          <form onSubmit={submit} className="space-y-3">
            <Field label={t("kiosk.name")} required>
              {(p) => (
                <Input
                  {...p}
                  maxLength={100}
                  placeholder={t("kiosk.name_placeholder")}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              )}
            </Field>
            <Button type="submit" loading={add.isPending} disabled={!name.trim()}>
              {t("kiosk.add")}
            </Button>
          </form>
          {link && (
            <div className="space-y-3 rounded-2xl border border-primary/30 bg-primary-soft/40 p-4">
              <p className="text-sm font-medium">{t("kiosk.link_once")}</p>
              <p className="text-sm break-all select-all">{link}</p>
              <Button variant="outline" onClick={copy}>
                <Copy className="size-4" aria-hidden />
                {t("kiosk.copy")}
              </Button>
            </div>
          )}
          {q.isLoading && <Skeleton className="h-16" />}
          {q.isError && <ErrorState onRetry={() => q.refetch()} />}
          {q.data?.length === 0 && <EmptyState title={t("kiosk.empty")} />}
          {!!q.data?.length && (
            <ul className="divide-y rounded-2xl border">
              {q.data.map((k) => (
                <li key={k.id} className="flex items-center gap-3 p-3">
                  <MonitorSmartphone className="size-5 shrink-0 text-muted-foreground" aria-hidden />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{k.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {k.last_seen_at
                        ? t("kiosk.last_seen", { at: formatDateTime(k.last_seen_at) })
                        : t("kiosk.never_seen")}
                    </p>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="max-md:size-11"
                    aria-label={`${t("kiosk.revoke")}: ${k.name}`}
                    onClick={() => setRevoking(k)}
                  >
                    <Unplug className="size-4" aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Dialog>
      <ConfirmDialog
        open={!!revoking}
        onOpenChange={(o) => !o && setRevoking(null)}
        title={t("kiosk.revoke")}
        description={t("kiosk.revoke_confirm")}
        destructive
        loading={revoke.isPending}
        onConfirm={() => revoking && revoke.mutate(revoking.id)}
      />
    </>
  );
}
