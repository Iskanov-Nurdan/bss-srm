import { useEffect, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  CalendarDays,
  CheckSquare,
  ChevronsLeft,
  ClipboardList,
  FileText,
  KanbanSquare,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Monitor,
  Moon,
  AlarmClock,
  PieChart,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  Users,
  Building2,
} from "lucide-react";
import { toast } from "sonner";
import { authApi, notificationsApi, tasksApi } from "@/api/endpoints";
import { broadcastLogout } from "@/api/client";
import type { PermissionCode } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { useUiStore, useUnreadStore, type ThemeMode } from "@/stores/ui";
import { Realtime } from "@/lib/realtime";
import { cn } from "@/lib/utils";
import { UserAvatar } from "@/components/UserAvatar";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import {
  DropdownContent,
  DropdownItem,
  DropdownLabel,
  DropdownMenu,
  DropdownSeparator,
  DropdownTrigger,
} from "@/components/ui/dropdown";
import { GlobalSearch } from "@/features/search/GlobalSearch";
import { NotificationBell } from "@/features/notifications/NotificationBell";
import { TaskCreateDialog } from "@/features/tasks/TaskCreateDialog";
import { t } from "@/i18n";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
  perm?: PermissionCode;
  badge?: "my" | "overdue";
  end?: boolean;
}

const NAV: { title?: string; items: NavItem[] }[] = [
  {
    items: [{ to: "/dashboard", label: t("nav.dashboard"), icon: <LayoutDashboard className="size-[18px]" /> }],
  },
  {
    title: t("nav.group_tasks"),
    items: [
      { to: "/tasks/my-tasks", label: t("nav.my_tasks"), icon: <CheckSquare className="size-[18px]" />, badge: "my" },
      { to: "/tasks/all", label: t("nav.all_tasks"), icon: <ListChecks className="size-[18px]" /> },
      { to: "/tasks/kanban", label: t("nav.kanban"), icon: <KanbanSquare className="size-[18px]" /> },
    ],
  },
  {
    title: t("nav.group_org"),
    items: [
      { to: "/departments", label: t("nav.departments"), icon: <Building2 className="size-[18px]" /> },
      { to: "/employees", label: t("nav.employees"), icon: <Users className="size-[18px]" />, perm: "users.view" },
      { to: "/documents", label: t("nav.documents"), icon: <FileText className="size-[18px]" />, end: true },
      { to: "/calendar", label: t("nav.calendar"), icon: <CalendarDays className="size-[18px]" /> },
    ],
  },
  {
    title: t("nav.group_control"),
    items: [
      { to: "/reports", label: t("nav.reports"), icon: <PieChart className="size-[18px]" />, perm: "reports.view" },
      { to: "/audit", label: t("nav.audit"), icon: <ShieldCheck className="size-[18px]" />, perm: "audit.view" },
      { to: "/notifications", label: t("nav.notifications"), icon: <Bell className="size-[18px]" /> },
      { to: "/settings", label: t("nav.settings"), icon: <Settings className="size-[18px]" /> },
    ],
  },
];

const OPEN_STATUSES = "new,assigned,in_progress,on_review,paused";

function useBadges() {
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

function NavIcon({ children, active }: { children: ReactNode; active?: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-8 shrink-0 items-center justify-center rounded-full transition-colors",
        active ? "bg-primary text-primary-foreground shadow-[0_4px_10px_-4px_var(--primary)]" : "bg-card text-sidebar-foreground shadow-soft group-hover:text-primary",
      )}
    >
      {children}
    </span>
  );
}

const navCls = (isActive: boolean, collapsed: boolean) =>
  cn(
    "group relative flex items-center gap-3 rounded-full p-1.5 pr-3 text-sm font-medium text-sidebar-muted transition-colors duration-200 hover:bg-sidebar-active/70 hover:text-sidebar-foreground",
    isActive && "bg-sidebar-active text-sidebar-foreground shadow-[inset_0_0_0_1px_color-mix(in_oklch,var(--primary)_14%,transparent)]",
    collapsed && "justify-center pr-1.5",
  );

