import { useEffect, useMemo, useState } from "react";
import * as D from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { FileText, ListChecks, Search, Users } from "lucide-react";
import { searchApi } from "@/api/endpoints";
import { useDebouncedValue } from "@/lib/hooks";
import { useUiStore } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { UserAvatar } from "@/components/UserAvatar";
import { StatusBadge } from "@/components/badges";
import { t } from "@/i18n";

interface Row {
  key: string;
  to: string;
  group: string;
  node: React.ReactNode;
}

/** Ctrl+K: /search/?q=, группы «Задачи / Документы / Сотрудники» с total и «Показать все». */
export function GlobalSearch() {
  const open = useUiStore((s) => s.searchOpen);
  const setOpen = useUiStore((s) => s.setSearchOpen);
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const q = useDebouncedValue(text.trim(), 300);

  const { data, isFetching, isError } = useQuery({
    queryKey: ["search", q],
    queryFn: () => searchApi.search(q),
    enabled: open && q.length >= 2,
    staleTime: 10_000,
  });

  const rows = useMemo<Row[]>(() => {
    if (!data) return [];
    const out: Row[] = [];
    data.tasks.items.forEach((x) =>
      out.push({
        key: `t${x.id}`,
        to: `/tasks/task/${x.id}`,
        group: "tasks",
        node: (
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <ListChecks className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <span className="font-mono text-xs text-muted-foreground">T-{x.number}</span>
            <span className="truncate">{x.title}</span>
            <StatusBadge status={x.status} className="ml-auto" />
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
            <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <span className="truncate">{x.title}</span>
            {x.category && <span className="ml-auto truncate text-xs text-muted-foreground">{x.category.name}</span>}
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
            <span className="ml-auto truncate text-xs text-muted-foreground">{x.position}</span>
          </span>
        ),
      }),
    );
    return out;
  }, [data]);

  useEffect(() => setActive(0), [rows.length]);
  useEffect(() => {
    if (!open) setText("");
  }, [open]);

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
    } else if (e.key === "Enter" && rows[active]) {
      e.preventDefault();
      go(rows[active].to);
    }
  };

  const groups: { id: "tasks" | "documents" | "users"; title: string; total: number | undefined; all: string }[] = [
    { id: "tasks", title: t("search.tasks"), total: data?.tasks.total, all: `/tasks/all?search=${encodeURIComponent(q)}` },
    { id: "documents", title: t("search.documents"), total: data?.documents.total, all: `/documents?search=${encodeURIComponent(q)}` },
    { id: "users", title: t("search.users"), total: data?.users?.total, all: `/employees?search=${encodeURIComponent(q)}` },
  ];

  return (
    <D.Root open={open} onOpenChange={setOpen}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/50" />
        <D.Content className="fixed top-[8vh] left-1/2 z-50 w-[calc(100%-1.5rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-dialog bg-card shadow-pop outline-none">
          <D.Title className="sr-only">{t("search.open")}</D.Title>
          <D.Description className="sr-only">{t("search.hint")}</D.Description>
          <div className="flex items-center gap-2 border-b px-3">
            <Search className="size-4 text-muted-foreground" aria-hidden />
            <input
              autoFocus
              role="combobox"
              aria-expanded
              aria-controls="search-results"
              aria-label={t("search.placeholder")}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={onKey}
              placeholder={t("search.placeholder")}
              className="h-12 flex-1 bg-transparent text-sm outline-none"
            />
          </div>
          <div id="search-results" role="listbox" className="max-h-[60vh] overflow-y-auto p-2">
            {q.length < 2 && <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t("search.hint")}</p>}
            {q.length >= 2 && isFetching && <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t("common.loading")}</p>}
            {q.length >= 2 && isError && <p role="alert" className="px-3 py-8 text-center text-sm text-destructive">{t("common.error_generic")}</p>}
            {q.length >= 2 && !isFetching && data && rows.length === 0 && (
              <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t("search.nothing")}</p>
            )}
            {!isFetching &&
              data &&
              groups.map((g) => {
                const gr = rows.filter((r) => r.group === g.id);
                if (!gr.length) return null;
                return (
                  <div key={g.id} className="mb-1">
                    <div className="flex items-center justify-between px-3 py-1.5 text-xs font-medium text-muted-foreground">
                      <span className="flex items-center gap-1.5">
                        {g.id === "users" && <Users className="size-3" aria-hidden />}
                        {g.title} · {g.total}
                      </span>
                      <button className="text-primary hover:underline" onClick={() => go(g.all)}>
                        {t("search.show_all")}
                      </button>
                    </div>
                    {gr.map((r) => {
                      const idx = rows.indexOf(r);
                      return (
                        <div
                          key={r.key}
                          role="option"
                          aria-selected={idx === active}
                          onMouseEnter={() => setActive(idx)}
                          onClick={() => go(r.to)}
                          className={cn("flex cursor-pointer items-center rounded-control px-3 py-2 text-sm", idx === active && "bg-primary-soft")}
                        >
                          {r.node}
                        </div>
                      );
                    })}
                  </div>
                );
              })}
          </div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
