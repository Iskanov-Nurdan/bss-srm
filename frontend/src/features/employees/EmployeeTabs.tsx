import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { auditApi, rolesApi, tasksApi, usersApi } from "@/api/endpoints";
import { ROLE_CODES, type RoleCode, type UserDetail, type UserShort } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, Skeleton } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { HistoryEntry } from "@/components/HistoryEntry";
import { PeriodFilter, usePeriodState } from "@/components/PeriodFilter";
import { TasksTable, OPEN_STATUSES } from "@/features/tasks/common";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useDepartments, useMe, useUrlState } from "@/lib/hooks";
import { num, pct } from "@/lib/utils";
import { t } from "@/i18n";

export function TasksPanel({ user }: { user: UserDetail }) {
  const q = useQuery({ queryKey: ["tasks", "assignee", user.id], queryFn: () => tasksApi.list({ assignee: user.id, status: OPEN_STATUSES, ordering: "deadline", page_size: 10 }) });
  return (
    <Card className="overflow-hidden">
      <h2 className="p-5 pb-3 text-base font-semibold">{t("emp.current_tasks")}</h2>
      {q.isLoading && <Skeleton className="m-5 h-24" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && q.data.results.length === 0 && <EmptyState title={t("emp.no_tasks")} />}
      {q.data && q.data.results.length > 0 && <TasksTable tasks={q.data.results} />}
    </Card>
  );
}

function Kpi({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card className="p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </Card>
  );
}

