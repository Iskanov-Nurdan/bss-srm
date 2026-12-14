import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { FormEvent, ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

interface DrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  children: ReactNode;
  /** Произвольный подвал (без формы). */
  footer?: ReactNode;
  /** Режим формы: children и кнопки «Отмена/Сохранить» оборачиваются в <form>. */
  onSubmit?: (e: FormEvent<HTMLFormElement>) => void;
  submitLabel?: string;
  submitting?: boolean;
  /** Ширина на ≥ 768px. */
  size?: "md" | "lg";
  className?: string;
}

/**
 * Боковая панель справа (быстрый просмотр / форма без ухода из списка). < 768px — на весь экран.
 * Заголовок и подвал закреплены, содержимое прокручивается; учитывает safe-area.
 */
export function Drawer({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  onSubmit,
  submitLabel,
  submitting,
  size = "md",
  className,
}: DrawerProps) {
  const formFooter = onSubmit && (
    <>
      <Button variant="outline" onClick={() => onOpenChange(false)}>
        {t("common.cancel")}
      </Button>
      <Button type="submit" loading={submitting}>
        {submitLabel ?? t("common.save")}
      </Button>
    </>
  );
  const foot = formFooter ?? footer;
  const inner = (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4 md:px-7">{children}</div>
      {foot && (
        <div className="flex flex-wrap justify-end gap-2 border-t border-border/60 px-5 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] md:px-7">
          {foot}
        </div>
      )}
    </>
  );
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-[oklch(0.25_0.05_250/0.35)] backdrop-blur-sm" />
        <D.Content
          className={cn(
            "fixed inset-y-0 right-0 z-50 flex h-dvh w-full flex-col bg-card shadow-pop outline-none md:rounded-l-dialog",
            size === "lg" ? "md:max-w-2xl" : "md:max-w-md",
            className,
          )}
        >
          <div className="flex items-start justify-between gap-4 px-5 pt-5 pb-3 md:px-7 md:pt-6">
            <div className="min-w-0">
              <D.Title className="text-xl font-semibold tracking-tight break-words">{title}</D.Title>
              {description ? (
                <D.Description className="mt-1 text-sm text-muted-foreground">{description}</D.Description>
              ) : (
                <D.Description className="sr-only">{title}</D.Description>
              )}
            </div>
            <D.Close
              className="grid size-11 shrink-0 place-items-center rounded-full bg-muted/70 text-muted-foreground transition hover:bg-primary-soft hover:text-primary md:size-10"
              aria-label={t("common.close")}
            >
              <X className="size-4" aria-hidden />
            </D.Close>
          </div>
          {onSubmit ? (
            <form onSubmit={onSubmit} noValidate className="flex min-h-0 flex-1 flex-col">
              {inner}
            </form>
          ) : (
            inner
          )}
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
