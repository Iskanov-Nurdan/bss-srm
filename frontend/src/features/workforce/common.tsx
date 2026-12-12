import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { addDays, addMonths, format, parseISO, startOfISOWeek } from "date-fns";
import { ru } from "date-fns/locale";
import { workforceApi, type DayStatus, type RequestStatus, type SwapStatus } from "@/api/workforce";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { Badge } from "@/components/ui/misc";
import { useVisibleDepartments } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/** 486 -> "8 ч 6 мин", 45 -> "45 мин", 0 -> "0". */
export function formatMinutes(n: number | null | undefined): string {
  if (!n) return "0";
  const h = Math.floor(n / 60);
  const m = n % 60;
  if (!h) return t("wf.minutes", { n: m });
  return m ? t("wf.hours_short", { h, m }) : `${h} ч`;
}

/** Часы с одним знаком для итогов табеля: 486 -> "8,1". */
export function hoursShort(n: number): string {
  return (n / 60).toLocaleString("ru-RU", { maximumFractionDigits: 1 });
}

export const DAY_CLS: Record<DayStatus, string> = {
  scheduled: "bg-muted text-muted-foreground border-border",
  present: "bg-success/12 text-success border-success/30",
  late: "bg-warning/15 text-[color-mix(in_oklch,var(--warning)_60%,var(--foreground))] border-warning/40",
  absent: "bg-destructive/10 text-destructive border-destructive/30",
  day_off: "bg-transparent text-muted-foreground/70 border-transparent",
  holiday: "bg-info/10 text-info border-info/30",
  incomplete:
    "bg-warning/15 text-[color-mix(in_oklch,var(--warning)_60%,var(--foreground))] border-warning/40",
  sick: "bg-info/10 text-info border-info/30",
  vacation: "bg-primary-soft text-primary border-primary/30",
  excused: "bg-muted text-foreground/80 border-border",
  unpaid: "bg-muted text-muted-foreground border-border",
  trip: "bg-success/10 text-foreground/80 border-success/25",
};

export function DayStatusBadge({ status, className }: { status: DayStatus; className?: string }) {
  return <Badge className={cn(DAY_CLS[status], className)}>{t(`day.status.${status}`)}</Badge>;
}

const RQ_CLS: Record<RequestStatus, string> = {
  pending: "bg-warning/15 text-[color-mix(in_oklch,var(--warning)_60%,var(--foreground))] border-warning/40",
  approved: "bg-success/12 text-success border-success/30",
  rejected: "bg-destructive/10 text-destructive border-destructive/30",
  cancelled: "bg-muted text-muted-foreground border-border",
};

export function RequestStatusBadge({ status }: { status: RequestStatus }) {
  return <Badge className={RQ_CLS[status]}>{t(`rq.status.${status}`)}</Badge>;
}

const SWAP_CLS: Record<SwapStatus, string> = {
  pending_peer: RQ_CLS.pending,
  pending_manager: "bg-info/10 text-info border-info/30",
  approved: RQ_CLS.approved,
  rejected: RQ_CLS.rejected,
  cancelled: RQ_CLS.cancelled,
};

export function SwapStatusBadge({ status }: { status: SwapStatus }) {
  return <Badge className={SWAP_CLS[status]}>{t(`swap.status.${status}`)}</Badge>;
}

export function useBranches(activeOnly = true) {
  return useQuery({
    queryKey: ["branches", activeOnly ? "active" : "all"],
    queryFn: () => workforceApi.branches(activeOnly ? { is_active: true } : undefined),
    staleTime: 60_000,
  });
}

/** Фильтр «отдел»: только me.visible_department_ids. */
export function DepartmentFilter({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  className?: string;
}) {
  const depts = useVisibleDepartments();
  if (!depts.data.length) return null;
  return (
    <Select
      aria-label={t("wf.department")}
      className={cn("w-full sm:w-52", className)}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="">{t("wf.all_departments")}</option>
      {depts.data.map((d) => (
        <option key={d.id} value={d.id}>
          {d.name}
        </option>
      ))}
    </Select>
  );
}

export function BranchFilter({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  className?: string;
}) {
  const branches = useBranches();
  if (!branches.data?.length) return null;
  return (
    <Select
      aria-label={t("wf.branch")}
      className={cn("w-full sm:w-52", className)}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="">{t("wf.all_branches")}</option>
      {branches.data.map((b) => (
        <option key={b.id} value={b.id}>
          {b.name}
        </option>
      ))}
    </Select>
  );
}

/** Переключатель периода: «‹ подпись ›» + «Сегодня». */
export function PeriodSwitcher({
  label,
  onPrev,
  onNext,
  onToday,
}: {
  label: string;
  onPrev: () => void;
  onNext: () => void;
  onToday?: () => void;
}) {
  return (
    <div className="flex w-full min-w-0 items-center gap-1 sm:w-auto">
      <Button variant="outline" size="icon" className="shrink-0" aria-label={t("wf.prev")} onClick={onPrev}>
        <ChevronLeft className="size-4" aria-hidden />
      </Button>
      <span className="min-w-0 flex-1 truncate px-1 text-center text-sm font-semibold capitalize sm:min-w-44 sm:px-2">
        {label}
      </span>
      <Button variant="outline" size="icon" className="shrink-0" aria-label={t("wf.next")} onClick={onNext}>
        <ChevronRight className="size-4" aria-hidden />
      </Button>
      {onToday && (
        <Button variant="ghost" size="sm" className="shrink-0" onClick={onToday}>
          {t("wf.today")}
        </Button>
      )}
    </div>
  );
}

// ---------- даты без времени (YYYY-MM-DD), без сдвигов поясов ----------
export const isoDate = (d: Date) => format(d, "yyyy-MM-dd");
export const weekStart = (day: string) => isoDate(startOfISOWeek(parseISO(day)));
export const shiftDays = (day: string, n: number) => isoDate(addDays(parseISO(day), n));
export const weekDates = (monday: string) => Array.from({ length: 7 }, (_, i) => shiftDays(monday, i));
export const monthOf = (day: string) => day.slice(0, 7);
export const shiftMonth = (month: string, n: number) =>
  format(addMonths(parseISO(`${month}-01`), n), "yyyy-MM");
export const monthLabel = (month: string) => format(parseISO(`${month}-01`), "LLLL yyyy", { locale: ru });
export const dayShort = (day: string) => format(parseISO(day), "EEEEEE d", { locale: ru });
export const dayLong = (day: string) => format(parseISO(day), "EEEE, d MMMM", { locale: ru });
export const isWeekend = (day: string) => [0, 6].includes(parseISO(day).getDay());

export const WEEKDAY_LABELS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
