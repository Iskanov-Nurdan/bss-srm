import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowDown, ArrowUp, Download } from "lucide-react";
import { reportsApi, filesApi } from "@/api/endpoints";
import { saveBlob } from "@/api/binary";
import { TASK_PRIORITIES, TASK_STATUSES, type ExportFormat, type ReportKind } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { PeriodFilter, usePeriodState } from "@/components/PeriodFilter";
import { UserChip } from "@/components/UserAvatar";
import { useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useCan, useDebouncedValue, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { num, pct } from "@/lib/utils";
import { ActivityPanel, StatsPanel } from "@/features/employees/EmployeeTabs";
import type { UserShort } from "@/api/types";
import { t } from "@/i18n";

type Tab = "overview" | "departments" | "employees";
const DEFAULTS = { tab: "overview", preset: "month", date_from: "", date_to: "", department: "", search: "", ordering: "full_name" };
const FORMATS: ExportFormat[] = ["xlsx", "pdf", "csv"];

const tooltipStyle = { background: "var(--card)", border: "1px solid var(--border)", borderRadius: 8 };

function Kpi({ label, value }: { label: string; value: string | number }) {
  return (
    <Card className="p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}</p>
    </Card>
  );
}

function ExportButtons({ report, params }: { report: ReportKind; params: Record<string, unknown> }) {
  const [busy, setBusy] = useState<ExportFormat | null>(null);
  const run = async (format: ExportFormat) => {
    if (busy) return;
    setBusy(format);
    try {
      const r = await filesApi.reportExport(report, { ...params, format });
      saveBlob(r.blob, r.filename ?? `report-${report}.${format}`);
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={t("reports.export")}>
      {FORMATS.map((f) => (
        <Button key={f} variant="outline" size="sm" loading={busy === f} disabled={busy !== null && busy !== f} onClick={() => void run(f)}>
          <Download className="size-4" aria-hidden />
          {f.toUpperCase()}
        </Button>
      ))}
    </div>
  );
}

function SortTh({ label, field, ordering, onSort }: { label: string; field: string; ordering: string; onSort: (v: string) => void }) {
  const active = ordering === field || ordering === `-${field}`;
  const desc = ordering === `-${field}`;
  return (
    <th className={thCls} aria-sort={active ? (desc ? "descending" : "ascending") : "none"}>
      <button className="inline-flex items-center gap-1 uppercase hover:text-foreground" onClick={() => onSort(active && !desc ? `-${field}` : field)}>
        {label}
        {active && (desc ? <ArrowDown className="size-3" aria-hidden /> : <ArrowUp className="size-3" aria-hidden />)}
      </button>
    </th>
  );
}

export default function ReportsPage() {
  useDocumentTitle(t("nav.reports"));
  const tz = useOrgTz();
  const url = useUrlState(DEFAULTS);
  const canExport = useCan("reports.export");
  const tab = url.get("tab") as Tab;
  const period = usePeriodState(url.get, tz);
  const ordering = url.get("ordering");
  const [searchText, setSearchText] = useState(url.get("search"));
  const search = useDebouncedValue(searchText, 300);
  const [drawer, setDrawer] = useState<UserShort | null>(null);

  const base = { date_from: period.date_from, date_to: period.date_to, department: period.department };
  const overview = useQuery({ queryKey: ["reports", "overview", base], queryFn: () => reportsApi.overview(base), enabled: tab === "overview" });
  const depts = useQuery({ queryKey: ["reports", "departments", base], queryFn: () => reportsApi.departments(base), enabled: tab === "departments" });
  const empParams = { ...base, search, ordering };
  const emps = useQuery({ queryKey: ["reports", "employees", empParams], queryFn: () => reportsApi.employees(empParams), enabled: tab === "employees" });

  const exportParams = tab === "employees" ? empParams : base;
  const o = overview.data;

  return (
    <div>
      <PageHeader title={t("nav.reports")} actions={canExport && <ExportButtons report={tab} params={exportParams} />} />
      <Tabs
        label={t("reports.sections")}
        items={[
          { value: "overview", label: t("reports.tab_org") },
          { value: "departments", label: t("reports.tab_departments") },
          { value: "employees", label: t("reports.tab_employees") },
        ]}
        value={tab}
        onChange={(v) => url.set({ tab: v })}
        className="mb-4"
      />
      <div className="mb-5">
        <PeriodFilter value={period} onChange={(p) => url.set({ preset: p.preset, date_from: p.date_from, date_to: p.date_to, department: p.department })} />
      </div>

      {tab === "overview" && (
        <>
          {overview.isLoading && <Skeleton className="h-64" />}
          {overview.isError && (
            <Card>
              <ErrorState onRetry={() => overview.refetch()} />
            </Card>
          )}
          {o && (
            <div className="space-y-5">
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-7">
                <Kpi label={t("reports.created")} value={o.totals.created} />
                <Kpi label={t("reports.completed")} value={o.totals.completed} />
                <Kpi label={t("reports.open_now")} value={o.totals.open_now} />
                <Kpi label={t("reports.overdue_now")} value={o.totals.overdue_now} />
                <Kpi label={t("emp.became_overdue")} value={o.totals.became_overdue} />
                <Kpi label={t("emp.on_time_rate")} value={pct(o.totals.on_time_rate)} />
                <Kpi label={t("emp.avg_hours")} value={num(o.totals.avg_completion_hours)} />
              </div>
              <Card className="p-5">
                <h2 className="mb-3 text-base font-semibold">{t("reports.trend")}</h2>
                <div className="h-72" role="img" aria-label={t("reports.trend")}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={o.trend} margin={{ left: -20 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
                      <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5).split("-").reverse().join(".")} tickLine={false} axisLine={false} fontSize={12} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Legend />
                      <Line type="monotone" dataKey="created" name={t("reports.created")} stroke="var(--info)" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="completed" name={t("reports.completed")} stroke="var(--success)" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              <div className="grid gap-5 lg:grid-cols-2">
                <Card className="p-5">
                  <h2 className="mb-3 text-base font-semibold">{t("reports.by_status")}</h2>
                  <div className="h-64" role="img" aria-label={t("reports.by_status")}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={TASK_STATUSES.map((s) => ({ name: t(`status.${s}`), value: o.by_status[s] ?? 0 }))} layout="vertical" margin={{ left: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--border)" />
                        <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                        <YAxis type="category" dataKey="name" width={100} tickLine={false} axisLine={false} fontSize={12} />
                        <Tooltip cursor={{ fill: "var(--muted)" }} contentStyle={tooltipStyle} />
                        <Bar dataKey="value" name={t("reports.tasks")} fill="var(--primary)" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
                <Card className="p-5">
                  <h2 className="mb-3 text-base font-semibold">{t("reports.by_priority")}</h2>
                  <div className="h-64" role="img" aria-label={t("reports.by_priority")}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={TASK_PRIORITIES.map((s) => ({ name: t(`priority.${s}`), value: o.by_priority[s] ?? 0 }))} margin={{ left: -20 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
                        <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={12} />
                        <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                        <Tooltip cursor={{ fill: "var(--muted)" }} contentStyle={tooltipStyle} />
                        <Bar dataKey="value" name={t("reports.tasks")} fill="var(--info)" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
              </div>
            </div>
          )}
        </>
      )}

      {tab === "departments" && (
        <Card className="overflow-hidden">
          {depts.isLoading && <Skeleton className="m-4 h-40" />}
          {depts.isError && <ErrorState onRetry={() => depts.refetch()} />}
          {depts.data && depts.data.results.length === 0 && <EmptyState title={t("common.no_data")} />}
          {depts.data && depts.data.results.length > 0 && (
            <TableWrap>
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/40">
                  <tr>
                    <th className={thCls}>{t("task.department")}</th>
                    <th className={thCls}>{t("dept.employees")}</th>
                    <th className={thCls}>{t("reports.created")}</th>
                    <th className={thCls}>{t("reports.completed")}</th>
                    <th className={thCls}>{t("reports.completion_rate")}</th>
                    <th className={thCls}>{t("emp.became_overdue")}</th>
                    <th className={thCls}>{t("reports.overdue_now")}</th>
                    <th className={thCls}>{t("emp.active_now")}</th>
                    <th className={thCls}>{t("reports.load_per_employee")}</th>
                    <th className={thCls}>{t("emp.avg_hours")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {depts.data.results.map((r) => (
                    <tr key={r.department.id} className="hover:bg-muted/40">
                      <td className={`${tdCls} font-medium`}>
                        <Link to={`/departments/department/${r.department.id}`} className="hover:text-primary hover:underline">
                          {r.department.name}
                        </Link>
                      </td>
                      <td className={`${tdCls} tabular-nums`}>{r.employees}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.created}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.completed}</td>
                      <td className={`${tdCls} tabular-nums`}>{pct(r.completion_rate)}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.became_overdue}</td>
                      <td className={`${tdCls} tabular-nums ${r.overdue_now ? "font-semibold text-destructive" : ""}`}>{r.overdue_now}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.active_now}</td>
                      <td className={`${tdCls} tabular-nums`}>{num(r.load_per_employee, 2)}</td>
                      <td className={`${tdCls} tabular-nums`}>{num(r.avg_completion_hours)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      {tab === "employees" && (
        <Card className="overflow-hidden">
          <div className="border-b p-3">
            <Input type="search" aria-label={t("common.search")} placeholder={t("emp.search_placeholder")} className="max-w-xs" value={searchText} onChange={(e) => { setSearchText(e.target.value); }} />
          </div>
          {emps.isLoading && <Skeleton className="m-4 h-40" />}
          {emps.isError && <ErrorState onRetry={() => emps.refetch()} />}
          {emps.data && emps.data.results.length === 0 && <EmptyState title={t("common.no_data")} />}
          {emps.data && emps.data.results.length > 0 && (
            <TableWrap>
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/40">
                  <tr>
                    <SortTh label={t("dash.employee")} field="full_name" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <SortTh label={t("emp.completed")} field="completed_count" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <SortTh label={t("reports.weighted")} field="completed_weighted" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <SortTh label={t("emp.on_time_rate")} field="on_time_rate" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <SortTh label={t("emp.avg_quality")} field="avg_quality" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <SortTh label={t("reports.overdue_now")} field="overdue_now" ordering={ordering} onSort={(v) => url.set({ ordering: v })} />
                    <th className={thCls}>{t("emp.active_now")}</th>
                    <th className={thCls}>{t("emp.avg_hours")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {emps.data.results.map((r) => (
                    <tr key={r.user.id} className="hover:bg-muted/40">
                      <td className={tdCls}>
                        <button className="text-left hover:text-primary" onClick={() => setDrawer(r.user)} aria-label={t("reports.open_employee", { name: r.user.full_name })}>
                          <UserChip user={r.user} />
                        </button>
                      </td>
                      <td className={`${tdCls} tabular-nums`}>{r.completed_count}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.completed_weighted}</td>
                      <td className={`${tdCls} tabular-nums`}>{pct(r.on_time_rate)}</td>
                      <td className={`${tdCls} tabular-nums`}>{num(r.avg_quality)}</td>
                      <td className={`${tdCls} tabular-nums ${r.overdue_now ? "font-semibold text-destructive" : ""}`}>{r.overdue_now}</td>
                      <td className={`${tdCls} tabular-nums`}>{r.active_now}</td>
                      <td className={`${tdCls} tabular-nums`}>{num(r.avg_completion_hours)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Card>
      )}

      <Dialog open={!!drawer} onOpenChange={(o) => !o && setDrawer(null)} title={drawer?.full_name ?? ""} side className="max-w-2xl">
        {drawer && (
          <div className="space-y-5">
            <StatsPanel user={drawer} fixedPeriod={{ date_from: period.date_from, date_to: period.date_to }} />
            <h3 className="text-sm font-semibold">{t("emp.tab_activity")}</h3>
            <ActivityPanel user={drawer} />
            <Link to={`/employees/employee/${drawer.id}`} className="text-sm text-primary hover:underline">
              {t("reports.open_card")}
            </Link>
          </div>
        )}
      </Dialog>
    </div>
  );
}
