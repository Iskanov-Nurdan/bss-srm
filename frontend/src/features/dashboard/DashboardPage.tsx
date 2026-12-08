import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, CheckCircle2, ClipboardCheck, Plus, Users, Zap } from "lucide-react";
import { dashboardApi } from "@/api/endpoints";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { HistoryEntry } from "@/components/HistoryEntry";
import { PeriodFilter, usePeriodState } from "@/components/PeriodFilter";
import { UserChip } from "@/components/UserAvatar";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { useCan, useDocumentTitle, useMe, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui";
import { t } from "@/i18n";

const DEFAULTS = { preset: "month", date_from: "", date_to: "", department: "" };

function Stat({ label, value, icon, tone, hint }: { label: string; value: number | string; icon: React.ReactNode; tone?: "danger" | "warn" | "ok"; hint?: string }) {
  return (
    <Card className="flex items-start gap-3 p-4">
      <span
        className={cn(
          "flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary",
          tone === "danger" && "bg-destructive/10 text-destructive",
          tone === "warn" && "bg-warning/15 text-[color-mix(in_oklch,var(--warning)_65%,var(--foreground))]",
          tone === "ok" && "bg-success/12 text-success",
        )}
        aria-hidden
      >
        {icon}
      </span>
      <div className="min-w-0">
        <p className="text-sm text-muted-foreground">{label}</p>
        <p className="text-2xl font-semibold tracking-tight tabular-nums">{value}</p>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
    </Card>
  );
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
        title={t("nav.dashboard")}
        description={personal || !isOrg ? t("dash.personal_hint", { name: me.first_name }) : d ? t("dash.period", { from: d.period.date_from.split("-").reverse().join("."), to: d.period.date_to.split("-").reverse().join(".") }) : undefined}
        actions={
          canCreate && (
            <Button onClick={() => setTaskDialog(true)}>
              <Plus className="size-4" aria-hidden />
              {t("dash.quick_create")}
            </Button>
          )
        }
      />
      <div className="mb-5">
        <PeriodFilter
          value={period}
          showDepartment={isOrg}
          onChange={(patch) => url.set({ preset: patch.preset, date_from: patch.date_from, date_to: patch.date_to, department: patch.department })}
        />
      </div>

      {q.isLoading && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      )}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {d && (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            {!personal && <Stat label={t("dash.employees")} value={d.totals.employees} icon={<Users className="size-5" />} />}
            <Stat label={t("dash.active")} value={d.totals.active_tasks} icon={<Zap className="size-5" />} />
            <Stat label={t("dash.overdue")} value={d.totals.overdue_tasks} tone={d.totals.overdue_tasks ? "danger" : undefined} icon={<AlertTriangle className="size-5" />} />
            <Stat label={t("dash.on_review")} value={d.totals.on_review_tasks} tone="warn" icon={<ClipboardCheck className="size-5" />} />
            <Stat label={t("dash.completed")} value={d.totals.completed_tasks} tone="ok" hint={t("dash.created_in_period", { count: d.totals.created_tasks })} icon={<CheckCircle2 className="size-5" />} />
          </div>

          {!personal && (
            <Card className="p-5">
              <h2 className="mb-4 text-base font-semibold">{t("dash.departments")}</h2>
              {d.departments.length === 0 ? (
                <EmptyState title={t("common.no_data")} />
              ) : (
                <div className="h-72" role="img" aria-label={t("dash.departments_chart")}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={d.departments.map((x) => ({ name: x.department.name, active: x.active_tasks, overdue: x.overdue_tasks, completed: x.completed_tasks }))} margin={{ left: -16 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
                      <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={12} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                      <Tooltip cursor={{ fill: "var(--muted)" }} contentStyle={{ background: "var(--card)", border: "1px solid var(--border)", borderRadius: 8 }} />
                      <Legend />
                      <Bar dataKey="active" name={t("dash.active")} fill="var(--info)" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="overdue" name={t("dash.overdue")} fill="var(--destructive)" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="completed" name={t("dash.completed")} fill="var(--success)" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          )}

          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Card className="overflow-hidden">
              <div className="flex items-center justify-between p-5 pb-3">
                <h2 className="text-base font-semibold">{t("dash.workload")}</h2>
                {!personal && me.permissions.includes("reports.view") && (
                  <Link to="/reports?tab=employees" className="text-sm text-primary hover:underline">
                    {t("dash.all_employees")}
                  </Link>
                )}
              </div>
              {d.workload.length === 0 ? (
                <EmptyState title={t("common.no_data")} />
              ) : (
                <TableWrap>
                  <table className="w-full text-sm">
                    <thead className="border-y bg-muted/40">
                      <tr>
                        <th className={thCls}>{t("dash.employee")}</th>
                        <th className={thCls}>{t("dash.active")}</th>
                        <th className={thCls}>{t("dash.overdue")}</th>
                        <th className={thCls}>{t("dash.critical_high")}</th>
                        <th className={thCls}>{t("dash.points")}</th>
                        <th className={thCls}>{t("dash.nearest")}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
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
            <Card className="p-5">
              <h2 className="mb-4 text-base font-semibold">{t("dash.recent")}</h2>
              {d.recent_activity.length === 0 ? (
                <EmptyState title={t("history.empty")} />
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
