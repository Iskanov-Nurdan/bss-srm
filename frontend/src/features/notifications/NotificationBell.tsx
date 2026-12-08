import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { notificationsApi } from "@/api/endpoints";
import { Button } from "@/components/ui/button";
import { DropdownContent, DropdownItem, DropdownMenu, DropdownTrigger } from "@/components/ui/dropdown";
import { Skeleton } from "@/components/ui/misc";
import { useUnreadStore } from "@/stores/ui";
import { formatRelativeTime } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { useMarkRead } from "./hooks";
import { notificationLink } from "./utils";
import { t } from "@/i18n";

export function NotificationBell() {
  const count = useUnreadStore((s) => s.count);
  const navigate = useNavigate();
  const mark = useMarkRead();
  const { data, isLoading } = useQuery({
    queryKey: ["notifications", "bell"],
    queryFn: () => notificationsApi.list({ page_size: 10 }),
    staleTime: 20_000,
  });

  return (
    <DropdownMenu>
      <DropdownTrigger asChild>
        <Button variant="ghost" size="icon" className="relative" aria-label={count ? t("notif.bell_unread", { count }) : t("notif.bell")}>
          <Bell className="size-[18px]" aria-hidden />
          {count > 0 && (
            <span className="absolute top-0.5 right-0.5 flex min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] leading-4 font-semibold text-white">
              {count > 99 ? "99+" : count}
            </span>
          )}
        </Button>
      </DropdownTrigger>
      <DropdownContent className="w-[min(92vw,22rem)] p-0">
        <div className="flex items-center justify-between border-b px-3 py-2.5">
          <span className="text-sm font-semibold">{t("nav.notifications")}</span>
          <Button variant="ghost" size="sm" disabled={count === 0 || mark.isPending} onClick={() => mark.mutate({ all: true })}>
            {t("notif.read_all")}
          </Button>
        </div>
        <div className="max-h-96 overflow-y-auto">
          {isLoading && (
            <div className="space-y-2 p-3">
              <Skeleton className="h-10" />
              <Skeleton className="h-10" />
            </div>
          )}
          {data && data.results.length === 0 && <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t("notif.empty")}</p>}
          {data?.results.map((n) => (
            <DropdownItem
              key={n.id}
              className="items-start rounded-none border-b px-3 py-2.5 last:border-0"
              onSelect={() => {
                if (!n.is_read) mark.mutate({ ids: [n.id] });
                const link = notificationLink(n);
                if (link) navigate(link);
              }}
            >
              <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", n.is_read ? "bg-transparent" : "bg-primary")} aria-hidden />
              <span className="min-w-0">
                <span className={cn("block text-sm", !n.is_read && "font-medium")}>{n.title}</span>
                <span className="block truncate text-xs text-muted-foreground">{n.body}</span>
                <span className="block text-xs text-muted-foreground/80">{formatRelativeTime(n.created_at)}</span>
              </span>
            </DropdownItem>
          ))}
        </div>
        <Link to="/notifications" className="block border-t px-3 py-2.5 text-center text-sm font-medium text-primary hover:bg-muted">
          {t("notif.show_all")}
        </Link>
      </DropdownContent>
    </DropdownMenu>
  );
}
