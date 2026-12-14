import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Check, ChevronDown, ChevronsLeft, ClipboardList, LogOut, Plus, Search, Settings } from "lucide-react";
import { toast } from "sonner";
import { notificationsApi } from "@/api/endpoints";
import { useAuthStore } from "@/stores/auth";
import { useUiStore, useUnreadStore } from "@/stores/ui";
import { Realtime } from "@/lib/realtime";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { UserAvatar } from "@/components/UserAvatar";
import { Button } from "@/components/ui/button";
import {
  DropdownContent,
  DropdownItem,
  DropdownLabel,
  DropdownMenu,
  DropdownSeparator,
  DropdownTrigger,
} from "@/components/ui/dropdown";
import { CommandPalette, SHORTCUT_LABEL } from "@/components/CommandPalette";
import { NotificationBell } from "@/features/notifications/NotificationBell";
import { TaskCreateDialog } from "@/features/tasks/TaskCreateDialog";
import { t } from "@/i18n";
import { BottomNav } from "./BottomNav";
import { Fab, useFabAction } from "./Fab";
import { THEMES, useBadges, visibleWorkspaces, workspaceForPath } from "./nav";
import { useLogout } from "./useLogout";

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

function NavSearch({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="relative px-3 pt-3">
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-6.5 mt-1.5 size-4 -translate-y-1/2 text-sidebar-muted" />
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && onChange("")}
        placeholder={t("nav.search")}
        aria-label={t("nav.search")}
        className="h-10 w-full rounded-full bg-card pr-3 pl-9 text-sm text-sidebar-foreground shadow-soft placeholder:text-sidebar-muted focus-visible:outline-2 focus-visible:outline-primary"
      />
    </div>
  );
}

function WorkspaceSwitcher({ items, activeId, collapsed, onSelect }: { items: ReturnType<typeof visibleWorkspaces>; activeId: string; collapsed: boolean; onSelect: (id: string) => void }) {
  const cur = items.find((w) => w.id === activeId) ?? items[0];
  const Icon = cur.icon;
  return (
    <div className={cn("px-3 pt-3", collapsed && "flex justify-center")}>
      <DropdownMenu>
        <DropdownTrigger asChild>
          <button
            type="button"
            aria-label={`${t("workspace.label")}: ${cur.label}`}
            title={collapsed ? cur.label : undefined}
            className={cn(
              "flex h-11 items-center gap-2.5 rounded-full bg-card text-sm font-semibold text-sidebar-foreground shadow-soft transition hover:shadow-lift",
              collapsed ? "size-11 justify-center" : "w-full px-3",
            )}
          >
            <Icon className="size-[18px] shrink-0 text-primary" aria-hidden />
            {!collapsed && (
              <>
                <span className="min-w-0 flex-1 truncate text-left">{cur.label}</span>
                <ChevronDown className="size-4 shrink-0 text-sidebar-muted" aria-hidden />
              </>
            )}
          </button>
        </DropdownTrigger>
        <DropdownContent align="start" className="min-w-56">
          <DropdownLabel>{t("workspace.label")}</DropdownLabel>
          {items.map((w) => (
            <DropdownItem key={w.id} onSelect={() => onSelect(w.id)}>
              <w.icon className="size-4 shrink-0" aria-hidden />
              <span className="flex-1 truncate">{w.label}</span>
              {w.id === cur.id && <Check className="size-4 shrink-0 text-primary" aria-hidden />}
            </DropdownItem>
          ))}
        </DropdownContent>
      </DropdownMenu>
    </div>
  );
}

