import type { ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { Checkbox, Select } from "@/components/ui/form";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, Skeleton, tdCls, thCls } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

export type SortDir = "asc" | "desc";
export interface SortState {
  id: string;
  dir: SortDir;
}

export interface Column<T> {
  id: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Сортируемая колонка: сортировка делегируется родителю (серверный ordering). */
  sortable?: boolean;
  /** Главная колонка: на мобильном — заголовок карточки (по умолчанию первая). */
  primary?: boolean;
  /** Не показывать в карточке на мобильном. */
  hideOnCard?: boolean;
  className?: string;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  /** undefined — данных ещё нет. */
  rows: T[] | undefined;
  getRowId: (row: T) => string;
  /** Подпись таблицы для скринридеров. */
  label: string;
  loading?: boolean;
  /** true или текст ошибки API. */
  error?: boolean | string;
  onRetry?: () => void;
  emptyTitle: string;
  emptyDescription?: string;
  emptyAction?: ReactNode;
  sort?: SortState | null;
  /** Задан → сортируемые колонки кликабельны. Колонку «выключает» тот же клик по третьему состоянию (null). */
  onSortChange?: (sort: SortState | null) => void;
  /** Фильтры над таблицей (FilterBar, поиск). */
  toolbar?: ReactNode;
  /** Выбор строк: массив id и колбэк. */
  selected?: string[];
  onSelectedChange?: (ids: string[]) => void;
  /** Действия над выбранными строками. */
  bulkActions?: (ids: string[]) => ReactNode;
  pagination?: { page: number; pageSize: number; count: number; onPage: (p: number) => void };
  /** Мобильный вид: карточки (по умолчанию) или горизонтальная прокрутка внутри контейнера. */
  mobile?: "cards" | "scroll";
  /** Ссылка/клик по строке — только как класс подсветки; сам переход делается в ячейке. */
  rowClassName?: (row: T) => string | undefined;
  className?: string;
}

function nextSort(cur: SortState | null | undefined, id: string): SortState | null {
  if (!cur || cur.id !== id) return { id, dir: "asc" };
  return cur.dir === "asc" ? { id, dir: "desc" } : null;
}

function SortIcon({ dir }: { dir?: SortDir }) {
  const c = "size-3.5 shrink-0";
  if (dir === "asc") return <ArrowUp className={c} aria-hidden />;
  if (dir === "desc") return <ArrowDown className={c} aria-hidden />;
  return <ChevronsUpDown className={cn(c, "opacity-50")} aria-hidden />;
}

/**
 * Общая таблица списков: сортировка (серверная — через sort/onSortChange), фильтры (toolbar), пагинация,
 * выбор строк, состояния loading/empty/error. На < 768px — карточки (или прокрутка внутри контейнера).
 */
