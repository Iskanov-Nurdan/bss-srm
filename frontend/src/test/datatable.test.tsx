import { describe, expect, it, vi } from "vitest";
import { useState } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DataTable, type Column, type SortState } from "@/components/DataTable";
import { pickOption } from "./utils";

interface Row {
  id: string;
  name: string;
  dept: string;
}
const rows: Row[] = [
  { id: "1", name: "Анна", dept: "ИТ" },
  { id: "2", name: "Борис", dept: "Юристы" },
];
const columns: Column<Row>[] = [
  { id: "name", header: "Имя", sortable: true, primary: true, cell: (r) => r.name },
  { id: "dept", header: "Отдел", cell: (r) => r.dept },
];
const base = { columns, getRowId: (r: Row) => r.id, label: "Люди", emptyTitle: "Пусто" };

function mockWide(wide: boolean) {
  window.matchMedia = ((q: string) => ({
    matches: wide && q.includes("min-width: 768px"),
    media: q,
    addEventListener: () => {},
    removeEventListener: () => {},
  })) as unknown as typeof window.matchMedia;
}

describe("DataTable", () => {
  it("рисует таблицу со строками и подписью", () => {
    mockWide(true);
    render(<DataTable {...base} rows={rows} />);
    const table = screen.getByRole("table", { name: "Люди" });
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(within(table).getByText("Борис")).toBeInTheDocument();
  });

  it("сортировка: asc → desc → сброс, aria-sort", async () => {
    mockWide(true);
    const onSort = vi.fn();
    const Harness = () => {
      const [sort, setSort] = useState<SortState | null>(null);
      return (
        <DataTable
          {...base}
          rows={rows}
          sort={sort}
          onSortChange={(s) => {
            onSort(s);
            setSort(s);
          }}
        />
      );
    };
    const user = userEvent.setup();
    render(<Harness />);
    const th = screen.getByRole("columnheader", { name: /Имя/ });
    expect(th).toHaveAttribute("aria-sort", "none");
    await user.click(within(th).getByRole("button"));
    expect(onSort).toHaveBeenLastCalledWith({ id: "name", dir: "asc" });
    expect(th).toHaveAttribute("aria-sort", "ascending");
    await user.click(within(th).getByRole("button"));
    expect(onSort).toHaveBeenLastCalledWith({ id: "name", dir: "desc" });
    await user.click(within(th).getByRole("button"));
    expect(onSort).toHaveBeenLastCalledWith(null);
    // несортируемая колонка — без кнопки
    expect(within(screen.getByRole("columnheader", { name: "Отдел" })).queryByRole("button")).toBeNull();
  });

  it("выбор строк: одна, все, снять; панель массовых действий", async () => {
    mockWide(true);
    const user = userEvent.setup();
    const Harness = () => {
      const [sel, setSel] = useState<string[]>([]);
      return (
        <DataTable
          {...base}
          rows={rows}
          selected={sel}
          onSelectedChange={setSel}
          bulkActions={(ids) => <button>Экспорт {ids.length}</button>}
        />
      );
    };
    render(<Harness />);
    await user.click(screen.getAllByRole("checkbox", { name: "Выбрать строку" })[0]);
    expect(screen.getByText("Выбрано: 1")).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Выбрать все строки" }));
    expect(screen.getByText("Выбрано: 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Экспорт 2" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Снять выбор" }));
    expect(screen.queryByText(/Выбрано/)).toBeNull();
  });

  it("состояния loading / error с повтором / empty", async () => {
    mockWide(true);
    const onRetry = vi.fn();
    const { rerender } = render(<DataTable {...base} rows={undefined} loading />);
    expect(screen.getByRole("status", { name: "Загрузка…" })).toBeInTheDocument();
    rerender(<DataTable {...base} rows={undefined} error onRetry={onRetry} />);
    await userEvent.click(screen.getByRole("button", { name: "Повторить" }));
    expect(onRetry).toHaveBeenCalled();
    rerender(<DataTable {...base} rows={[]} emptyDescription="Сбросьте фильтры" />);
    expect(screen.getByText("Пусто")).toBeInTheDocument();
    expect(screen.getByText("Сбросьте фильтры")).toBeInTheDocument();
  });

  it("пагинация и тулбар", async () => {
    mockWide(true);
    const onPage = vi.fn();
    render(
      <DataTable
        {...base}
        rows={rows}
        toolbar={<input aria-label="Поиск" />}
        pagination={{ page: 1, pageSize: 2, count: 5, onPage }}
      />,
    );
    expect(screen.getByLabelText("Поиск")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Вперёд" }));
    expect(onPage).toHaveBeenCalledWith(2);
  });

  it("мобильный: карточки с подписями полей и выбор сортировки через select", async () => {
    mockWide(false);
    const onSort = vi.fn();
    render(<DataTable {...base} rows={rows} sort={null} onSortChange={onSort} />);
    expect(screen.queryByRole("table")).toBeNull();
    const list = screen.getByRole("list", { name: "Люди" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(within(list).getAllByText("Отдел")).toHaveLength(2);
    await pickOption(screen.getByRole("button", { name: "Сортировка" }), "Имя — по убыванию");
    expect(onSort).toHaveBeenCalledWith({ id: "name", dir: "desc" });
  });

  it("мобильный режим scroll оставляет таблицу", () => {
    mockWide(false);
    render(<DataTable {...base} rows={rows} mobile="scroll" />);
    expect(screen.getByRole("table")).toBeInTheDocument();
  });
});