function SidebarNav({ collapsed }: { collapsed: boolean }) {
  const me = useAuthStore((s) => s.me)!;
  const badges = useBadges();
  const { pathname } = useLocation();
  const [query, setQuery] = useState("");
  const q = collapsed ? "" : query.trim().toLowerCase();
  const stored = useUiStore((s) => s.workspace);
  const setWorkspace = useUiStore((s) => s.setWorkspace);
  const spaces = visibleWorkspaces(me.permissions, me.scoped_permissions);
  const routeWs = workspaceForPath(pathname, me.permissions, me.scoped_permissions);
  // Пространство «липкое»: меняется переходом в раздел другого пространства или ручным выбором.
  useEffect(() => {
    if (routeWs) setWorkspace(routeWs);
  }, [routeWs, setWorkspace]);
  const activeId = spaces.find((w) => w.id === stored)?.id ?? routeWs ?? spaces[0]?.id ?? "";
  // При поиске по разделам ищем во всех пространствах.
  const source = q ? spaces.flatMap((w) => w.groups) : (spaces.find((w) => w.id === activeId)?.groups ?? []);
  const groups = source
    .map((g) => ({ ...g, items: q ? g.items.filter((i) => i.label.toLowerCase().includes(q)) : g.items }))
    .filter((g) => g.items.length);
  return (
    <>
    {spaces.length > 1 && <WorkspaceSwitcher items={spaces} activeId={activeId} collapsed={collapsed} onSelect={setWorkspace} />}
    {!collapsed && <NavSearch value={query} onChange={setQuery} />}
    <nav aria-label={t("nav.main")} className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
      {groups.length === 0 && <p className="px-3 text-sm text-sidebar-muted">{t("nav.search_empty")}</p>}
      {groups.map((group, gi) => (
        <div key={gi} className="space-y-1">
          {group.title && !collapsed && (
            <p className="px-3 pb-1.5 text-xs font-semibold tracking-wider text-sidebar-muted uppercase">{group.title}</p>
          )}
          {group.items.map((item) => {
            const n = item.badge === "my" ? badges.my : item.badge === "overdue" ? badges.overdue : 0;
            return (
              <NavLink
                key={item.id}
                to={item.to}
                end={item.end}
                title={collapsed ? item.label : undefined}
                aria-label={collapsed ? item.label : undefined}
                className={({ isActive }) => navCls(isActive && !item.passive, collapsed)}
              >
                {({ isActive }) => (
                  <>
                    <NavIcon active={isActive && !item.passive}>{item.icon}</NavIcon>
                    <span className={cn("flex-1 truncate", collapsed && "sr-only")}>{item.label}</span>
                    {n > 0 && (
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-xs font-semibold",
                          item.badge === "overdue" ? "bg-destructive text-white" : "bg-primary text-primary-foreground",
                          collapsed && "absolute top-0 right-0 px-1.5 py-0 text-[10px]",
                        )}
                      >
                        {n}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </div>
      ))}
    </nav>
    </>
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

export { useLogout };

function ProfileMenu() {
  const me = useAuthStore((s) => s.me)!;
  const navigate = useNavigate();
  const logout = useLogout();
  return (
    <DropdownMenu>
      <DropdownTrigger asChild>
        <button className="flex items-center gap-2 rounded-full p-0.5 max-md:p-1.5 transition hover:bg-primary-soft hover:ring-4 hover:ring-primary-soft" aria-label={t("nav.profile_menu")}>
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
  const userCollapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUiStore((s) => s.toggleSidebar);
  const isDesktop = useMediaQuery("(min-width: 1024px)");
  // 768–1024px — компактный сайдбар (только иконки); ≥1024px — по ручной настройке
  const collapsed = userCollapsed || !isDesktop;
  const fab = useFabAction();
  const setSearchOpen = useUiStore((s) => s.setSearchOpen);
  const taskDialogOpen = useUiStore((s) => s.taskDialogOpen);
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);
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
          className="mx-3 mb-4 hidden items-center justify-center gap-2 rounded-full px-3 py-2 text-sm text-sidebar-muted transition-colors hover:bg-sidebar-active/70 hover:text-sidebar-foreground lg:flex"
        >
          <ChevronsLeft className={cn("size-[18px] transition", collapsed && "rotate-180")} aria-hidden />
          {!collapsed && t("nav.collapse")}
        </button>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-[4.5rem] items-center gap-3 bg-background/80 px-3 backdrop-blur-md md:px-8">
          <button
            onClick={() => setSearchOpen(true)}
            className="flex h-11 min-w-0 max-w-xl flex-1 items-center gap-2.5 rounded-full bg-card px-4 text-sm text-muted-foreground shadow-soft transition hover:shadow-lift"
            aria-label={t("search.open")}
          >
            <Search className="size-4 shrink-0" aria-hidden />
            <span className="flex-1 truncate text-left">{t("search.placeholder")}</span>
            <kbd className="hidden rounded-full bg-muted px-2 py-0.5 font-mono text-xs sm:block">{SHORTCUT_LABEL}</kbd>
          </button>
          <div className="ml-auto flex items-center gap-1.5">
            {canCreate && (
              <Button className="mr-1 hidden md:inline-flex" onClick={() => setTaskDialog(true)}>
                <Plus className="size-4" aria-hidden />
                {t("task.create_short")}
              </Button>
            )}
            <span className="hidden md:contents">
              <ThemeMenu />
            </span>
            <NotificationBell />
            <ProfileMenu />
          </div>
        </header>
        <main id="main" tabIndex={-1} data-fab={fab ? "true" : undefined} className="app-main mx-auto w-full max-w-[1400px] flex-1 px-3 pt-3 pb-10 outline-none md:px-8 md:pt-4">
          {children}
        </main>
      </div>

      <BottomNav />
      <Fab action={fab} />
      <CommandPalette />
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
