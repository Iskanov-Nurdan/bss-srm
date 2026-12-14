import { describe, expect, it, vi } from "vitest";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useForm } from "react-hook-form";
import { Field, Select } from "@/components/ui/form";
import { pickOption } from "./utils";

describe("Select (Pill)", () => {
  it("показывает выбранную опцию, по выбору в меню вызывает onChange с e.target.value", async () => {
    const onChange = vi.fn((e: React.ChangeEvent<HTMLSelectElement>) => e.target.value);
    render(
      <Select aria-label="Приоритет" value="b" onChange={onChange}>
        <option value="a">Низкий</option>
        <option value="b">Высокий</option>
      </Select>,
    );
    const trigger = screen.getByRole("button", { name: "Приоритет" });
    expect(trigger).toHaveTextContent("Высокий");
    expect(trigger.querySelector("[data-select-arrow]")).toHaveAttribute("aria-hidden", "true");
    await pickOption(trigger, "Низкий");
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.results[0].value).toBe("a");
  });

  it("выбранный пункт отмечен в меню; повторный выбор того же значения не вызывает onChange", async () => {
    const onChange = vi.fn();
    render(
      <Select aria-label="p" value="b" onChange={onChange}>
        <option value="a">A</option>
        <option value="b">B</option>
      </Select>,
    );
    await userEvent.click(screen.getByRole("button", { name: "p" }));
    expect(await screen.findByRole("menuitemradio", { name: "B" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("menuitemradio", { name: "A" })).toHaveAttribute("aria-checked", "false");
    await userEvent.click(screen.getByRole("menuitemradio", { name: "B" }));
    expect(onChange).not.toHaveBeenCalled();
  });

  it("ширина-класс применяется к обёртке; поле — капсула", () => {
    render(
      <Select aria-label="x" className="w-36" defaultValue="a">
        <option value="a">A</option>
      </Select>,
    );
    const trigger = screen.getByRole("button", { name: "x" });
    expect(trigger.closest("[data-select-wrap]")?.className).toContain("w-36");
    expect(trigger.className).toContain("rounded-full");
  });

  it("управляется с клавиатуры: Tab → Enter открывает, стрелка + Enter выбирает", async () => {
    const onChange = vi.fn();
    render(
      <Select aria-label="k" defaultValue="a" onChange={onChange}>
        <option value="a">A</option>
        <option value="b">B</option>
      </Select>,
    );
    await userEvent.tab();
    const trigger = screen.getByRole("button", { name: "k" });
    expect(trigger).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    await screen.findByRole("menu");
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(trigger).toHaveTextContent("B");
  });

  it("клик по тексту оборачивающего <label> открывает меню (как у нативного select)", async () => {
    render(
      <label>
        Отдел
        <Select value="a" onChange={() => {}}>
          <option value="a">IT</option>
          <option value="b">Юристы</option>
        </Select>
      </label>,
    );
    await userEvent.click(screen.getByText("Отдел"));
    expect(await screen.findByRole("menuitemradio", { name: "Юристы" })).toBeInTheDocument();
  });

  it("disabled-плейсхолдер виден в поле, но не предлагается в меню", async () => {
    render(
      <Select aria-label="d" defaultValue="">
        <option value="" disabled>
          Выберите
        </option>
        <option value="x">X</option>
      </Select>,
    );
    const trigger = screen.getByRole("button", { name: "d" });
    expect(trigger).toHaveTextContent("Выберите");
    await userEvent.click(trigger);
    await screen.findByRole("menu");
    expect(screen.queryByRole("menuitemradio", { name: "Выберите" })).toBeNull();
  });

  it("работает с React Hook Form: register, Field (label → кнопка), submit и reset", async () => {
    const onSubmit = vi.fn();
    let api: { reset: (v: { p: string }) => void } | null = null;
    function F() {
      const { register, handleSubmit, reset } = useForm({ defaultValues: { p: "a" } });
      api = { reset };
      return (
        <form onSubmit={handleSubmit(onSubmit)}>
          <Field label="Приоритет">
            {(p) => (
              <Select {...p} {...register("p")}>
                <option value="a">A</option>
                <option value="b">B</option>
              </Select>
            )}
          </Field>
          <button type="submit">ok</button>
        </form>
      );
    }
    render(<F />);
    const trigger = screen.getByLabelText("Приоритет");
    expect(trigger.tagName).toBe("BUTTON");
    expect(trigger).toHaveTextContent("A");
    await pickOption(trigger, "B");
    expect(trigger).toHaveTextContent("B");
    await userEvent.click(screen.getByText("ok"));
    expect(onSubmit.mock.calls[0][0]).toEqual({ p: "b" });
    // программная запись (reset) обновляет подпись в капсуле
    act(() => api!.reset({ p: "a" }));
    expect(trigger).toHaveTextContent("A");
  });
});
