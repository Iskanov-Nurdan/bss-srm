import type { HTMLAttributes, ReactNode } from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "./button";
import { t } from "@/i18n";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-card border border-border/50 bg-card shadow-soft", className)} {...props} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-xl bg-muted", className)} />;
}

export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-muted-foreground">
      <Loader2 className={cn("size-4 animate-spin", className)} aria-hidden />
      {label ?? <span className="sr-only">{t("common.loading")}</span>}
    </span>
  );
}

export function PageLoader() {
  return (
    <div className="space-y-3 p-1" role="status" aria-label={t("common.loading")}>
      <Skeleton className="h-8 w-56" />
      <Skeleton className="h-24 w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

export function EmptyState({ title, description, action, icon }: { title: string; description?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-14 text-center">
      <div className="mb-2 flex size-16 items-center justify-center rounded-full bg-gradient-to-br from-primary-soft to-muted text-primary shadow-soft">
        {icon ?? <Inbox className="size-6" aria-hidden />}
      </div>
      <p className="font-medium">{title}</p>
      {description && <p className="max-w-sm text-sm text-muted-foreground">{description}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center gap-2 px-4 py-14 text-center">
      <div className="mb-2 flex size-16 items-center justify-center rounded-full bg-destructive/10 text-destructive">
        <AlertTriangle className="size-6" aria-hidden />
      </div>
      <p className="font-medium">{t("common.error_title")}</p>
      <p className="max-w-sm text-sm text-muted-foreground">{message ?? t("common.error_generic")}</p>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      )}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-3xl font-semibold tracking-tight [overflow-wrap:anywhere]">{title}</h1>
        {description && <p className="mt-1.5 text-[15px] text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Badge({ className, ...props }: HTMLAttributes<HTMLSpanElement>) {
  return (
    <span
      className={cn("inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap", className)}
      {...props}
    />
  );
}

/** Универсальная обёртка для горизонтальной прокрутки таблиц на мобильных. */
export function TableWrap({ children }: { children: ReactNode }) {
  return <div className="relative overflow-x-auto px-2 pb-2">{children}</div>;
}

export const thCls = "px-4 py-3 text-left text-xs font-semibold tracking-wide text-muted-foreground whitespace-nowrap";
export const tdCls = "px-4 py-3.5 align-middle";
