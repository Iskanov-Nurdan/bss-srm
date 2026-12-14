import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlarmClock,
  ArrowLeftRight,
  Bell,
  Briefcase,
  Building,
  Building2,
  CalendarClock,
  CalendarDays,
  CalendarRange,
  CheckSquare,
  Clock,
  FileText,
  KanbanSquare,
  LayoutDashboard,
  ListChecks,
  MapPin,
  Monitor,
  Moon,
  Network,
  PieChart,
  Repeat,
  Settings,
  ShieldCheck,
  Sun,
  Table2,
  Timer,
  UserMinus,
  UserPlus,
  Users,
  CalendarOff,
  ClipboardCheck,
  ClipboardList,
  Palmtree,
  Home,
  BarChart3,
  GraduationCap,
  BookOpen,
  Presentation,
  UsersRound,
  Receipt,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { tasksApi } from "@/api/endpoints";
import type { PermissionCode } from "@/api/types";
import type { ThemeMode } from "@/stores/ui";
import { t } from "@/i18n";

/** Рабочие пространства (docs/design/NAVIGATION_STRUCTURE.md). Добавляются только реализованные направления. */
export type WorkspaceId = "my" | "work" | "education" | "finance" | "staff" | "analytics";

export const WORKSPACES: { id: WorkspaceId; label: string; icon: LucideIcon }[] = [
  { id: "my", label: t("workspace.my"), icon: Home },
  { id: "work", label: t("workspace.work"), icon: Briefcase },
  { id: "education", label: t("workspace.education"), icon: GraduationCap },
  { id: "finance", label: t("workspace.finance"), icon: Wallet },
  { id: "staff", label: t("workspace.staff"), icon: Users },
  { id: "analytics", label: t("workspace.analytics"), icon: BarChart3 },
];

export interface NavItem {
  id: string;
  to: string;
  label: string;
  icon: ReactNode;
  perm?: PermissionCode;
  /** Пункт виден, если есть хотя бы одно из разрешений. */
  anyPerm?: PermissionCode[];
  /** Пространство пункта; по умолчанию — пространство группы. */
  workspace?: WorkspaceId;
  /** Право области по филиалам: достаточно права хотя бы в одном филиале (me.scoped_permissions). */
  scoped?: boolean;
  badge?: "my" | "overdue";
  end?: boolean;
  /** Ссылка с query: в сайдбаре не подсвечивается как активная. */
  passive?: boolean;
  /** Пункт вынесен на нижнюю панель (мобильный); остальные уходят в «Ещё». */
  tab?: { label: string; match: (pathname: string) => boolean };
}

const ic = "size-[18px]";
const under = (base: string) => (p: string) => p === base || p.startsWith(`${base}/`);

