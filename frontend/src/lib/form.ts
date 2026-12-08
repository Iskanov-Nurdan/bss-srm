import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { toast } from "sonner";
import { ApiError, detailsToFieldErrors, errorMessage, isApiError } from "@/api/errors";

/**
 * Ошибки валидации из details (плоские точечные пути, §0.2) -> setError в RHF.
 * Возвращает true, если хотя бы одно поле проставлено. message всегда уходит тостом.
 */
export function applyApiErrors<T extends FieldValues>(e: unknown, setError?: UseFormSetError<T>): boolean {
  if (!isApiError(e)) {
    toast.error(errorMessage(e));
    return false;
  }
  let applied = false;
  if (e.code === "validation_error" && setError) {
    for (const [path, message] of detailsToFieldErrors(e.details)) {
      if (path === "non_field_errors") continue;
      setError(path as Path<T>, { type: "server", message });
      applied = true;
    }
  }
  toast.error(describeError(e));
  return applied;
}

export function describeError(e: ApiError): string {
  if (e.code === "throttled" && e.retryAfter) return `Слишком много запросов. Повторите через ${e.retryAfter} с.`;
  if (e.code === "validation_error") {
    const nf = e.details.non_field_errors;
    if (Array.isArray(nf) && nf.length) return nf.join(" ");
  }
  return e.message;
}

export function toastError(e: unknown) {
  toast.error(isApiError(e) ? describeError(e) : errorMessage(e));
}
