import * as M from "@radix-ui/react-dropdown-menu";
import {
  Children,
  Fragment,
  forwardRef,
  isValidElement,
  useCallback,
  useEffect,
  useReducer,
  useRef,
  useState,
  type FocusEvent,
  type ReactElement,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * Pill Select (капсульный выпадающий список) — единый Select приложения.
 *
 * API совпадает с нативным <select>: children — <option>, value/defaultValue, onChange(e) c e.target.value,
 * RHF `register` (ref + name + onChange/onBlur). Источник правды — скрытый нативный <select>: выбор в меню
 * пишет в него значение и диспатчит настоящий `change`, поэтому обработчики страниц и RHF работают без изменений.
 * Визуальная часть — кнопка-капсула + меню Radix DropdownMenu (портал, клавиатура, typeahead, коллизии с краями).
 *
 * className (ширина, внешние отступы) применяется к обёртке. Атрибуты id/aria-* (от Field) — к кнопке,
 * чтобы <label htmlFor> и aria-label указывали на фокусируемый элемент.
 */

interface Opt {
  value: string;
  label: string;
  disabled: boolean;
}

const textOf = (node: ReactNode): string =>
  Children.toArray(node)
    .map((c) =>
      typeof c === "string" || typeof c === "number"
        ? String(c)
        : isValidElement(c)
          ? textOf((c.props as { children?: ReactNode }).children)
          : "",
    )
    .join("");

function collectOptions(children: ReactNode, out: Opt[] = []): Opt[] {
  Children.forEach(children, (c) => {
    if (!isValidElement(c)) return;
    const el = c as ReactElement<{ children?: ReactNode; value?: unknown; disabled?: boolean }>;
    if (el.type === Fragment || el.type === "optgroup") collectOptions(el.props.children, out);
    else if (el.type === "option") {
      const label = textOf(el.props.children);
      out.push({
        value: el.props.value == null ? label : String(el.props.value),
        label,
        disabled: !!el.props.disabled,
      });
    }
  });
  return out;
}

const nativeValue = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!;
const nativeIndex = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "selectedIndex")!;

/** Программная запись value/selectedIndex (RHF reset/setValue) не даёт событий — перехватываем, чтобы перерисовать подпись. */
function watchProgrammatic(el: HTMLSelectElement, notify: () => void) {
  for (const [key, d] of [
    ["value", nativeValue],
    ["selectedIndex", nativeIndex],
  ] as const) {
    Object.defineProperty(el, key, {
      configurable: true,
      get() {
        return d.get!.call(this);
      },
      set(v) {
        d.set!.call(this, v);
        notify();
      },
    });
  }
}

/** Общая форма капсулы: используется и Select, и Input. */
export const pillControl =
  "rounded-full border border-transparent bg-muted/70 text-sm shadow-[inset_0_0_0_1px_var(--border)] transition-[background-color,box-shadow] duration-150 hover:bg-muted hover:shadow-[inset_0_0_0_1px_color-mix(in_oklab,var(--foreground)_18%,var(--border))] focus-visible:bg-card focus-visible:outline-2 focus-visible:outline-offset-0 disabled:pointer-events-none disabled:opacity-60 aria-[invalid=true]:shadow-[inset_0_0_0_1px_var(--destructive)]";

