import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { usersApi } from "@/api/endpoints";
import type { UserShort } from "@/api/types";
import { UserAvatar } from "./UserAvatar";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return v;
}

interface Props {
  id?: string;
  value: UserShort[];
  onChange: (users: UserShort[]) => void;
  multiple?: boolean;
  /** Ограничить выбор сотрудниками отдела (uuid, через запятую). */
  department?: string;
  placeholder?: string;
  disabled?: boolean;
  exclude?: string[];
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
}

/** Async-select по /users/lookup/ с debounce 300 мс. */
export function UserPicker({ id, value, onChange, multiple, department, placeholder, disabled, exclude = [], ...aria }: Props) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const wrap = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const [pos, setPos] = useState<{ host: HTMLElement | null; style: CSSProperties }>({ host: null, style: {} });
  const q = useDebounced(text.trim());
  const canSearch = q.length >= 2 || !!department;

  const { data = [], isFetching } = useQuery({
    queryKey: ["users", "lookup", q, department],
    queryFn: () => usersApi.lookup({ search: q.length >= 2 ? q : undefined, department, limit: 20 }),
    enabled: open && canSearch,
    staleTime: 30_000,
  });

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      const n = e.target as Node;
      if (wrap.current && !wrap.current.contains(n) && !list.current?.contains(n)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  // Позиционирование списка: внутри диалога рендерим в сам диалог (не обрезается его прокруткой),
  // flip вверх, если снизу мало места, max-height ограничен видимой областью.
  const place = useCallback(() => {
    const w = wrap.current;
    if (!w) return;
    const r = w.getBoundingClientRect();
    const host = w.closest<HTMLElement>('[role="dialog"]');
    const below = window.innerHeight - r.bottom - 12;
    const above = r.top - 12;
    const up = below < 180 && above > below;
    const maxHeight = Math.max(96, Math.min(240, up ? above : below));
    if (!host) {
      setPos({ host: null, style: { maxHeight, ...(up ? { bottom: "100%", marginBottom: 4 } : { top: "100%", marginTop: 4 }) } });
      return;
    }
    const h = host.getBoundingClientRect();
    setPos({
      host,
      style: {
        position: "absolute",
        left: r.left - h.left,
        width: r.width,
        maxHeight,
        ...(up ? { bottom: h.bottom - r.top + 4 } : { top: r.bottom - h.top + 4 }),
      },
    });
  }, []);
  useLayoutEffect(() => {
    if (!open) return;
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, place, value.length, text]);

  const selectedIds = new Set(value.map((u) => u.id));
  const options = data.filter((u) => !selectedIds.has(u.id) && !exclude.includes(u.id));

  const pick = (u: UserShort) => {
    onChange(multiple ? [...value, u] : [u]);
    setText("");
    setActive(0);
    if (!multiple) setOpen(false);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, options.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && open && options[active]) {
      e.preventDefault();
      pick(options[active]);
    } else if (e.key === "Escape") setOpen(false);
    else if (e.key === "Backspace" && !text && value.length) onChange(value.slice(0, -1));
  };

  const single = !multiple && value[0];
  const wrapList = (ul: React.ReactElement) => (pos.host ? createPortal(ul, pos.host) : ul);

  return (
    <div ref={wrap} className="relative">
      <div
        className={cn(
          "flex min-h-11 flex-wrap items-center gap-1.5 rounded-[1.375rem] bg-muted/70 shadow-[inset_0_0_0_1px_var(--border)] px-3 py-1.5 focus-within:bg-card focus-within:outline-2 focus-within:outline-ring",
          aria["aria-invalid"] && "border-destructive",
          disabled && "opacity-60",
        )}
      >
        {value.map((u) => (
          <span key={u.id} className="inline-flex items-center gap-1.5 rounded-full bg-muted py-0.5 pr-1 pl-0.5 text-sm">
            <UserAvatar name={u.full_name} src={u.avatar_url} size={20} />
            {u.full_name}
            {!disabled && (
              <button
                type="button"
                aria-label={t("common.remove_item", { name: u.full_name })}
                data-touch-ok="expanded hit area" className="relative rounded-full p-0.5 hover:bg-border after:absolute after:-inset-3.5 after:content-['']"
                onClick={() => onChange(value.filter((x) => x.id !== u.id))}
              >
                <X className="size-3" aria-hidden />
              </button>
            )}
          </span>
        ))}
        {!single && (
          <input
            id={id}
            role="combobox"
            aria-expanded={open}
            aria-controls={listId}
            aria-autocomplete="list"
            disabled={disabled}
            value={text}
            placeholder={value.length ? "" : (placeholder ?? t("picker.placeholder"))}
            onChange={(e) => {
              setText(e.target.value);
              setOpen(true);
              setActive(0);
            }}
            onFocus={() => setOpen(true)}
            onKeyDown={onKeyDown}
            className="min-w-24 flex-1 bg-transparent px-1 py-1 text-sm outline-none"
            {...aria}
          />
        )}
      </div>
      {open && !disabled && wrapList(
        <ul
          ref={list}
          id={listId}
          role="listbox"
          style={pos.style}
          className={cn("z-[60] overflow-auto rounded-2xl border border-border/60 bg-card p-1.5 shadow-pop", !pos.host && "absolute w-full")}
        >
          {!canSearch && <li className="px-3 py-2 text-sm text-muted-foreground">{t("picker.min_chars")}</li>}
          {canSearch && isFetching && <li className="px-3 py-2 text-sm text-muted-foreground">{t("common.loading")}</li>}
          {canSearch && !isFetching && options.length === 0 && (
            <li className="px-3 py-2 text-sm text-muted-foreground">{t("picker.nothing")}</li>
          )}
          {options.map((u, i) => (
            <li
              key={u.id}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => pick(u)}
              onMouseEnter={() => setActive(i)}
              className={cn("flex cursor-pointer items-center gap-2 rounded-xl px-3 py-1.5 text-sm max-md:min-h-11", i === active && "bg-muted")}
            >
              <UserAvatar name={u.full_name} src={u.avatar_url} size={24} />
              <span className="min-w-0">
                <span className="block truncate">{u.full_name}</span>
                <span className="block truncate text-xs text-muted-foreground">
                  {[u.position, u.department?.name].filter(Boolean).join(" · ")}
                </span>
              </span>
            </li>
          ))}
        </ul>,
      )}
    </div>
  );
}

