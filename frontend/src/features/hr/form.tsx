import type { ApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { t } from "@/i18n";

export const fieldError = (error: ApiError | null, name: string) => {
  const v = error?.details[name];
  return Array.isArray(v) ? v.join(" ") : typeof v === "string" ? v : undefined;
};

export function Actions({ onClose, loading, disabled, submit, destructive }: { onClose: () => void; loading: boolean; disabled?: boolean; submit: string; destructive?: boolean }) {
  return (
    <div className="flex flex-col-reverse gap-2 pb-3 sm:flex-row sm:justify-end">
      <Button variant="outline" onClick={onClose}>
        {t("common.cancel")}
      </Button>
      <Button type="submit" variant={destructive ? "destructive" : "default"} loading={loading} disabled={disabled}>
        {submit}
      </Button>
    </div>
  );
}