/** Единственный источник пунктов навигации: сайдбар и BottomNav. Группы — по меню заказчика (WORKFORCE §7). */
export const NAV: { title?: string; workspace: WorkspaceId; items: NavItem[] }[] = [
  {
    workspace: "my",
    items: [
      {
        id: "dashboard",
        to: "/dashboard",
        label: t("nav.dashboard"),
        icon: <LayoutDashboard className={ic} />,
        tab: { label: t("nav.dashboard"), match: under("/dashboard") },
      },
      {
        id: "my-schedule",
        to: "/me/schedule",
        label: t("nav.my_schedule"),
        icon: <CalendarClock className={ic} />,
        tab: { label: t("nav.tab_schedule"), match: (p) => under("/me/schedule")(p) || under("/checkin")(p) },
      },
      { id: "my-swaps", to: "/me/swaps", label: t("nav.my_swaps"), icon: <Repeat className={ic} /> },
      { id: "my-absences", to: "/me/absences", label: t("nav.my_absences"), icon: <Palmtree className={ic} /> },
    ],
  },
  {
    title: t("nav.group_work"),
    workspace: "work",
    items: [
      { id: "my-tasks", to: "/tasks/my-tasks", label: t("nav.my_tasks"), icon: <CheckSquare className={ic} />, badge: "my" },
      {
        id: "all-tasks",
        to: "/tasks/all",
        label: t("nav.all_tasks"),
        icon: <ListChecks className={ic} />,
        tab: { label: t("nav.tab_tasks"), match: (p) => under("/tasks")(p) && p !== "/tasks/kanban" },
      },
      { id: "kanban", to: "/tasks/kanban", label: t("nav.kanban"), icon: <KanbanSquare className={ic} /> },
      { id: "overdue", to: "/tasks/my-tasks?bucket=overdue", label: t("nav.overdue"), icon: <AlarmClock className={ic} />, badge: "overdue", passive: true },
      { id: "documents", to: "/documents", label: t("nav.documents"), icon: <FileText className={ic} />, end: true },
      {
        id: "calendar",
        to: "/calendar",
        label: t("nav.calendar"),
        icon: <CalendarDays className={ic} />,
        tab: { label: t("nav.calendar"), match: under("/calendar") },
      },
    ],
  },
  {
    title: t("nav.group_education"),
    workspace: "education",
    items: [
      { id: "students", to: "/education/students", label: t("nav.students"), icon: <GraduationCap className={ic} />, perm: "education.students.view", scoped: true },
      { id: "courses", to: "/education/courses", label: t("nav.courses"), icon: <BookOpen className={ic} />, perm: "education.courses.view", scoped: true },
      { id: "groups", to: "/education/groups", label: t("nav.groups"), icon: <UsersRound className={ic} />, perm: "education.groups.view", scoped: true },
      { id: "lessons", to: "/education/lessons", label: t("nav.lessons"), icon: <Presentation className={ic} />, perm: "education.lessons.view", scoped: true },
    ],
  },
  {
    title: t("nav.group_finance"),
    workspace: "finance",
    items: [{ id: "invoices", to: "/finance/invoices", label: t("nav.invoices"), icon: <Receipt className={ic} />, perm: "finance.invoices.view", scoped: true }],
  },
  {
    title: t("nav.group_staff"),
    workspace: "staff",
    items: [
      { id: "employees", to: "/employees", label: t("nav.employees"), icon: <Users className={ic} />, perm: "users.view" },
      { id: "departments", to: "/departments", label: t("nav.departments"), icon: <Building2 className={ic} /> },
      { id: "companies", to: "/staff/companies", label: t("nav.companies"), icon: <Briefcase className={ic} />, perm: "companies.manage" },
      { id: "branches", to: "/staff/branches", label: t("nav.branches"), icon: <Building className={ic} />, perm: "companies.manage" },
    ],
  },
  {
    title: t("nav.group_hr"),
    workspace: "staff",
    items: [
      { id: "hr-positions", to: "/hr/positions", label: t("nav.hr_positions"), icon: <Network className={ic} />, perm: "hr.positions.view" },
      { id: "hr-onboarding", to: "/hr/onboarding", label: t("nav.hr_onboarding"), icon: <UserPlus className={ic} />, perm: "hr.onboarding.view" },
      { id: "hr-offboarding", to: "/hr/offboarding", label: t("nav.hr_offboarding"), icon: <UserMinus className={ic} />, perm: "hr.offboarding.view" },
      { id: "hr-templates", to: "/hr/templates", label: t("nav.hr_templates"), icon: <ClipboardList className={ic} />, perm: "hr.onboarding.create" },
    ],
  },
  {
    title: t("nav.group_worktime"),
    workspace: "staff",
    items: [
      { id: "shifts", to: "/work/shifts", label: t("nav.shifts"), icon: <Clock className={ic} />, anyPerm: ["schedules.manage", "timesheet.view"] },
      { id: "timesheet", to: "/work/timesheet", label: t("nav.timesheet"), icon: <Table2 className={ic} /> },
      { id: "schedules", to: "/work/schedules", label: t("nav.schedules"), icon: <CalendarRange className={ic} />, perm: "schedules.manage" },
      { id: "checkpoints", to: "/work/checkpoints", label: t("nav.checkpoints"), icon: <MapPin className={ic} />, perm: "checkpoints.manage" },
      { id: "overtime", to: "/work/overtime", label: t("nav.overtime"), icon: <Timer className={ic} /> },
      { id: "swaps", to: "/work/swaps", label: t("nav.swaps"), icon: <ArrowLeftRight className={ic} />, perm: "overtime.approve" },
      { id: "absences", to: "/work/absences", label: t("nav.absences"), icon: <CalendarOff className={ic} />, perm: "absences.approve" },
    ],
  },
  {
    title: t("nav.group_control"),
    workspace: "analytics",
    items: [
      { id: "approvals", to: "/approvals", label: t("nav.approvals"), icon: <ClipboardCheck className={ic} />, perm: "management.approvals.view" },
      { id: "reports", to: "/reports", label: t("nav.reports"), icon: <PieChart className={ic} />, perm: "reports.view" },
      { id: "audit", to: "/audit", label: t("nav.audit"), icon: <ShieldCheck className={ic} />, perm: "audit.view" },
      { id: "notifications", to: "/notifications", label: t("nav.notifications"), icon: <Bell className={ic} />, workspace: "my" },
      { id: "settings", to: "/settings", label: t("nav.settings"), icon: <Settings className={ic} />, workspace: "my" },
    ],
  },
];

