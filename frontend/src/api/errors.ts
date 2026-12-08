import type { ApiErrorBody, ApiErrorDetails } from "./types";

export class ApiError extends Error {
  status: number;
  code: string;
  details: ApiErrorDetails;
  retryAfter?: number;

  constructor(status: number, code: string, message: string, details: ApiErrorDetails = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    const ra = details.retry_after;
    if (typeof ra === "number") this.retryAfter = ra;
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError;
}

const NETWORK_MESSAGE = "Нет связи с сервером. Проверьте подключение и повторите попытку.";
const UNAVAILABLE_MESSAGE = "Сервис временно недоступен. Повторите попытку позже.";

function isBody(data: unknown): data is ApiErrorBody {
  return (
    typeof data === "object" &&
    data !== null &&
    "error" in data &&
    typeof (data as ApiErrorBody).error === "object" &&
    (data as ApiErrorBody).error !== null &&
    typeof (data as ApiErrorBody).error.code === "string"
  );
}

/** Приводит тело ответа к ApiError. Не-JSON и обрыв сети -> code "network" (§0.2). */
export function toApiError(status: number, data: unknown): ApiError {
  if (isBody(data)) {
    const { code, message, details } = data.error;
    return new ApiError(status, code, message, details ?? {});
  }
  if (status === 0) return new ApiError(0, "network", NETWORK_MESSAGE);
  if (status === 502 || status === 503 || status === 504) {
    return new ApiError(status, "service_unavailable", UNAVAILABLE_MESSAGE);
  }
  return new ApiError(status, "network", NETWORK_MESSAGE);
}

/** Для responseType: "blob" ошибки приходят blob-ом: читаем как текст и парсим JSON. */
export async function parseBlobError(status: number, blob: Blob): Promise<ApiError> {
  try {
    const text = await blob.text();
    return toApiError(status, JSON.parse(text));
  } catch {
    return toApiError(status, null);
  }
}

/** Плоские ошибки details -> [путь, сообщение] для RHF setError. */
export function detailsToFieldErrors(details: ApiErrorDetails): [string, string][] {
  const out: [string, string][] = [];
  for (const [path, value] of Object.entries(details)) {
    if (Array.isArray(value)) out.push([path, value.join(" ")]);
    else if (typeof value === "string") out.push([path, value]);
  }
  return out;
}

export function errorMessage(e: unknown): string {
  if (isApiError(e)) return e.message;
  if (e instanceof Error) return e.message;
  return "Неизвестная ошибка";
}
