import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "./button";
import { t } from "@/i18n";

export function Pagination({ page, pageSize, count, onPage }: { page: number; pageSize: number; count: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (count === 0) return null;
  return (
    <nav aria-label={t("common.pagination")} className="flex flex-wrap items-center justify-between gap-2 border-t px-3 py-2.5 text-sm">
      <span className="text-muted-foreground">
        {t("common.page_of", { page, pages })} · {t("common.total", { count })}
      </span>
      <div className="flex gap-1">
        <Button variant="outline" size="icon" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label={t("common.prev")}>
          <ChevronLeft className="size-4" aria-hidden />
        </Button>
        <Button variant="outline" size="icon" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label={t("common.next")}>
          <ChevronRight className="size-4" aria-hidden />
        </Button>
      </div>
    </nav>
  );
}
