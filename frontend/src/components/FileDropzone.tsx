import { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";
import { cn, extOf, formatBytes } from "@/lib/utils";
import type { Organization } from "@/api/types";
import { t } from "@/i18n";

/** Проверка размера и расширения по /organization/ до отправки. Возвращает текст ошибки или null. */
export function validateFile(file: File, org: Organization | undefined): string | null {
  if (!org) return null;
  const ext = extOf(file.name);
  if (!org.allowed_extensions.includes(ext)) return t("file.bad_ext", { name: file.name });
  if (file.size > org.file_max_size_mb * 1024 * 1024) return t("file.too_big", { name: file.name, max: org.file_max_size_mb });
  return null;
}

export function FileDropzone({
  org,
  onFile,
  disabled,
  progress,
  hint,
  label,
}: {
  org: Organization | undefined;
  onFile: (file: File) => void;
  disabled?: boolean;
  /** 0..1 — идёт загрузка. */
  progress?: number | null;
  hint?: string;
  label?: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handle = (file: File | undefined) => {
    if (!file) return;
    const err = validateFile(file, org);
    setError(err);
    if (!err) onFile(file);
  };
  const accept = org?.allowed_extensions.map((e) => `.${e}`).join(",");

  return (
    <div>
      <button
        type="button"
        disabled={disabled}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          handle(e.dataTransfer.files[0]);
        }}
        className={cn(
          "flex w-full flex-col items-center gap-1.5 rounded-card border-2 border-dashed px-4 py-6 text-center transition",
          over ? "border-primary bg-primary-soft" : "border-input hover:bg-muted",
          disabled && "opacity-60",
        )}
      >
        <UploadCloud className="size-6 text-muted-foreground" aria-hidden />
        <span className="text-sm font-medium">{label ?? t("file.drop")}</span>
        <span className="text-xs text-muted-foreground">
          {hint ?? (org ? t("file.limit", { max: org.file_max_size_mb, size: formatBytes(org.file_max_size_mb * 1024 * 1024) }) : "")}
        </span>
        {progress != null && (
          <span className="mt-1 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100}>
            <span className="block h-full bg-primary transition-all" style={{ width: `${progress * 100}%` }} />
          </span>
        )}
      </button>
      <input ref={input} type="file" className="sr-only" tabIndex={-1} accept={accept} aria-label={t("file.choose")} onChange={(e) => { handle(e.target.files?.[0]); e.target.value = ""; }} />
      {error && (
        <p role="alert" className="mt-1.5 text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