export function StatsPanel({ user, fixedPeriod }: { user: UserShort; fixedPeriod?: { date_from: string; date_to: string } }) {
  const tz = useOrgTz();
  const url = useUrlState({ preset: "month", date_from: "", date_to: "", department: "" });
  const period = usePeriodState(url.get, tz);
  const params = fixedPeriod ?? { date_from: period.date_from, date_to: period.date_to };
  const q = useQuery({ queryKey: ["user", user.id, "stats", params], queryFn: () => usersApi.stats(user.id, params) });
  const s = q.data;
  return (
    <div className="space-y-4">
      {!fixedPeriod && <PeriodFilter value={period} showDepartment={false} onChange={(p) => url.set({ preset: p.preset, date_from: p.date_from, date_to: p.date_to })} />}
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {s && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi label={t("emp.completed")} value={s.completed_count} hint={t("emp.weighted", { n: s.completed_weighted })} />
            <Kpi label={t("emp.on_time_rate")} value={pct(s.on_time_rate)} />
            <Kpi label={t("emp.avg_quality")} value={num(s.avg_quality)} />
            <Kpi label={t("emp.avg_hours")} value={num(s.avg_completion_hours)} />
            <Kpi label={t("emp.active_now")} value={s.active_now} />
            <Kpi label={t("emp.on_review_now")} value={s.on_review_now} />
            <Kpi label={t("emp.overdue_now")} value={s.overdue_now} />
            <Kpi label={t("emp.became_overdue")} value={s.became_overdue} />
          </div>
          <Card className="p-5">
            <h3 className="mb-3 text-sm font-semibold">{t("emp.trend")}</h3>
            <div className="h-60" role="img" aria-label={t("emp.trend")}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={s.trend} margin={{ left: -20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
                  <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5).split("-").reverse().join(".")} tickLine={false} axisLine={false} fontSize={12} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                  <Tooltip contentStyle={{ background: "var(--card)", border: "1px solid var(--border)", borderRadius: 8 }} />
                  <Line type="monotone" dataKey="completed" name={t("emp.completed")} stroke="var(--success)" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="became_overdue" name={t("emp.became_overdue")} stroke="var(--destructive)" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

export function ActivityPanel({ user }: { user: UserShort }) {
  const [page, setPage] = useState(1);
  const q = useQuery({ queryKey: ["user", user.id, "activity", page], queryFn: () => usersApi.activity(user.id, { page, page_size: 25 }) });
  return (
    <Card className="p-5">
      {q.isLoading && <Skeleton className="h-24" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && q.data.results.length === 0 && <EmptyState title={t("history.empty")} />}
      <ul className="space-y-4">
        {q.data?.results.map((a) => (
          <HistoryEntry key={a.id} actor={user} event={a.event} oldValue={a.old_value} newValue={a.new_value} reason={a.reason} createdAt={a.created_at} task={a.task} />
        ))}
      </ul>
      {q.data && <div className="-mx-5 -mb-5 mt-4"><Pagination page={page} pageSize={25} count={q.data.count} onPage={setPage} /></div>}
    </Card>
  );
}

export function AccessPanel({ user }: { user: UserDetail }) {
  const me = useMe();
  const qc = useQueryClient();
  const tz = useOrgTz();
  const depts = useDepartments();
  const roles = useQuery({ queryKey: ["roles"], queryFn: rolesApi.list, staleTime: 5 * 60_000 });
  const [role, setRole] = useState<RoleCode>(user.role.code);
  const [sup, setSup] = useState<string[]>(user.supervised_departments.map((d) => d.id));
  const history = useQuery({
    queryKey: ["audit", "target", user.id],
    queryFn: () =>
      auditApi.list({
        target_user: user.id,
        action: "user.role_changed,user.scope_changed,user.deactivated,user.activated,auth.password_reset_by_admin,document.access_changed,category.access_changed",
        page_size: 20,
      }),
    retry: false,
  });
  const save = useMutation({
    mutationFn: () => usersApi.putAccess(user.id, { role, supervised_department_ids: sup }),
    onSuccess: (u) => {
      qc.setQueryData(["user", u.id], u);
      void qc.invalidateQueries({ queryKey: ["audit"] });
      void qc.invalidateQueries({ queryKey: ["users"] });
      toast.success(t("common.saved"));
    },
    onError: toastError,
  });
  const assignable = (roles.data?.roles ?? ROLE_CODES.map((c) => ({ code: c, name: t(`role.${c}`), rank: 0 }))).filter((r) => me.role.code === "super_admin" || ("rank" in r && r.rank < me.role_rank) || r.code === user.role.code);

  return (
    <div className="space-y-4">
      <Card className="space-y-4 p-5">
        <h2 className="text-base font-semibold">{t("emp.access")}</h2>
        <label className="block text-sm font-medium">
          {t("emp.role")}
          <Select className="mt-1.5 max-w-xs" value={role} disabled={!user.can_manage_access} onChange={(e) => setRole(e.target.value as RoleCode)}>
            {assignable.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </Select>
        </label>
        <fieldset>
          <legend className="mb-1.5 text-sm font-medium">{t("emp.supervised")}</legend>
          <div className="flex flex-wrap gap-3">
            {(depts.data ?? []).map((d) => (
              <label key={d.id} className="flex items-center gap-2 text-sm">
                <Checkbox disabled={!user.can_manage_access} checked={sup.includes(d.id)} onChange={(e) => setSup((s) => (e.target.checked ? [...s, d.id] : s.filter((x) => x !== d.id)))} />
                {d.name}
              </label>
            ))}
          </div>
        </fieldset>
        {user.can_manage_access && (
          <Button loading={save.isPending} onClick={() => save.mutate()}>
            {t("common.save")}
          </Button>
        )}
      </Card>
      <Card className="p-5">
        <h2 className="mb-3 text-base font-semibold">{t("emp.access_history")}</h2>
        {history.isLoading && <Skeleton className="h-16" />}
        {history.isError && <p className="text-sm text-muted-foreground">{t("emp.access_history_forbidden")}</p>}
        {history.data && history.data.results.length === 0 && <p className="text-sm text-muted-foreground">{t("history.empty")}</p>}
        <ul className="divide-y divide-border/50 text-sm">
          {history.data?.results.map((a) => (
            <li key={a.id} className="py-2">
              <span className="font-medium">{t(`audit.action.${a.action}`)}</span>
              <span className="text-muted-foreground">
                {" "}
                · {a.actor?.full_name ?? a.actor_email} · {formatDateTime(a.created_at, tz)}
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
