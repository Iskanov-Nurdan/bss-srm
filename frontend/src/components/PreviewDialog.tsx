import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { BinaryResult } from "@/api/endpoints";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, Spinner } from "@/components/ui/misc";
import { errorMessage } from "@/api/errors";
import { useOrganization } from "@/lib/hooks";
import { t } from "@/i18n";

const IMAGE_MIMES = ["image/png", "image/jpeg", "image/gif", "image/webp"];

/** Предпросмотр: blob создаётся только с MIME из серверного Content-Type и из списка предпросмотра. */
export function PreviewDialog({
  open,
  onOpenChange,
  title,
  queryKey,
  load,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  queryKey: unknown[];
  load: () => Promise<BinaryResult>;
}) {
  const org = useOrganization();
  const [url, setUrl] = useState<string | null>(null);
  const [mime, setMime] = useState<string>("");
  const [blocked, setBlocked] = useState(false);

  const q = useQuery({
    queryKey: ["preview", ...queryKey],
    queryFn: load,
    enabled: open && !!org.data,
    staleTime: 0,
    gcTime: 0,
    retry: false,
  });

  useEffect(() => {
    if (!q.data || !org.data) return;
    const type = q.data.contentType.split(";")[0].trim().toLowerCase();
    if (!org.data.previewable_mime_types.includes(type)) {
      setBlocked(true);
      return;
    }
    setBlocked(false);
    const safe = new Blob([q.data.blob], { type });
    const u = URL.createObjectURL(safe);
    setMime(type);
    setUrl(u);
    return () => {
      URL.revokeObjectURL(u);
      setUrl(null);
    };
  }, [q.data, org.data]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={title} className="h-[92dvh] max-w-5xl">
      <div className="flex h-full min-h-[50vh] items-center justify-center">
        {(q.isLoading || org.isLoading) && <Spinner label={t("common.loading")} />}
        {q.isError && <ErrorState message={errorMessage(q.error)} />}
        {blocked && <ErrorState message={t("preview.unsupported")} />}
        {url && mime === "application/pdf" && <iframe src={url} title={title} className="h-full min-h-[70vh] w-full rounded-control border" />}
        {url && IMAGE_MIMES.includes(mime) && <img src={url} alt={title} className="max-h-[75vh] max-w-full rounded-control object-contain" />}
      </div>
    </Dialog>
  );
}
