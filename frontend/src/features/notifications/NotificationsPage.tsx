import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { notificationsApi } from "@/api/endpoints";
import { NOTIFICATION_TYPES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Tabs } from "@/components/ui/tabs";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { useUnreadStore } from "@/stores/ui";
import { useMarkRead } from "./hooks";
import { notificationLink } from "./utils";
import { t } from "@/i18n";

const PAGE_SIZE = 25;

export default function NotificationsPage() {
  useDocumentTitle(t("nav.notifications"));
  const tz = useOrgTz();
  const navigate = useNavigate();
  const url = useUrlState({ filter: "all", type: "", page: "1" });
  const filter = url.get("filter") as "all" | "unread";
  const type = url.get("type");
  const page = Number(url.get("page")) || 1;
  const mark = useMarkRead();
  const unread = useUnreadStore((s) => s.count);

  const q = useQuery({
    queryKey: ["notifications", { filter, type, page }],
    queryFn: () =>
      notificationsApi.list({ page, page_size: PAGE_SIZE, is_read: filter === "unread" ? false : undefined, type: type || undefined }),
  });

  return (
    <div>
      <PageHeader
        title={t("nav.notifications")}
        actions={
          <Button variant="outline" disabled={unread === 0 || mark.isPending} onClick={() => mark.mutate({ all: true })}>
            {t("notif.read_all")}
          </Button>
        }
      />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <Tabs
          label={t("notif.filter")}
          value={filter}
          onChange={(v) => url.set({ filter: v })}
          items={[
            { value: "all", label: t("notif.all") },
            { value: "unread", label: unread ? `${t("notif.unread")} (${unread})` : t("notif.unread") },
          ]}
        />
        <Select aria-label={t("notif.type")} className="w-56" value={type} onChange={(e) => url.set({ type: e.target.value })}>
          <option value="">{t("notif.any_type")}</option>
          {NOTIFICATION_TYPES.map((x) => (
            <option key={x} value={x}>
              {t(`notif.type.${x}`)}
            </option>
          ))}
        </Select>
      </div>
      <Card>
        {q.isLoading && (
          <div className="space-y-2 p-4">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        )}
        {q.isError && <ErrorState onRetry={() => q.refetch()} />}
        {q.data && q.data.results.length === 0 && <EmptyState title={t("notif.empty")} />}
        {q.data && q.data.results.length > 0 && (
          <>
            <ul className="divide-y divide-border/50">
              {q.data.results.map((n) => {
                const link = notificationLink(n);
                return (
                  <li key={n.id}>
                    <button
                      className={cn("flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-muted/60", !n.is_read && "bg-primary-soft/40")}
                      onClick={() => {
                        if (!n.is_read) mark.mutate({ ids: [n.id] });
                        if (link) navigate(link);
                      }}
                    >
                      <span className={cn("mt-2 size-2 shrink-0 rounded-full", n.is_read ? "bg-transparent" : "bg-primary")} aria-label={n.is_read ? undefined : t("notif.unread")} />
                      <span className="min-w-0 flex-1">
                        <span className={cn("block text-sm", !n.is_read && "font-semibold")}>{n.title}</span>
                        <span className="block text-sm text-muted-foreground">{n.body}</span>
                      </span>
                      <span className="shrink-0 text-xs text-muted-foreground">{formatDateTime(n.created_at, tz)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
          </>
        )}
      </Card>
    </div>
  );
}