type SelectProps = SelectHTMLAttributes<HTMLSelectElement>;

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  {
    className,
    children,
    id,
    value,
    defaultValue,
    disabled,
    onBlur,
    "aria-label": ariaLabel,
    "aria-labelledby": ariaLabelledby,
    "aria-describedby": ariaDescribedby,
    "aria-invalid": ariaInvalid,
    title,
    ...rest
  },
  ref,
) {
  const options = collectOptions(children);
  const selRef = useRef<HTMLSelectElement | null>(null);
  const [, rerender] = useReducer((n: number) => n + 1, 0);
  const [open, setOpen] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  const setRefs = useCallback(
    (el: HTMLSelectElement | null) => {
      if (el && selRef.current !== el) watchProgrammatic(el, rerender);
      selRef.current = el;
      if (typeof ref === "function") ref(el);
      else if (ref) ref.current = el;
    },
    [ref],
  );

  // Первый рендер: DOM-значение (RHF defaultValues) ещё не прочитано — перерисовать после монтирования.
  useEffect(() => rerender(), []);

  const current =
    value !== undefined && value !== null
      ? String(value)
      : (selRef.current?.value ??
        (defaultValue != null ? String(defaultValue) : (options.find((o) => !o.disabled)?.value ?? "")));
  const selected = options.find((o) => o.value === current) ?? options.find((o) => !o.disabled);
  const isPlaceholder = !selected || selected.disabled;

  const choose = (v: string) => {
    const el = selRef.current;
    if (!el || el.value === v) return;
    nativeValue.set!.call(el, v);
    el.dispatchEvent(new Event("change", { bubbles: true }));
    rerender();
  };

  // При открытии — фокус и прокрутка к выбранному пункту (как у нативного списка).
  useEffect(() => {
    if (!open) return;
    const id = requestAnimationFrame(() => {
      const item = contentRef.current?.querySelector<HTMLElement>('[data-state="checked"]');
      item?.scrollIntoView({ block: "nearest" });
      item?.focus();
    });
    return () => cancelAnimationFrame(id);
  }, [open]);

  // Radix открывает меню по pointerdown/клавишам; клик, пришедший через <label> (без pointerdown на кнопке), — тоже открывает.
  const pointerDown = useRef(false);

  const handleBlur = (e: FocusEvent<HTMLButtonElement>) => {
    if (!onBlur || open || !selRef.current) return;
    // RHF читает target.name/value: передаём blur от имени скрытого select
    onBlur({
      ...e,
      target: selRef.current,
      currentTarget: selRef.current,
    } as unknown as FocusEvent<HTMLSelectElement>);
  };

  return (
    <div className={cn("relative block w-full min-w-0 text-foreground", className)} data-select-wrap>
      <M.Root open={open} onOpenChange={setOpen}>
        <M.Trigger
          id={id}
          type="button"
          disabled={disabled}
          title={title ?? selected?.label}
          aria-label={ariaLabel}
          aria-labelledby={ariaLabelledby}
          aria-describedby={ariaDescribedby}
          aria-invalid={ariaInvalid}
          data-select-trigger
          onBlur={handleBlur}
          onPointerDown={() => {
            pointerDown.current = true;
          }}
          onClick={() => {
            if (!pointerDown.current) setOpen(true);
            pointerDown.current = false;
          }}
          className={cn(
            pillControl,
            "group/sel relative flex h-11 w-full min-w-0 cursor-pointer items-center py-0 pr-10 pl-4 text-left text-foreground",
            "data-[state=open]:bg-card data-[state=open]:shadow-[inset_0_0_0_1px_var(--primary),0_0_0_4px_color-mix(in_oklab,var(--ring)_22%,transparent)]",
          )}
        >
          {/* Все подписи в одной ячейке grid: ширина = самая длинная опция (как у нативного select), без прыжков */}
          {/* Распорки рисуются через content: attr() — не попадают ни в textContent, ни в доступное имя */}
          <span className="grid min-w-0 flex-1">
            {options.map((o) =>
              o === selected ? null : (
                <span
                  key={o.value}
                  aria-hidden
                  data-sizer={o.label}
                  className="invisible col-start-1 row-start-1 truncate leading-5 after:content-[attr(data-sizer)]"
                />
              ),
            )}
            <span
              className={cn(
                "col-start-1 row-start-1 truncate leading-5",
                isPlaceholder && "text-muted-foreground",
              )}
            >
              {selected?.label || " "}
            </span>
          </span>
          <ChevronDown
            aria-hidden
            data-select-arrow
            className="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-muted-foreground transition-transform duration-200 group-hover/sel:text-foreground group-data-[state=open]/sel:rotate-180 group-data-[state=open]/sel:text-primary"
          />
        </M.Trigger>
        <M.Portal>
          <M.Content
            ref={contentRef}
            align="start"
            sideOffset={6}
            collisionPadding={8}
            loop
            data-select-content
            className="pill-select-content z-[70] overflow-y-auto overscroll-contain rounded-2xl border border-border/60 bg-card p-1.5 text-foreground shadow-pop"
          >
            <M.RadioGroup value={selected?.value} onValueChange={choose}>
              {/* disabled-опции (плейсхолдер «Выберите…») показываются только в поле, в меню их не выбрать */}
              {options
                .filter((o) => !o.disabled)
                .map((o) => (
                  <M.RadioItem
                    key={o.value}
                    value={o.value}
                    textValue={o.label}
                    className="relative flex min-h-10 cursor-pointer items-center gap-2 rounded-xl py-2 pr-9 pl-3 text-sm break-words outline-none select-none transition-colors data-[highlighted]:bg-muted data-[state=checked]:bg-primary-soft data-[state=checked]:font-medium data-[state=checked]:text-primary max-md:min-h-11"
                  >
                    <span className="min-w-0 flex-1">{o.label || " "}</span>
                    <M.ItemIndicator className="absolute right-3 flex items-center">
                      <Check className="size-4" aria-hidden />
                    </M.ItemIndicator>
                  </M.RadioItem>
                ))}
            </M.RadioGroup>
          </M.Content>
        </M.Portal>
      </M.Root>
      {/* после кнопки: первый labelable-потомок обёртывающего <label> — кнопка, а не скрытый select */}
      <select
        ref={setRefs}
        value={value}
        defaultValue={defaultValue}
        disabled={disabled}
        tabIndex={-1}
        aria-hidden
        className="sr-only"
        {...rest}
      >
        {children}
      </select>
    </div>
  );
});
