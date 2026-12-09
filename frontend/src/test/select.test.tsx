import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useForm } from "react-hook-form";
import { Field, Select } from "@/components/ui/form";

describe("Select", () => {
  it("показывает значение, вызывает onChange и рисует стрелку", async () => {
    const onChange = vi.fn();
    render(
      <Select aria-label="Приоритет" value="b" onChange={onChange}>
        <option value="a">Низкий</option>
        <option value="b">Высокий</option>
      </Select>,
    );
    const sel = screen.getByRole("combobox", { name: "Приоритет" }) as HTMLSelectElement;
    expect(sel.value).toBe("b");
    expect(sel.parentElement?.querySelector("[data-select-arrow]")).not.toBeNull();
    await userEvent.selectOptions(sel, "a");
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("ширина-класс применяется к обёртке, а не к select", () => {
    render(
      <Select aria-label="x" className="w-36" defaultValue="a">
        <option value="a">A</option>
      </Select>,
    );
    const sel = screen.getByRole("combobox");
    expect(sel.parentElement?.className).toContain("w-36");
  });

  it("доступен с клавиатуры (Tab-фокус), стрелка скрыта от AT", async () => {
    render(
      <Select aria-label="k" defaultValue="a">
        <option value="a">A</option>
        <option value="b">B</option>
      </Select>,
    );
    await userEvent.tab();
    const sel = screen.getByRole("combobox") as HTMLSelectElement;
    expect(sel).toHaveFocus();
    // нативный select: стрелки/пробел обрабатывает браузер; здесь важно, что он фокусируем и не скрыт от AT
    expect(sel).not.toHaveAttribute("tabindex", "-1");
    expect(sel).not.toHaveAttribute("aria-hidden");
    expect(sel.parentElement?.querySelector("[data-select-arrow]")).toHaveAttribute("aria-hidden", "true");
  });

  it("работает с React Hook Form register и Field", async () => {
    const onSubmit = vi.fn();
    function F() {
      const { register, handleSubmit } = useForm({ defaultValues: { p: "a" } });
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
    await userEvent.selectOptions(screen.getByLabelText("Приоритет"), "b");
    await userEvent.click(screen.getByText("ok"));
    expect(onSubmit.mock.calls[0][0]).toEqual({ p: "b" });
  });
});