function SidebarNav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const me = useAuthStore((s) => s.me)!;
  const badges = useBadges();
  return (
    <nav aria-label={t("nav.main")} className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
      {NAV.map((group, gi) => {
        const items = group.items.filter((i) => !i.perm || me.permissions.includes(i.perm));
        if (!items.length) return null;
        return (
          <div key={gi} className="space-y-1">
            {group.title && !collapsed && (
              <p className="px-3 pb-1.5 text-xs font-semibold tracking-wider text-sidebar-muted uppercase">{group.title}</p>
            )}
            {items.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onNavigate}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) => navCls(isActive, collapsed)}
              >
                {({ isActive }) => (
                  <>
                    <NavIcon active={isActive}>{item.icon}</NavIcon>
                    <span className={cn("flex-1 truncate", collapsed && "sr-only")}>{item.label}</span>
                    {item.badge === "my" && badges.my > 0 && (
                      <span className={cn("rounded-full bg-primary px-2 py-0.5 text-xs font-semibold text-primary-foreground", collapsed && "absolute top-0 right-0 px-1.5 py-0 text-[10px]")}>
                        {badges.my}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            ))}
            {gi === 1 && (
              <NavLink
                to="/tasks/my-tasks?bucket=overdue"
                onClick={onNavigate}
                title={collapsed ? t("nav.overdue") : undefined}
                className={navCls(false, collapsed)}
              >
                <NavIcon>
                  <AlarmClock className="size-[18px]" aria-hidden />
                </NavIcon>
                <span className={cn("flex-1 truncate", collapsed && "sr-only")}>{t("nav.overdue")}</span>
                {badges.overdue > 0 && (
                  <span className={cn("rounded-full bg-destructive px-2 py-0.5 text-xs font-semibold text-white", collapsed && "absolute top-0 right-0 px-1.5 py-0 text-[10px]")}>
                    {badges.overdue}
                  </span>
                )}
              </NavLink>
            )}
          </div>
        );
      })}
    </nav>
  );
}

function Brand({ collapsed }: { collapsed?: boolean }) {
  return (
    <div className={cn("px-4 pt-5 pb-1", collapsed && "px-2.5")}>
      <div className={cn("flex items-center gap-2.5 rounded-full bg-card p-1.5 pr-4 shadow-soft", collapsed && "justify-center p-1.5 pr-1.5")}>
        <span className="flex size-9 items-center justify-center rounded-full bg-gradient-to-br from-primary to-[oklch(0.7_0.12_225)] text-primary-foreground">
          <ClipboardList className="size-[18px]" aria-hidden />
        </span>
        {!collapsed && <span className="text-[15px] font-semibold tracking-tight text-sidebar-foreground">{t("app.name")}</span>}
      </div>
    </div>
  );
}

function SidebarProfile({ collapsed }: { collapsed: boolean }) {
  const me = useAuthStore((s) => s.me)!;
  const navigate = useNavigate();
  const logout = useLogout();
  return (
    <div className={cn("mx-3 mb-2 flex items-center gap-2.5 rounded-3xl bg-card p-2 shadow-soft", collapsed && "mx-2 flex-col rounded-full p-1.5")}>
      <button
        type="button"
        onClick={() => navigate("/settings")}
        aria-label={t("nav.settings")}
        className="flex min-w-0 flex-1 items-center gap-2.5 rounded-full text-left"
      >
        <UserAvatar name={me.full_name} src={me.avatar_url} size={36} />
        {!collapsed && (
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold text-foreground">{me.full_name}</span>
            <span className="block truncate text-xs text-muted-foreground">{me.role.name}</span>
          </span>
        )}
      </button>
      <button
        type="button"
        onClick={() => void logout()}
        aria-label={t("auth.logout")}
        title={t("auth.logout")}
        className="flex size-9 shrink-0 items-center justify-center rounded-full text-muted-foreground transition hover:bg-primary-soft hover:text-primary"
      >
        <LogOut className="size-4" aria-hidden />
      </button>
    </div>
  );
}

const THEMES: { mode: ThemeMode; label: string; icon: ReactNode }[] = [
  { mode: "light", label: t("theme.light"), icon: <Sun className="size-4" /> },
  { mode: "dark", label: t("theme.dark"), icon: <Moon className="size-4" /> },
  { mode: "system", label: t("theme.system"), icon: <Monitor className="size-4" /> },
];

export function ThemeMenu() {
  const theme = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const cur = THEMES.find((x) => x.mode === theme)!;
  return (
    <DropdownMenu>
      <DropdownTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={t("theme.label")}>
          {cur.icon}
        </Button>
      </DropdownTrigger>
      <DropdownContent>
        {THEMES.map((x) => (
          <DropdownItem key={x.mode} onSelect={() => setTheme(x.mode)}>
            {x.icon}
            {x.label}
            {x.mode === theme && <span className="ml-auto text-primary">✓</span>}
          </DropdownItem>
        ))}
      </DropdownContent>
    </DropdownMenu>
  );
}

export function useLogout() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  return async () => {
    try {
      await authApi.logout();
    } catch {
      /* cookie уже невалидна — выходим в любом случае */
    }
    useAuthStore.getState().clear();
    broadcastLogout();
    qc.clear();
    navigate("/login", { replace: true });
  };
}

