import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  /** side — выезжающая панель (drawer) справа. */
  side?: boolean;
  /** bottom — bottom sheet (мобильное меню «Ещё»). */
  bottom?: boolean;
  className?: string;
}

export function Dialog({ open, onOpenChange, title, description, children, footer, side, bottom, className }: Props) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-[oklch(0.25_0.05_250/0.35)] backdrop-blur-sm" />
        <D.Content
          aria-describedby={description ? undefined : undefined}
          className={cn(
            "fixed z-50 flex flex-col bg-card shadow-pop outline-none",
            bottom
              ? "inset-x-0 bottom-0 max-h-[88dvh] w-full rounded-t-dialog pb-[env(safe-area-inset-bottom)]"
              : side
              ? "inset-y-0 right-0 w-full max-w-xl rounded-l-dialog"
              : "top-1/2 left-1/2 max-h-[92dvh] w-[calc(100%-1.5rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-dialog",
            className,
          )}
        >
          <div className="flex items-start justify-between gap-4 px-7 pt-6 pb-3">
            <div className="min-w-0">
              <D.Title className="text-xl font-semibold tracking-tight">{title}</D.Title>
              {description ? (
                <D.Description className="mt-1 text-sm text-muted-foreground">{description}</D.Description>
              ) : (
                <D.Description className="sr-only">{title}</D.Description>
              )}
            </div>
            <D.Close className="grid size-10 shrink-0 place-items-center rounded-full bg-muted/70 text-muted-foreground max-md:size-11 transition hover:bg-primary-soft hover:text-primary" aria-label={t("common.close")}>
              <X className="size-4" aria-hidden />
            </D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-7 py-3">{children}</div>
          {footer && <div className="flex flex-wrap justify-end gap-2 px-7 pt-3 pb-6">{footer}</div>}
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
