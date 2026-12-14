import { useState, type ReactNode } from "react";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/form";
import { t } from "@/i18n";

export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  destructive,
  loading,
  onConfirm,
  children,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  description?: string;
  confirmLabel?: string;
  destructive?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  children?: ReactNode;
}) {
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={description}
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant={destructive ? "destructive" : "default"} loading={loading} onClick={onConfirm}>
            {confirmLabel ?? t("common.confirm")}
          </Button>
        </>
      }
    >
      {children ?? <span />}
    </Dialog>
  );
}

/** Модалка с обязательной/необязательной причиной (transition, deadline и т.п.). */
export function ReasonDialog({
  open,
  onOpenChange,
  title,
  description,
  label,
  required = true,
  confirmLabel,
  loading,
  onSubmit,
  extra,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  description?: string;
  label?: string;
  required?: boolean;
  confirmLabel?: string;
  loading?: boolean;
  onSubmit: (reason: string) => void;
  extra?: ReactNode;
}) {
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);
  const invalid = required && reason.trim().length === 0;
  const tooLong = reason.length > 1000;
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setReason("");
          setTouched(false);
        }
        onOpenChange(o);
      }}
      title={title}
      description={description}
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          setTouched(true);
          if (invalid || tooLong) return;
          onSubmit(reason.trim());
        }}
      >
        {extra}
        <Field
          label={label ?? t("task.reason")}
          required={required}
          error={touched && invalid ? t("validation.required") : tooLong ? t("validation.max_1000") : undefined}
        >
          {(p) => <Textarea {...p} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1100} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={loading}>
            {confirmLabel ?? t("common.confirm")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

/** 409 stale_data: «Данные изменились, обновить?» */
export function StaleDataDialog({ open, onRefresh, onClose }: { open: boolean; onRefresh: () => void; onClose: () => void }) {
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(o) => !o && onClose()}
      title={t("stale.title")}
      description={t("stale.text")}
      confirmLabel={t("stale.refresh")}
      onConfirm={onRefresh}
    />
  );
}
