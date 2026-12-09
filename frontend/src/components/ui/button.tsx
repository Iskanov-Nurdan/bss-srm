import { forwardRef, type ButtonHTMLAttributes } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

type Variant = "default" | "secondary" | "outline" | "ghost" | "destructive";
type Size = "sm" | "md" | "icon";

const variants: Record<Variant, string> = {
  default: "bg-primary text-primary-foreground shadow-[0_6px_16px_-6px_var(--primary)] hover:-translate-y-px hover:brightness-110 active:translate-y-0",
  secondary: "bg-primary-soft text-primary hover:brightness-95",
  outline: "border border-border bg-card shadow-soft hover:bg-primary-soft/60",
  ghost: "hover:bg-primary-soft/70",
  destructive: "bg-destructive text-white shadow-[0_6px_16px_-6px_var(--destructive)] hover:brightness-110",
};
const sizes: Record<Size, string> = {
  sm: "h-9 max-md:h-11 px-4 text-sm gap-1.5",
  md: "h-11 px-5 text-sm gap-2",
  icon: "size-10 max-md:size-11",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "default", size = "md", loading, disabled, children, type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-medium whitespace-nowrap transition duration-200 disabled:pointer-events-none disabled:opacity-50",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    >
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
});
