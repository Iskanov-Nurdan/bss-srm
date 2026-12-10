import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface TabItem<T extends string> {
  value: T;
  label: ReactNode;
}

/** Простые табы (role=tablist), управляются снаружи (в т.ч. через URL). */
export function Tabs<T extends string>({
  items,
  value,
  onChange,
  label,
  className,
  fill,
}: {
  items: TabItem<T>[];
  value: T;
  onChange: (v: T) => void;
  label: string;
  className?: string;
  /** Растянуть на всю ширину: вкладки делят строку поровну и переносят текст (узкие диалоги). */
  fill?: boolean;
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className={cn(
        "relative inline-flex max-w-full gap-1 overflow-x-auto rounded-full bg-muted/70 p-1",
        fill && "flex w-full",
        className,
      )}
    >
      {items.map((it) => {
        const active = it.value === value;
        return (
          <button
            key={it.value}
            role="tab"
            aria-selected={active}
            type="button"
            onClick={() => onChange(it.value)}
            className={cn(
              "rounded-full py-2 text-sm font-medium max-md:min-h-11 transition",
              fill ? "min-w-0 flex-1 px-2 leading-tight" : "shrink-0 px-4 whitespace-nowrap",
              active ? "bg-card text-primary shadow-soft" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {it.label}
          </button>
        );
      })}
    </div>
  );
}
