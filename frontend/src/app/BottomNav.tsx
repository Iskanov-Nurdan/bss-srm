import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { LogOut, MoreHorizontal } from "lucide-react";
import { useAuthStore } from "@/stores/auth";
import { useUiStore, useUnreadStore } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { UserAvatar } from "@/components/UserAvatar";
import { Dialog } from "@/components/ui/dialog";
import { t } from "@/i18n";
import { THEMES, useBadges, visibleNav, type NavItem } from "./nav";
import { useLogout } from "./useLogout";

function Pill({ active }: { active: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        "absolute inset-0 rounded-full bg-primary-soft transition-[opacity,transform] duration-300 ease-out",
        active ? "scale-100 opacity-100" : "scale-x-50 scale-y-75 opacity-0",
      )}
    />
  );
}

function Tab({ active, label, children, to, onClick }: { active: boolean; label: string; children: ReactNode; to?: string; onClick?: () => void }) {
  const inner = (
    <>
      <span className="relative flex h-8 w-16 items-center justify-center">
        <Pill active={active} />
        <span className="relative">{children}</span>
      </span>
      <span className="max-w-full truncate px-0.5 text-[11px] leading-none font-medium">{label}</span>
    </>
  );
  const cls = cn(
    "flex min-h-14 w-full flex-col items-center justify-center gap-1 rounded-2xl py-1.5 transition-colors",
    active ? "text-primary" : "text-muted-foreground active:text-foreground",
  );
  if (to)
    return (
      <Link to={to} aria-current={active ? "page" : undefined} className={cls}>
        {inner}
      </Link>
    );
  return (
    <button type="button" onClick={onClick} aria-haspopup="dialog" aria-current={active ? "page" : undefined} className={cls}>
      {inner}
    </button>
  );
}

/** Нижняя панель навигации (< 768px). Подключается только в AppShell. */
export function BottomNav() {
  const me = useAuthStore((s) => s.me)!;
  const { pathname } = useLocation();
  const badges = useBadges();
  const unread = useUnreadStore((s) => s.count);
  const logout = useLogout();
  const theme = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [pathname]);

  const groups = visibleNav(me.permissions, me.scoped_permissions);
  const all = groups.flatMap((g) => g.items);
  const tabs = all.filter((i) => i.tab);
  const activeTab = tabs.find((i) => i.tab!.match(pathname));
  const moreItems = all.filter((i) => !i.tab);
  const moreActive = !activeTab;

  const badgeOf = (i: NavItem) => (i.badge === "my" ? badges.my : i.badge === "overdue" ? badges.overdue : 0);

  return (
    <>
      <nav
        aria-label={t("nav.bottom")}
        className="fixed inset-x-0 bottom-0 z-40 border-t bg-card/92 pb-[env(safe-area-inset-bottom)] shadow-[0_-10px_28px_-18px_var(--shadow-tint)] backdrop-blur-md md:hidden"
        style={{ minHeight: "var(--bottom-nav-h)" }}
      >
        <ul className="mx-auto flex max-w-lg items-stretch px-1.5 pt-1">
          {tabs.map((i) => (
            <li key={i.id} className="min-w-0 flex-1">
              <Tab to={i.to} active={i === activeTab} label={i.tab!.label}>
                {i.icon}
              </Tab>
            </li>
          ))}
          <li className="min-w-0 flex-1">
            <Tab active={moreActive} label={t("nav.more")} onClick={() => setOpen(true)}>
              <span className="relative">
                <MoreHorizontal className="size-[18px]" aria-hidden />
                {unread > 0 && <span className="absolute -top-0.5 -right-1 size-2 rounded-full bg-destructive ring-2 ring-card" aria-hidden />}
              </span>
            </Tab>
          </li>
        </ul>
      </nav>

      <Dialog open={open} onOpenChange={setOpen} title={t("nav.more_title")} bottom>
        <div className="-mx-4 space-y-5 pb-3">
          <ul className="grid grid-cols-3 gap-2.5">
            {moreItems.map((i) => {
              const n = badgeOf(i);
              const cur = !i.passive && i.to.split("?")[0] === pathname;
              return (
                <li key={i.id}>
                  <Link
                    to={i.to}
                    aria-current={cur ? "page" : undefined}
                    onClick={() => setOpen(false)}
                    className={cn(
                      "relative flex min-h-[4.5rem] flex-col items-center justify-center gap-1.5 rounded-3xl px-1 py-2.5 text-center text-xs font-medium transition-colors",
                      cur ? "bg-primary-soft text-primary" : "bg-muted/60 text-foreground active:bg-primary-soft",
                    )}
                  >
                    <span aria-hidden className="text-primary">
                      {i.icon}
                    </span>
                    <span className="max-w-full truncate">{i.label}</span>
                    {n > 0 && (
                      <span className={cn("absolute top-1.5 right-2 rounded-full px-1.5 text-[10px] font-semibold text-white", i.badge === "overdue" ? "bg-destructive" : "bg-primary")}>
                        {n}
                      </span>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>

          <div className="rounded-3xl bg-muted/60 p-2.5">
            <div className="flex items-center gap-2.5">
              <Link to="/settings" onClick={() => setOpen(false)} className="flex min-h-11 min-w-0 flex-1 items-center gap-2.5 rounded-full">
                <UserAvatar name={me.full_name} src={me.avatar_url} size={40} />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{me.full_name}</span>
                  <span className="block truncate text-xs text-muted-foreground">{me.role.name}</span>
                </span>
              </Link>
              <button
                type="button"
                onClick={() => void logout()}
                aria-label={t("auth.logout")}
                className="flex size-11 shrink-0 items-center justify-center rounded-full bg-card text-muted-foreground shadow-soft transition hover:text-primary"
              >
                <LogOut className="size-4" aria-hidden />
              </button>
            </div>
            <div role="group" aria-label={t("theme.label")} className="mt-2.5 grid grid-cols-3 gap-1 rounded-full bg-card p-1">
              {THEMES.map((x) => (
                <button
                  key={x.mode}
                  type="button"
                  aria-pressed={x.mode === theme}
                  onClick={() => setTheme(x.mode)}
                  className={cn(
                    "flex min-h-11 items-center justify-center gap-1.5 rounded-full text-xs font-medium transition-colors",
                    x.mode === theme ? "bg-primary-soft text-primary" : "text-muted-foreground",
                  )}
                >
                  {x.icon}
                  {x.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </Dialog>
    </>
  );
}
