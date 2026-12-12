import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import * as D from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { FileText, ListChecks, Search, Users } from "lucide-react";
import { searchApi } from "@/api/endpoints";
import { visibleNav } from "@/app/nav";
import { useAuthStore } from "@/stores/auth";
import { useDebouncedValue } from "@/lib/hooks";
import { useUiStore } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { UserAvatar } from "@/components/UserAvatar";
import { StatusBadge } from "@/components/badges";
import { t } from "@/i18n";

/** Подпись горячей клавиши для текущей платформы. */
export const SHORTCUT_LABEL =
  typeof navigator !== "undefined" && /Mac|iPhone|iPad/i.test(navigator.platform) ? "⌘ K" : "Ctrl K";

interface Row {
  key: string;
  to: string;
  group: "nav" | "tasks" | "documents" | "users";
  node: ReactNode;
}

const iconCls = "size-4 shrink-0 text-muted-foreground";

/**
 * Командная панель (⌘K / Ctrl+K): быстрые переходы по NAV (только разделы, доступные по me.permissions)
 * и поиск по /search/ (задачи, документы, сотрудники). Управление с клавиатуры: ↑ ↓ Home End Enter Esc.
 */
export function CommandPalette() {
  const open = useUiStore((s) => s.searchOpen);
  const setOpen = useUiStore((s) => s.setSearchOpen);
  const permissions = useAuthStore((s) => s.me?.permissions);
  const scoped = useAuthStore((s) => s.me?.scoped_permissions);
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);
  const trimmed = text.trim();
  const q = useDebouncedValue(trimmed, 300);
  const searching = q.length >= 2;

  const { data, isFetching, isError } = useQuery({
    queryKey: ["search", q],
    queryFn: () => searchApi.search(q),
    enabled: open && searching,
    staleTime: 10_000,
  });

  const navRows = useMemo<Row[]>(() => {
    const needle = trimmed.toLowerCase();
    return visibleNav(permissions ?? [], scoped)
      .flatMap((g) => g.items)
      .filter((i) => !needle || i.label.toLowerCase().includes(needle))
      .map((i) => ({
        key: `n-${i.id}`,
        to: i.to,
        group: "nav" as const,
        node: (
          <span className="flex min-w-0 flex-1 items-center gap-2.5">
            <span className="shrink-0 text-muted-foreground" aria-hidden>
              {i.icon}
            </span>
            <span className="truncate">{i.label}</span>
          </span>
        ),
      }));
  }, [permissions, scoped, trimmed]);

  const found = useMemo<Row[]>(() => {
    if (!data || !searching) return [];
    const out: Row[] = [];
    data.tasks.items.forEach((x) =>
      out.push({
        key: `t${x.id}`,
        to: `/tasks/task/${x.id}`,
        group: "tasks",
        node: (
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <ListChecks className={iconCls} aria-hidden />
            <span className="font-mono text-xs text-muted-foreground">T-{x.number}</span>
            <span className="truncate">{x.title}</span>
            <StatusBadge status={x.status} className="ml-auto shrink-0" />
          </span>
        ),
      }),
    );
    data.documents.items.forEach((x) =>
      out.push({
        key: `d${x.id}`,
        to: `/documents/document/${x.id}`,
        group: "documents",
        node: (
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <FileText className={iconCls} aria-hidden />
            <span className="truncate">{x.title}</span>
            {x.category && (
              <span className="ml-auto max-w-[40%] shrink-0 truncate text-xs text-muted-foreground">
                {x.category.name}
              </span>
            )}
          </span>
        ),
      }),
    );
    data.users?.items.forEach((x) =>
      out.push({
        key: `u${x.id}`,
        to: `/employees/employee/${x.id}`,
        group: "users",
        node: (
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <UserAvatar name={x.full_name} src={x.avatar_url} size={22} />
            <span className="truncate">{x.full_name}</span>
            <span className="ml-auto max-w-[40%] shrink-0 truncate text-xs text-muted-foreground">
              {x.position}
            </span>
          </span>
        ),
      }),
    );
    return out;
  }, [data, searching]);

  const rows = useMemo(() => [...navRows, ...found], [navRows, found]);

  useEffect(() => setActive(0), [trimmed, found.length]);
  useEffect(() => {
    if (!open) setText("");
  }, [open]);
  useEffect(() => {
    listRef.current?.querySelector(`[data-idx="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const go = (to: string) => {
    setOpen(false);
    navigate(to);
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(a + 1, rows.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Home") {
      e.preventDefault();
      setActive(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setActive(Math.max(rows.length - 1, 0));
    } else if (e.key === "Enter" && rows[active]) {
      e.preventDefault();
      go(rows[active].to);
    }
  };

  const groups: { id: Row["group"]; title: string; total?: number; all?: string }[] = [
    { id: "nav", title: t("palette.sections") },
    {
      id: "tasks",
      title: t("search.tasks"),
      total: data?.tasks.total,
      all: `/tasks/all?search=${encodeURIComponent(q)}`,
    },
    {
      id: "documents",
      title: t("search.documents"),
      total: data?.documents.total,
      all: `/documents?search=${encodeURIComponent(q)}`,
    },
    {
      id: "users",
      title: t("search.users"),
      total: data?.users?.total,
      all: `/employees?search=${encodeURIComponent(q)}`,
    },
  ];
  const settled = searching && q === trimmed && !isFetching;

  return (
    <D.Root open={open} onOpenChange={setOpen}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/50" />
        <D.Content className="fixed top-[6dvh] left-1/2 z-50 flex max-h-[88dvh] w-[calc(100%-1.5rem)] max-w-xl -translate-x-1/2 flex-col overflow-hidden rounded-dialog bg-card shadow-pop outline-none">
          <D.Title className="sr-only">{t("palette.title")}</D.Title>
          <D.Description className="sr-only">{t("palette.hint_empty")}</D.Description>
          <div className="flex shrink-0 items-center gap-2 border-b px-4">
            <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <input
              autoFocus
              role="combobox"
              aria-expanded
              aria-controls="palette-results"
              aria-activedescendant={rows[active] ? `palette-opt-${active}` : undefined}
              aria-label={t("search.placeholder")}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={onKey}
              placeholder={t("search.placeholder")}
              className="h-12 min-w-0 flex-1 bg-transparent text-sm outline-none"
            />
          </div>
          <div
            ref={listRef}
            id="palette-results"
            role="listbox"
            aria-label={t("palette.title")}
            className="min-h-0 flex-1 overflow-y-auto p-2"
          >
            {groups.map((g) => {
              const gr = rows.filter((r) => r.group === g.id);
              if (!gr.length) return null;
              return (
                <div key={g.id} role="group" aria-label={g.title} className="mb-1">
                  <div className="flex items-center justify-between gap-2 px-3 py-1.5 text-xs font-medium text-muted-foreground">
                    <span className="flex items-center gap-1.5">
                      {g.id === "users" && <Users className="size-3" aria-hidden />}
                      {g.title}
                      {g.total !== undefined && ` · ${g.total}`}
                    </span>
                    {g.all && (
                      <button
                        type="button"
                        className="-my-2 min-h-11 px-2 text-primary hover:underline md:min-h-9"
                        onClick={() => go(g.all!)}
                      >
                        {t("search.show_all")}
                      </button>
                    )}
                  </div>
                  {gr.map((r) => {
                    const idx = rows.indexOf(r);
                    return (
                      <div
                        key={r.key}
                        id={`palette-opt-${idx}`}
                        data-idx={idx}
                        role="option"
                        aria-selected={idx === active}
                        onMouseEnter={() => setActive(idx)}
                        onClick={() => go(r.to)}
                        className={cn(
                          "flex min-h-11 cursor-pointer items-center rounded-control px-3 py-2 text-sm",
                          idx === active && "bg-primary-soft",
                        )}
                      >
                        {r.node}
                      </div>
                    );
                  })}
                </div>
              );
            })}
            {!searching && navRows.length === 0 && trimmed.length > 0 && trimmed.length < 2 && (
              <p className="px-3 py-6 text-center text-sm text-muted-foreground">{t("palette.no_match")}</p>
            )}
            {!trimmed && (
              <p className="px-3 py-3 text-center text-xs text-muted-foreground">{t("palette.hint_empty")}</p>
            )}
            {searching && (isFetching || q !== trimmed) && (
              <p role="status" className="px-3 py-4 text-center text-sm text-muted-foreground">
                {t("common.loading")}
              </p>
            )}
            {searching && isError && (
              <p role="alert" className="px-3 py-4 text-center text-sm text-destructive">
                {t("common.error_generic")}
              </p>
            )}
            {settled && !isError && rows.length === 0 && (
              <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t("search.nothing")}</p>
            )}
          </div>
          <div className="hidden shrink-0 border-t px-4 py-2 text-xs text-muted-foreground md:block">
            {t("palette.keys")}
          </div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