/** Пункты, доступные роли (по me.permissions). */
export function visibleNav(permissions: PermissionCode[], scoped: PermissionCode[] = []) {
  const has = (i: NavItem, p: PermissionCode) => permissions.includes(p) || (!!i.scoped && scoped.includes(p));
  const allowed = (i: NavItem) => (!i.perm || has(i, i.perm)) && (!i.anyPerm || i.anyPerm.some((p) => has(i, p)));
  return NAV.map((g) => ({ ...g, items: g.items.filter(allowed) })).filter((g) => g.items.length);
}

export type NavGroupView = { title?: string; items: NavItem[] };

/** Пространства, в которых есть хотя бы один доступный пункт; внутри — группы с пунктами по me.permissions. */
export function visibleWorkspaces(permissions: PermissionCode[], scoped: PermissionCode[] = []) {
  const groups = visibleNav(permissions, scoped);
  return WORKSPACES.map((w) => ({
    ...w,
    groups: groups
      .map((g): NavGroupView => ({ title: g.title, items: g.items.filter((i) => (i.workspace ?? g.workspace) === w.id) }))
      .filter((g) => g.items.length),
  })).filter((w) => w.groups.length);
}

/** Пространство, которому принадлежит текущий маршрут (по самому длинному совпавшему `to`). */
export function workspaceForPath(pathname: string, permissions: PermissionCode[], scoped: PermissionCode[] = []): WorkspaceId | null {
  let best: { id: WorkspaceId; len: number } | null = null;
  for (const w of visibleWorkspaces(permissions, scoped))
    for (const g of w.groups)
      for (const i of g.items) {
        if (i.passive) continue;
        const base = i.to.split("?")[0];
        if ((pathname === base || pathname.startsWith(`${base}/`)) && (!best || base.length > best.len)) best = { id: w.id, len: base.length };
      }
  return best?.id ?? null;
}

const OPEN_STATUSES = "new,assigned,in_progress,on_review,paused";

export function useBadges() {
  const my = useQuery({
    queryKey: ["tasks", "badge", "my"],
    queryFn: () => tasksApi.count({ scope: "my", status: OPEN_STATUSES }),
    staleTime: 30_000,
  });
  const overdue = useQuery({
    queryKey: ["tasks", "badge", "overdue"],
    queryFn: () => tasksApi.count({ scope: "my", overdue: true }),
    staleTime: 30_000,
  });
  return { my: my.data ?? 0, overdue: overdue.data ?? 0 };
}

export const THEMES: { mode: ThemeMode; label: string; icon: ReactNode }[] = [
  { mode: "light", label: t("theme.light"), icon: <Sun className="size-4" /> },
  { mode: "dark", label: t("theme.dark"), icon: <Moon className="size-4" /> },
  { mode: "system", label: t("theme.system"), icon: <Monitor className="size-4" /> },
];
