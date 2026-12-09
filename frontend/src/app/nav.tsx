import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlarmClock,
  Bell,
  Building2,
  CalendarDays,
  CheckSquare,
  FileText,
  KanbanSquare,
  LayoutDashboard,
  ListChecks,
  Monitor,
  Moon,
  PieChart,
  Settings,
  ShieldCheck,
  Sun,
  Users,
} from "lucide-react";
import { tasksApi } from "@/api/endpoints";
import type { PermissionCode } from "@/api/types";
import type { ThemeMode } from "@/stores/ui";
import { t } from "@/i18n";

export interface NavItem {
  id: string;
  to: string;
  label: string;
  icon: ReactNode;
  perm?: PermissionCode;
  badge?: "my" | "overdue";
  end?: boolean;
  /** Ссылка с query: в сайдбаре не подсвечивается как активная. */
  passive?: boolean;
  /** Пункт вынесен на нижнюю панель (мобильный); остальные уходят в «Ещё». */
  tab?: { label: string; match: (pathname: string) => boolean };
}

const ic = "size-[18px]";
const under = (base: string) => (p: string) => p === base || p.startsWith(`${base}/`);

/** Единственный источник пунктов навигации: сайдбар и BottomNav. */
export const NAV: { title?: string; items: NavItem[] }[] = [
  {
    items: [
      {
        id: "dashboard",
        to: "/dashboard",
        label: t("nav.dashboard"),
        icon: <LayoutDashboard className={ic} />,
        tab: { label: t("nav.dashboard"), match: under("/dashboard") },
      },
    ],
  },
  {
    title: t("nav.group_tasks"),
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
    ],
  },
  {
    title: t("nav.group_org"),
    items: [
      { id: "departments", to: "/departments", label: t("nav.departments"), icon: <Building2 className={ic} /> },
      { id: "employees", to: "/employees", label: t("nav.employees"), icon: <Users className={ic} />, perm: "users.view" },
      {
        id: "documents",
        to: "/documents",
        label: t("nav.documents"),
        icon: <FileText className={ic} />,
        end: true,
        tab: { label: t("nav.documents"), match: under("/documents") },
      },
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
    title: t("nav.group_control"),
    items: [
      { id: "reports", to: "/reports", label: t("nav.reports"), icon: <PieChart className={ic} />, perm: "reports.view" },
      { id: "audit", to: "/audit", label: t("nav.audit"), icon: <ShieldCheck className={ic} />, perm: "audit.view" },
      { id: "notifications", to: "/notifications", label: t("nav.notifications"), icon: <Bell className={ic} /> },
      { id: "settings", to: "/settings", label: t("nav.settings"), icon: <Settings className={ic} /> },
    ],
  },
];

/** Пункты, доступные роли (по me.permissions). */
export function visibleNav(permissions: PermissionCode[]) {
  return NAV.map((g) => ({ ...g, items: g.items.filter((i) => !i.perm || permissions.includes(i.perm)) })).filter((g) => g.items.length);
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
