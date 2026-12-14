import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, Download, FileSpreadsheet, TriangleAlert } from "lucide-react";
import { saveBlob } from "@/api/binary";
import { workforceApi, type ShiftImportResult } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FileDropzone } from "@/components/FileDropzone";
import { TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { toastError } from "@/lib/form";
import { useOrganization } from "@/lib/hooks";
import { formatBytes } from "@/lib/utils";
import { t } from "@/i18n";

const MAX_MB = 5;

/** Импорт смен из Excel: выбор файла -> проверка (dry_run) -> применение. Всё или ничего. */
export function ShiftImportDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const qc = useQueryClient();
  const org = useOrganization();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<ShiftImportResult | null>(null);
  const [busy, setBusy] = useState<"check" | "apply" | "template" | null>(null);
  const limits = org.data
    ? { ...org.data, allowed_extensions: ["xlsx"], file_max_size_mb: MAX_MB }
    : undefined;

  const reset = () => {
    setFile(null);
    setResult(null);
  };
  const close = (o: boolean) => {
    if (!o) reset();
    onOpenChange(o);
  };
  const run = async (dryRun: boolean) => {
    if (!file) return;
    setBusy(dryRun ? "check" : "apply");
    try {
      const r = await workforceApi.importShifts(file, dryRun);
      setResult(r);
      if (r.applied) {
        toast.success(t("shift.import_done", { created: r.created, updated: r.updated }));
        void qc.invalidateQueries({ queryKey: ["shifts"] });
        void qc.invalidateQueries({ queryKey: ["timesheet"] });
        close(false);
      }
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(null);
    }
  };
  const template = async () => {
    setBusy("template");
    try {
      const r = await workforceApi.shiftsTemplate();
      saveBlob(r.blob, r.filename ?? "shifts-template.xlsx");
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(null);
    }
  };
  const ok = result && result.errors.length === 0;

  return (
    <Dialog
      open={open}
      onOpenChange={close}
      title={t("shift.import_title")}
      description={t("shift.import_hint")}
      footer={
        <>
          <Button variant="outline" onClick={() => close(false)}>
            {t("common.cancel")}
          </Button>
          {ok ? (
            <Button
              loading={busy === "apply"}
              disabled={result.created + result.updated === 0}
              onClick={() => run(false)}
            >
              {t("shift.import_apply", { n: result.created + result.updated })}
            </Button>
          ) : (
            <Button loading={busy === "check"} disabled={!file} onClick={() => run(true)}>
              {t("shift.import_check")}
            </Button>
          )}
        </>
      }
    >
      <div className="space-y-4">
        <Button variant="ghost" size="sm" className="-ml-2" loading={busy === "template"} onClick={template}>
          <Download className="size-4" aria-hidden />
          {t("shift.import_template")}
        </Button>
        {file ? (
          <div className="flex min-h-11 items-center gap-3 rounded-2xl bg-muted/60 px-3 py-2">
            <FileSpreadsheet className="size-5 shrink-0 text-success" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{file.name}</p>
              <p className="text-xs text-muted-foreground">{formatBytes(file.size)}</p>
            </div>
            <Button variant="ghost" size="sm" onClick={reset}>
              {t("shift.import_other")}
            </Button>
          </div>
        ) : (
          <FileDropzone
            org={limits}
            label={t("shift.import_drop")}
            hint={t("shift.import_limit", { max: MAX_MB })}
            onFile={(f) => {
              setFile(f);
              setResult(null);
            }}
          />
        )}
        {result && ok && (
          <div role="status" className="flex items-start gap-2 rounded-2xl bg-success/10 p-3 text-sm">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            <span>
              {t("shift.import_ready", {
                total: result.total,
                created: result.created,
                updated: result.updated,
                unchanged: result.unchanged,
              })}
            </span>
          </div>
        )}
        {result && !ok && (
          <div className="space-y-2">
            <p
              role="alert"
              className="flex items-start gap-2 rounded-2xl bg-destructive/10 p-3 text-sm text-destructive"
            >
              <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
              {t("shift.import_has_errors", { n: result.errors.length })}
            </p>
            <div className="max-h-72 overflow-y-auto rounded-2xl border">
              <TableWrap>
                <table className="w-full text-sm">
                  <thead className="sticky top-0 bg-card">
                    <tr>
                      <th className={thCls}>{t("shift.import_row")}</th>
                      <th className={thCls}>{t("shift.import_column")}</th>
                      <th className={thCls}>{t("shift.import_error")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {result.errors.map((e, i) => (
                      <tr key={`${e.row}-${e.field}-${i}`}>
                        <td className={`${tdCls} tabular-nums`}>{e.row}</td>
                        <td className={`${tdCls} whitespace-nowrap`}>
                          {e.field ? t(`shift.import_field.${e.field}`) : "—"}
                        </td>
                        <td className={tdCls}>{e.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableWrap>
            </div>
          </div>
        )}
      </div>
    </Dialog>
  );
}