interface IdPickerProps extends Omit<Props, "value" | "onChange" | "multiple"> {
  value: string[];
  onChange: (ids: string[]) => void;
  multiple?: boolean;
  /** Уже известные пользователи (чтобы не запрашивать имена). */
  known?: UserShort[];
}

/** Обёртка над UserPicker для RHF: значение — id, имена подгружаются через /users/lookup/?ids=. */
export function UserIdPicker({ value, onChange, multiple, known = [], ...rest }: IdPickerProps) {
  const [cache, setCache] = useState<UserShort[]>(known);
  const missing = value.filter((id) => !cache.some((u) => u.id === id));
  const { data } = useQuery({
    queryKey: ["users", "lookup", "ids", missing.join(",")],
    queryFn: () => usersApi.lookup({ ids: missing }),
    enabled: missing.length > 0,
    staleTime: 60_000,
  });
  const users = [...cache, ...(data ?? [])];
  const selected = value.map((id) => users.find((u) => u.id === id)).filter((u): u is UserShort => !!u);
  return (
    <UserPicker
      {...rest}
      multiple={multiple}
      value={selected}
      onChange={(list) => {
        setCache((c) => [...c, ...list.filter((u) => !c.some((x) => x.id === u.id))]);
        onChange(list.map((u) => u.id));
      }}
    />
  );
}