export function DataTable<T>({
  columns,
  rows,
  getRowId,
  label,
  loading,
  error,
  onRetry,
  emptyTitle,
  emptyDescription,
  emptyAction,
  sort,
  onSortChange,
  toolbar,
  selected,
  onSelectedChange,
  bulkActions,
  pagination,
  mobile = "cards",
  rowClassName,
  className,
}: DataTableProps<T>) {
  const isWide = useMediaQuery("(min-width: 768px)");
  const selectable = !!onSelectedChange;
  const sel = selected ?? [];
  const ids = (rows ?? []).map(getRowId);
  const allSelected = ids.length > 0 && ids.every((id) => sel.includes(id));
  const someSelected = !allSelected && ids.some((id) => sel.includes(id));
  const toggleAll = () =>
    onSelectedChange?.(
      allSelected ? sel.filter((id) => !ids.includes(id)) : Array.from(new Set([...sel, ...ids])),
    );
  const toggle = (id: string) =>
    onSelectedChange?.(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  const sortable = columns.filter((c) => c.sortable && onSortChange);
  const cards = !isWide && mobile === "cards";
  const showRows = !loading && !error && rows && rows.length > 0;
  const colName = (id: string) => columns.find((c) => c.id === id)?.header ?? id;

  const body = () => {
    if (loading && !rows)
      return (
        <div className="space-y-2 p-4" role="status" aria-label={t("common.loading")}>
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-11" />
          ))}
        </div>
      );
    if (error)
      return <ErrorState message={typeof error === "string" ? error : undefined} onRetry={onRetry} />;
    if (!rows || rows.length === 0)
      return <EmptyState title={emptyTitle} description={emptyDescription} action={emptyAction} />;
    if (cards) return renderCards();
    return renderTable();
  };

  const renderCards = () => {
    const primary = columns.find((c) => c.primary) ?? columns[0];
    const rest = columns.filter((c) => c !== primary && !c.hideOnCard);
    return (
      <ul aria-label={label} className="divide-y divide-border/60">
        {rows!.map((row) => {
          const id = getRowId(row);
          return (
            <li
              key={id}
              className={cn("flex gap-3 p-4", sel.includes(id) && "bg-primary-soft/50", rowClassName?.(row))}
            >
              {selectable && (
                <label className="-m-2 flex size-11 shrink-0 items-center justify-center">
                  <Checkbox
                    checked={sel.includes(id)}
                    onChange={() => toggle(id)}
                    aria-label={t("table.select_row")}
                  />
                </label>
              )}
              <div className="min-w-0 flex-1 space-y-2">
                <div className="min-w-0 font-medium break-words">{primary.cell(row)}</div>
                {rest.length > 0 && (
                  <dl className="grid grid-cols-[minmax(0,7rem)_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm">
                    {rest.map((c) => (
                      <div key={c.id} className="contents">
                        <dt className="text-xs text-muted-foreground">{c.header}</dt>
                        <dd className="min-w-0 break-words">{c.cell(row)}</dd>
                      </div>
                    ))}
                  </dl>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    );
  };

  const renderTable = () => (
    <div className="relative max-w-full overflow-x-auto px-2 pb-2">
      <table className="w-full text-sm" aria-label={label}>
        <thead>
          <tr>
            {selectable && (
              <th scope="col" className="w-11 px-3 py-3">
                <Checkbox
                  checked={allSelected}
                  ref={(el) => el && (el.indeterminate = someSelected)}
                  onChange={toggleAll}
                  aria-label={t("table.select_all")}
                />
              </th>
            )}
            {columns.map((c) => {
              const active = sort?.id === c.id ? sort : null;
              const canSort = c.sortable && onSortChange;
              return (
                <th
                  key={c.id}
                  scope="col"
                  className={cn(thCls, c.className)}
                  aria-sort={
                    active
                      ? active.dir === "asc"
                        ? "ascending"
                        : "descending"
                      : canSort
                        ? "none"
                        : undefined
                  }
                >
                  {canSort ? (
                    <button
                      type="button"
                      onClick={() => onSortChange(nextSort(sort, c.id))}
                      className="-mx-2 inline-flex min-h-9 items-center gap-1.5 rounded-full px-2 transition hover:bg-muted hover:text-foreground"
                    >
                      {c.header}
                      <SortIcon dir={active?.dir} />
                    </button>
                  ) : (
                    c.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows!.map((row) => {
            const id = getRowId(row);
            return (
              <tr
                key={id}
                className={cn(
                  "hover:bg-muted/40",
                  sel.includes(id) && "bg-primary-soft/50",
                  rowClassName?.(row),
                )}
              >
                {selectable && (
                  <td className="w-11 px-3 py-3.5">
                    <Checkbox
                      checked={sel.includes(id)}
                      onChange={() => toggle(id)}
                      aria-label={t("table.select_row")}
                    />
                  </td>
                )}
                {columns.map((c) => (
                  <td key={c.id} className={cn(tdCls, c.className)}>
                    {c.cell(row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );

  return (
    <div
      className={cn("rounded-card border border-border/50 bg-card shadow-soft", className)}
      aria-busy={loading || undefined}
    >
      {(toolbar || (cards && sortable.length > 0)) && (
        <div className="flex flex-wrap items-center gap-2 border-b p-3">
          {toolbar}
          {cards && sortable.length > 0 && (
            <Select
              aria-label={t("table.sort")}
              className="w-auto"
              value={sort ? `${sort.id}:${sort.dir}` : ""}
              onChange={(e) => {
                const [id, dir] = e.target.value.split(":");
                onSortChange!(id ? { id, dir: dir as SortDir } : null);
              }}
            >
              <option value="">{t("table.sort_none")}</option>
              {sortable.flatMap((c) => [
                <option key={`${c.id}:asc`} value={`${c.id}:asc`}>
                  {t("table.sort_asc", { name: colName(c.id) })}
                </option>,
                <option key={`${c.id}:desc`} value={`${c.id}:desc`}>
                  {t("table.sort_desc", { name: colName(c.id) })}
                </option>,
              ])}
            </Select>
          )}
        </div>
      )}
      {selectable && sel.length > 0 && (
        <div
          className="flex flex-wrap items-center gap-2 border-b bg-primary-soft/60 px-4 py-2 text-sm"
          role="status"
        >
          <span className="font-medium">{t("table.selected", { count: sel.length })}</span>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {bulkActions?.(sel)}
            <Button variant="ghost" size="sm" onClick={() => onSelectedChange?.([])}>
              {t("table.clear_selection")}
            </Button>
          </div>
        </div>
      )}
      {body()}
      {showRows && pagination && <Pagination {...pagination} />}
    </div>
  );
}
