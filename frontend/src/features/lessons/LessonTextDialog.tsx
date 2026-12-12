import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/form";
import { t } from "@/i18n";

/** Одно текстовое поле (тема или причина, до 255 символов). Монтируется на время открытия. */
export function LessonTextDialog({
  title,
  label,
  initial = "",
  required = true,
  confirmLabel,
  destructive,
  onClose,
  onSubmit,
}: {
  title: string;
  label: string;
  initial?: string;
  required?: boolean;
  confirmLabel: string;
  destructive?: boolean;
  onClose: () => void;
  onSubmit: (value: string) => Promise<void>;
}) {
  const [value, setValue] = useState(initial);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const invalid = required && !value.trim();
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={title}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setTouched(true);
          if (invalid) return;
          setBusy(true);
          await onSubmit(value.trim());
          setBusy(false);
        }}
      >
        <Field label={label} required={required} error={touched && invalid ? t("validation.required") : undefined}>
          {(p) => <Input {...p} value={value} maxLength={255} onChange={(e) => setValue(e.target.value)} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" variant={destructive ? "destructive" : "default"} loading={busy}>
            {confirmLabel}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
