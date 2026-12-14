import {
  forwardRef,
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type TextareaHTMLAttributes,
} from "react";
import { cn } from "@/lib/utils";
import { pillControl } from "./select";

/** Единый Select приложения — капсульный (Pill) выпадающий список, см. ./select.tsx */
export { Select } from "./select";

const control =
  "block w-full rounded-control border border-transparent bg-muted/70 px-4 text-sm shadow-[inset_0_0_0_1px_var(--border)] hover:bg-muted placeholder:text-muted-foreground/70 transition focus-visible:bg-card focus-visible:outline-2 focus-visible:outline-offset-0 disabled:opacity-60 aria-[invalid=true]:shadow-[inset_0_0_0_1px_var(--destructive)]";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...props },
  ref,
) {
  // Однострочные поля — та же капсула, что и Select (фильтры, поиск, даты в одном ряду выглядят единообразно)
  return (
    <input
      ref={ref}
      className={cn(pillControl, "block h-11 w-full px-4 placeholder:text-muted-foreground/70", className)}
      {...props}
    />
  );
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className, ...props }, ref) {
    return <textarea ref={ref} className={cn(control, "min-h-24 py-3", className)} {...props} />;
  },
);

export const Checkbox = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Checkbox(
  { className, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      type="checkbox"
      className={cn("size-4 max-md:size-5 rounded-md border-input accent-[var(--primary)]", className)}
      {...props}
    />
  );
});

interface FieldProps {
  label: string;
  error?: string;
  hint?: ReactNode;
  required?: boolean;
  className?: string;
  children: (props: { id: string; "aria-invalid": boolean; "aria-describedby"?: string }) => ReactNode;
}

/** Подпись + контрол + ошибка; id связывает label и поле. */
export function Field({ label, error, hint, required, className, children }: FieldProps) {
  const id = useId();
  const descId = error || hint ? `${id}-desc` : undefined;
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={id} className="block text-sm font-medium text-foreground/90">
        {label}
        {required && (
          <span className="ml-0.5 text-destructive" aria-hidden>
            *
          </span>
        )}
      </label>
      {children({ id, "aria-invalid": !!error, "aria-describedby": descId })}
      {error ? (
        <p id={descId} role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : hint ? (
        <p id={descId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
