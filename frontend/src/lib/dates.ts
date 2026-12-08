import { formatInTimeZone, fromZonedTime, toZonedTime } from "date-fns-tz";
import { ru } from "date-fns/locale";
import { useAuthStore } from "@/stores/auth";

export const DEFAULT_TZ = "Asia/Bishkek";

/** Пояс организации из /auth/me/. */
export function getOrgTz(): string {
  return useAuthStore.getState().me?.organization.timezone ?? DEFAULT_TZ;
}

export function useOrgTz(): string {
  return useAuthStore((s) => s.me?.organization.timezone ?? DEFAULT_TZ);
}

function toDate(v: string | Date): Date {
  return v instanceof Date ? v : new Date(v);
}

/** Форматирует момент времени в поясе организации. */
export function formatDateTime(v: string | Date | null | undefined, tz = getOrgTz(), pattern = "dd.MM.yyyy HH:mm"): string {
  if (!v) return "—";
  const d = toDate(v);
  if (Number.isNaN(d.getTime())) return "—";
  return formatInTimeZone(d, tz, pattern, { locale: ru });
}

export function formatDate(v: string | Date | null | undefined, tz = getOrgTz()): string {
  return formatDateTime(v, tz, "dd.MM.yyyy");
}

/** "YYYY-MM-DD" (дата без времени) -> "дд.мм.гггг", без сдвига поясов. */
export function formatPlainDate(v: string | null | undefined): string {
  if (!v) return "—";
  const [y, m, d] = v.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

/** UTC-момент -> Date, у которого локальные компоненты равны времени в поясе организации. */
export function toOrgTz(v: string | Date, tz = getOrgTz()): Date {
  return toZonedTime(toDate(v), tz);
}

/** Локальное время организации (Date с «настенными» компонентами) -> ISO UTC с Z. */
export function fromOrgTzToUtc(local: Date | string, tz = getOrgTz()): string {
  return fromZonedTime(local, tz).toISOString().replace(/\.\d{3}Z$/, "Z");
}

/** ISO UTC -> значение для input[type=datetime-local] в поясе организации. */
export function toInputDateTime(v: string | null | undefined, tz = getOrgTz()): string {
  if (!v) return "";
  return formatInTimeZone(new Date(v), tz, "yyyy-MM-dd'T'HH:mm");
}

/** Значение input[type=datetime-local] (время организации) -> ISO UTC. */
export function fromInputDateTime(v: string, tz = getOrgTz()): string | null {
  if (!v) return null;
  return fromOrgTzToUtc(v.length === 16 ? `${v}:00` : v, tz);
}

/** Сегодняшняя дата в поясе организации, "YYYY-MM-DD". */
export function todayInTz(tz = getOrgTz()): string {
  return formatInTimeZone(new Date(), tz, "yyyy-MM-dd");
}

export function formatRelativeTime(v: string): string {
  const diff = Date.now() - new Date(v).getTime();
  const min = Math.round(diff / 60000);
  if (min < 1) return "только что";
  if (min < 60) return `${min} мин назад`;
  const h = Math.round(min / 60);
  if (h < 24) return `${h} ч назад`;
  return formatDateTime(v);
}