function ProfileMenu() {
  const me = useAuthStore((s) => s.me)!;
  const navigate = useNavigate();
  const logout = useLogout();
  return (
    <DropdownMenu>
      <DropdownTrigger asChild>
        <button className="flex items-center gap-2 rounded-full p-0.5 transition hover:bg-primary-soft hover:ring-4 hover:ring-primary-soft" aria-label={t("nav.profile_menu")}>
          <UserAvatar name={me.full_name} src={me.avatar_url} size={32} />
        </button>
      </DropdownTrigger>
      <DropdownContent>
        <DropdownLabel>
          <span className="block text-sm font-medium text-foreground">{me.full_name}</span>
          <span className="block">{me.role.name}</span>
        </DropdownLabel>
        <DropdownSeparator />
        <DropdownItem onSelect={() => navigate("/settings")}>
          <Settings className="size-4" aria-hidden />
          {t("nav.settings")}
        </DropdownItem>
        <DropdownItem onSelect={() => void logout()}>
          <LogOut className="size-4" aria-hidden />
          {t("auth.logout")}
        </DropdownItem>
      </DropdownContent>
    </DropdownMenu>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const me = useAuthStore((s) => s.me)!;
  const collapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUiStore((s) => s.toggleSidebar);
  const mobileOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobileNav = useUiStore((s) => s.setMobileNav);
  const setSearchOpen = useUiStore((s) => s.setSearchOpen);
  const taskDialogOpen = useUiStore((s) => s.taskDialogOpen);
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);
  const location = useLocation();
  const logout = useLogout();

  // Начальный счётчик колокольчика: GET /notifications/?page_size=10
  const first = useQuery({
    queryKey: ["notifications", "bell"],
    queryFn: () => notificationsApi.list({ page_size: 10 }),
    staleTime: 20_000,
  });
  useEffect(() => {
    if (first.data) useUnreadStore.getState().set(first.data.unread_count);
  }, [first.data]);

  useEffect(() => {
    setMobileNav(false);
  }, [location.pathname, setMobileNav]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setSearchOpen]);

  const canCreate = me.permissions.includes("tasks.create");

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[60] focus:rounded-lg focus:bg-card focus:px-3 focus:py-2 focus:shadow"
      >
        {t("nav.skip")}
      </a>
      <aside
        className={cn(
          "sticky top-0 z-30 hidden h-dvh shrink-0 flex-col rounded-r-[2rem] bg-sidebar transition-[width] md:flex",
          collapsed ? "w-[84px]" : "w-72",
        )}
      >
        <Brand collapsed={collapsed} />
        <SidebarNav collapsed={collapsed} />
        <SidebarProfile collapsed={collapsed} />
        <button
          onClick={toggleSidebar}
          aria-label={collapsed ? t("nav.expand") : t("nav.collapse")}
          aria-pressed={collapsed}
          className="mx-3 mb-4 flex items-center justify-center gap-2 rounded-full px-3 py-2 text-sm text-sidebar-muted transition-colors hover:bg-sidebar-active/70 hover:text-sidebar-foreground"
        >
          <ChevronsLeft className={cn("size-[18px] transition", collapsed && "rotate-180")} aria-hidden />
          {!collapsed && t("nav.collapse")}
        </button>
      </aside>

      <Dialog open={mobileOpen} onOpenChange={setMobileNav} title={t("nav.main")} className="max-w-72 !bg-sidebar !text-sidebar-foreground md:hidden [&_h2]:text-sidebar-foreground" side>
        <div className="-mx-7 -my-3 flex h-full flex-col">
          <SidebarNav collapsed={false} onNavigate={() => setMobileNav(false)} />
          <SidebarProfile collapsed={false} />
        </div>
      </Dialog>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-[4.5rem] items-center gap-3 bg-background/80 px-3 backdrop-blur-md md:px-8">
          <Button variant="ghost" size="icon" className="md:hidden" aria-label={t("nav.open_menu")} onClick={() => setMobileNav(true)}>
            <Menu className="size-5" aria-hidden />
          </Button>
          <button
            onClick={() => setSearchOpen(true)}
            className="flex h-11 min-w-0 max-w-xl flex-1 items-center gap-2.5 rounded-full bg-card px-4 text-sm text-muted-foreground shadow-soft transition hover:shadow-lift"
            aria-label={t("search.open")}
          >
            <Search className="size-4 shrink-0" aria-hidden />
            <span className="flex-1 truncate text-left">{t("search.placeholder")}</span>
            <kbd className="hidden rounded-full bg-muted px-2 py-0.5 font-mono text-xs sm:block">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-1.5">
            {canCreate && (
              <Button className="mr-1 hidden sm:inline-flex" onClick={() => setTaskDialog(true)}>
                <Plus className="size-4" aria-hidden />
                {t("task.create_short")}
              </Button>
            )}
            <ThemeMenu />
            <NotificationBell />
            <ProfileMenu />
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1400px] flex-1 px-3 pt-3 pb-10 outline-none md:px-8 md:pt-4">
          {children}
        </main>
      </div>

      <GlobalSearch />
      <TaskCreateDialog open={taskDialogOpen} onOpenChange={setTaskDialog} />
      <Realtime
        onSessionRevoked={() => {
          toast.error(t("auth.session_revoked"));
          void logout();
        }}
      />
    </div>
  );
}
