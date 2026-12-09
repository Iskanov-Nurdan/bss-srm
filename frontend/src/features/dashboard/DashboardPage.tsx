import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, BarChart3, CheckCircle2, ClipboardCheck, Plus, Users, UsersRound, Zap } from "lucide-react";
import { dashboardApi } from "@/api/endpoints";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { HistoryEntry } from "@/components/HistoryEntry";
import { PeriodFilter, usePeriodState } from "@/components/PeriodFilter";
import { UserChip } from "@/components/UserAvatar";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { formatInTimeZone } from "date-fns-tz";
import { ru } from "date-fns/locale";
import { useCan, useDocumentTitle, useMe, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui";
import { t } from "@/i18n";

const DEFAULTS = { preset: "month", date_from: "", date_to: "", department: "" };

const TONES = {
  primary: { card: "from-primary-soft to-card", icon: "bg-primary text-primary-foreground shadow-[0_8px_18px_-6px_var(--primary)]" },
  danger: { card: "from-destructive/12 to-card", icon: "bg-destructive text-white shadow-[0_8px_18px_-6px_var(--destructive)]" },
  warn: { card: "from-warning/18 to-card", icon: "bg-warning text-[oklch(0.25_0.05_70)] shadow-[0_8px_18px_-6px_var(--warning)]" },
  ok: { card: "from-success/15 to-card", icon: "bg-success text-white shadow-[0_8px_18px_-6px_var(--success)]" },
} as const;

function Stat({ label, value, icon, tone = "primary", hint }: { label: string; value: number | string; icon: React.ReactNode; tone?: keyof typeof TONES; hint?: string }) {
  return (
    <Card className={cn("lift flex flex-col gap-3 bg-gradient-to-br p-4 sm:gap-4 sm:p-6", TONES[tone].card)}>
      <span className={cn("flex size-12 shrink-0 items-center justify-center rounded-full", TONES[tone].icon)} aria-hidden>
        {icon}
      </span>
      <div className="min-w-0">
        <p className="text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl">{value}</p>
        <p className="mt-1 text-sm font-medium text-muted-foreground">{label}</p>
        {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </div>
    </Card>
  );
}

function greetingKey(tz: string): "dash.greet_night" | "dash.greet_morning" | "dash.greet_day" | "dash.greet_evening" {
  const h = Number(formatInTimeZone(new Date(), tz, "H"));
  if (h < 5) return "dash.greet_night";
  if (h < 12) return "dash.greet_morning";
  if (h < 18) return "dash.greet_day";
  return "dash.greet_evening";
}

export default function DashboardPage() {
  useDocumentTitle(t("nav.dashboard"));
  const me = useMe();
  const tz = useOrgTz();
  const url = useUrlState(DEFAULTS);
  const canCreate = useCan("tasks.create");
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);
  const isOrg = useCan("dashboard.org");
  const period = usePeriodState(url.get, tz);

  const params = { date_from: period.date_from, date_to: period.date_to, department: period.department, workload_limit: 20 };
  const q = useQuery({ queryKey: ["dashboard", params], queryFn: () => dashboardApi.get(params), placeholderData: (p) => p });
  const d = q.data;
  const personal = d?.scope === "personal";

  return (
    <div>
      <PageHeader
        title={t(greetingKey(tz), { name: me.first_name })}
        description={<span className="first-letter:uppercase">{formatInTimeZone(new Date(), tz, "EEEE, d MMMM yyyy", { locale: ru })}</span>}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setTaskDialog(true)}>
              <Plus className="size-4" aria-hidden />
              {t("dash.quick_create")}
            </Button>
          )
        }
      />
      <div className="mb-6">
        <PeriodFilter
          value={period}
          showDepartment={isOrg}
          onChange={(patch) => url.set({ preset: patch.preset, date_from: patch.date_from, date_to: patch.date_to, department: patch.department })}
        />
      </div>

      {q.isLoading && (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-40 !rounded-card" />
          ))}
        </div>
      )}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {d && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-5">
            {!personal && <Stat label={t("dash.employees")} value={d.totals.employees} icon={<Users className="size-5" />} />}
            <Stat label={t("dash.active")} value={d.totals.active_tasks} icon={<Zap className="size-5" />} />
            <Stat label={t("dash.overdue")} value={d.totals.overdue_tasks} tone={d.totals.overdue_tasks ? "danger" : "primary"} icon={<AlertTriangle className="size-5" />} />
            <Stat label={t("dash.on_review")} value={d.totals.on_review_tasks} tone="warn" icon={<ClipboardCheck className="size-5" />} />
            <Stat label={t("dash.completed")} value={d.totals.completed_tasks} tone="ok" hint={t("dash.created_in_period", { count: d.totals.created_tasks })} icon={<CheckCircle2 className="size-5" />} />
          </div>

          {!personal && (
            <Card className="p-7">
              <h2 className="mb-5 text-lg font-semibold">{t("dash.departments")}</h2>
              {d.departments.length === 0 ? (
                <EmptyState icon={<BarChart3 className="size-7" aria-hidden />} title={t("dash.empty_chart")} description={t("dash.empty_chart_hint")} />
              ) : (
                <div className="h-72" role="img" aria-label={t("dash.departments_chart")}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={d.departments.map((x) => ({ name: x.department.name, active: x.active_tasks, overdue: x.overdue_tasks, completed: x.completed_tasks }))} margin={{ left: -16 }}>
                      <CartesianGrid strokeDasharray="4 6" vertical={false} stroke="var(--border)" />
                      <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={12} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                      <Tooltip cursor={{ fill: "var(--primary-soft)", radius: 12 }} contentStyle={{ background: "var(--card)", border: "none", borderRadius: 16, boxShadow: "var(--shadow-lift)" }} />
                      <Legend iconType="circle" />
                      <Bar dataKey="active" name={t("dash.active")} fill="var(--info)" radius={[8, 8, 0, 0]} />
                      <Bar dataKey="overdue" name={t("dash.overdue")} fill="var(--destructive)" radius={[8, 8, 0, 0]} />
                      <Bar dataKey="completed" name={t("dash.completed")} fill="var(--success)" radius={[8, 8, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          )}

          <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <Card className="overflow-hidden">
              <div className="flex items-center justify-between p-7 pb-3">
                <h2 className="text-lg font-semibold">{t("dash.workload")}</h2>
                {!personal && me.permissions.includes("reports.view") && (
                  <Link to="/reports?tab=employees" className="text-sm text-primary hover:underline">
                    {t("dash.all_employees")}
                  </Link>
                )}
              </div>
              {d.workload.length === 0 ? (
                <EmptyState icon={<UsersRound className="size-7" aria-hidden />} title={t("common.no_data")} description={t("dash.empty_workload_hint")} />
              ) : (
                <TableWrap>
                  <table className="w-full text-sm">
                    <thead>
                      <tr>
                        <th className={thCls}>{t("dash.employee")}</th>
                        <th className={thCls}>{t("dash.active")}</th>
                        <th className={thCls}>{t("dash.overdue")}</th>
                        <th className={thCls}>{t("dash.critical_high")}</th>
                        <th className={thCls}>{t("dash.points")}</th>
                        <th className={thCls}>{t("dash.nearest")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.workload.map((w) => (
                        <tr key={w.user.id} className={cn(w.overdue_tasks > 0 && "bg-destructive/5")}>
                          <td className={tdCls}>
                            <Link to={`/employees/employee/${w.user.id}`} className="hover:text-primary hover:underline">
                              <UserChip user={w.user} />
                            </Link>
                          </td>
                          <td className={cn(tdCls, "tabular-nums")}>{w.active_tasks}</td>
                          <td className={cn(tdCls, "tabular-nums", w.overdue_tasks > 0 && "font-semibold text-destructive")}>{w.overdue_tasks}</td>
                          <td className={cn(tdCls, "tabular-nums")}>
                            {w.critical_tasks} / {w.high_tasks}
                          </td>
                          <td className={cn(tdCls, "font-semibold tabular-nums")}>{w.load_points}</td>
                          <td className={cn(tdCls, "whitespace-nowrap text-muted-foreground")}>{formatDateTime(w.nearest_deadline, tz)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </TableWrap>
              )}
            </Card>
            <Card className="p-7">
              <h2 className="mb-5 text-lg font-semibold">{t("dash.recent")}</h2>
              {d.recent_activity.length === 0 ? (
                <EmptyState icon={<Activity className="size-7" aria-hidden />} title={t("history.empty")} description={t("dash.empty_recent_hint")} />
              ) : (
                <ul className="space-y-4">
                  {d.recent_activity.map((a) => (
                    <HistoryEntry key={a.id} actor={a.actor} event={a.event} oldValue={a.old_value} newValue={a.new_value} createdAt={a.created_at} task={a.task} document={a.document} />
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
