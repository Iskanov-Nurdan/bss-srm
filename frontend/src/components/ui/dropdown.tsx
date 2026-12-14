import * as M from "@radix-ui/react-dropdown-menu";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export const DropdownMenu = M.Root;
export const DropdownTrigger = M.Trigger;

export function DropdownContent({ className, align = "end", ...props }: M.DropdownMenuContentProps) {
  return (
    <M.Portal>
      <M.Content
        align={align}
        sideOffset={6}
        className={cn(
          "menu-anim z-50 min-w-52 rounded-2xl border border-border/60 bg-card p-1.5 shadow-pop",
          className,
        )}
        {...props}
      />
    </M.Portal>
  );
}

export function DropdownItem({
  className,
  children,
  ...props
}: M.DropdownMenuItemProps & { children: ReactNode }) {
  return (
    <M.Item
      className={cn(
        "flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-sm max-md:min-h-11 outline-none transition data-[highlighted]:bg-primary-soft",
        className,
      )}
      {...props}
    >
      {children}
    </M.Item>
  );
}

export const DropdownSeparator = (props: M.DropdownMenuSeparatorProps) => (
  <M.Separator className="my-1 h-px bg-border" {...props} />
);
export const DropdownLabel = (props: M.DropdownMenuLabelProps) => (
  <M.Label className="px-2.5 py-1.5 text-xs text-muted-foreground" {...props} />
);
