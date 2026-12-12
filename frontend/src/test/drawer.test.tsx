import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Drawer } from "@/components/ui/drawer";

describe("Drawer", () => {
  it("открыт: диалог с заголовком, закрывается крестом и Esc", async () => {
    const onOpenChange = vi.fn();
    render(
      <Drawer open onOpenChange={onOpenChange} title="Карточка">
        <p>Содержимое</p>
      </Drawer>,
    );
    expect(screen.getByRole("dialog", { name: "Карточка" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Закрыть" }));
    expect(onOpenChange).toHaveBeenCalledWith(false);
    await userEvent.keyboard("{Escape}");
    expect(onOpenChange).toHaveBeenCalledTimes(2);
  });

  it("закрыт: ничего не рендерит", () => {
    render(
      <Drawer open={false} onOpenChange={() => {}} title="Карточка">
        x
      </Drawer>,
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("режим формы: submit вызывает onSubmit, «Отмена» закрывает, submitting блокирует кнопку", async () => {
    const onSubmit = vi.fn((e) => e.preventDefault());
    const onOpenChange = vi.fn();
    const { rerender } = render(
      <Drawer open onOpenChange={onOpenChange} title="Форма" onSubmit={onSubmit} submitLabel="Создать">
        <input aria-label="Имя" />
      </Drawer>,
    );
    await userEvent.type(screen.getByLabelText("Имя"), "а{Enter}");
    expect(onSubmit).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole("button", { name: "Создать" }));
    expect(onSubmit).toHaveBeenCalledTimes(2);
    await userEvent.click(screen.getByRole("button", { name: "Отмена" }));
    expect(onOpenChange).toHaveBeenCalledWith(false);
    rerender(
      <Drawer open onOpenChange={onOpenChange} title="Форма" onSubmit={onSubmit} submitting>
        <input aria-label="Имя" />
      </Drawer>,
    );
    expect(screen.getByRole("button", { name: /Сохранить/ })).toBeDisabled();
  });

  it("произвольный подвал", () => {
    render(
      <Drawer open onOpenChange={() => {}} title="Просмотр" footer={<button>Действие</button>}>
        x
      </Drawer>,
    );
    expect(screen.getByRole("button", { name: "Действие" })).toBeInTheDocument();
  });
});
