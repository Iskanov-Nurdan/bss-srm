import { addDays, endOfMonth, endOfQuarter, format, startOfMonth, startOfQuarter, startOfWeek } from "date-fns";

export type PeriodPreset = "week" | "month" | "quarter" | "custom";

function parsePlain(s: string): Date {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}
const fmt = (d: Date) => format(d, "yyyy-MM-dd");

/** Границы пресета для «сегодня» в поясе организации (plain date, без сдвигов поясов). */
export function presetRange(preset: Exclude<PeriodPreset, "custom">, today: string): { date_from: string; date_to: string } {
  const d = parsePlain(today);
  if (preset === "week") {
    const s = startOfWeek(d, { weekStartsOn: 1 });
    return { date_from: fmt(s), date_to: fmt(addDays(s, 6)) };
  }
  if (preset === "month") return { date_from: fmt(startOfMonth(d)), date_to: fmt(endOfMonth(d)) };
  return { date_from: fmt(startOfQuarter(d)), date_to: fmt(endOfQuarter(d)) };
}
