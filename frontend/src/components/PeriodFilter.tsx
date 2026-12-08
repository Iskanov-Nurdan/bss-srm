import { Input, Select } from "@/components/ui/form";
import { presetRange, type PeriodPreset } from "@/lib/period";
import { todayInTz, useOrgTz } from "@/lib/dates";
import { useVisibleDepartments } from "@/lib/hooks";
import { t } from "@/i18n";

export interface PeriodState {
  preset: PeriodPreset;
  date_from: string;
  date_to: string;
  department: string;
}

/** Фильтр периода (пресеты и произвольный диапазон) и отдела (только visible_department_ids). */
export function PeriodFilter({
  value,
  onChange,
  showDepartment = true,
}: {
  value: PeriodState;
  onChange: (patch: Partial<PeriodState>) => void;
  showDepartment?: boolean;
}) {
  const tz = useOrgTz();
  const departments = useVisibleDepartments();
  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className="block text-xs font-medium text-muted-foreground">
        {t("period.label")}
        <Select
          className="mt-1 w-auto text-foreground"
          value={value.preset}
          onChange={(e) => {
            const preset = e.target.value as PeriodPreset;
            if (preset === "custom") onChange({ preset });
            else onChange({ preset, ...presetRange(preset, todayInTz(tz)) });
          }}
        >
          <option value="week">{t("period.week")}</option>
          <option value="month">{t("period.month")}</option>
          <option value="quarter">{t("period.quarter")}</option>
          <option value="custom">{t("period.custom")}</option>
        </Select>
      </label>
      {value.preset === "custom" && (
        <>
          <label className="block text-xs font-medium text-muted-foreground">
            {t("period.from")}
            <Input type="date" className="mt-1 text-foreground" value={value.date_from} max={value.date_to || undefined} onChange={(e) => onChange({ date_from: e.target.value })} />
          </label>
          <label className="block text-xs font-medium text-muted-foreground">
            {t("period.to")}
            <Input type="date" className="mt-1 text-foreground" value={value.date_to} min={value.date_from || undefined} onChange={(e) => onChange({ date_to: e.target.value })} />
          </label>
        </>
      )}
      {showDepartment && (
        <label className="block text-xs font-medium text-muted-foreground">
          {t("task.department")}
          <Select className="mt-1 w-auto text-foreground" value={value.department} onChange={(e) => onChange({ department: e.target.value })}>
            <option value="">{t("task.all_departments")}</option>
            {departments.data.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
        </label>
      )}
    </div>
  );
}

/** Состояние фильтра из URL; пресет по умолчанию — «этот месяц». */
export function usePeriodState(get: (k: "preset" | "date_from" | "date_to" | "department") => string, tz: string): PeriodState {
  const preset = (get("preset") || "month") as PeriodPreset;
  const range = preset === "custom" ? { date_from: get("date_from"), date_to: get("date_to") } : presetRange(preset, todayInTz(tz));
  return { preset, ...range, department: get("department") };
}
