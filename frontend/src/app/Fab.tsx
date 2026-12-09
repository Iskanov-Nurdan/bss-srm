import { Plus } from "lucide-react";
import { useCan } from "@/lib/hooks";
import { useUiStore } from "@/stores/ui";
import { t } from "@/i18n";
import { usePageActionStore, type PageAction } from "./pageAction";

/** Действие для FAB: зарегистрированное страницей, иначе «Новая задача» (если есть право). */
export function useFabAction(): PageAction | null {
  const page = usePageActionStore((s) => s.action);
  const canCreate = useCan("tasks.create");
  const setTaskDialog = useUiStore((s) => s.setTaskDialog);
  if (page !== undefined) return page;
  return canCreate ? { icon: Plus, label: t("task.create"), onClick: () => setTaskDialog(true) } : null;
}

/** Плавающая кнопка основного действия (< 768px). Подключается только в AppShell. */
export function Fab({ action }: { action: PageAction | null }) {
  if (!action) return null;
  const Icon = action.icon;
  return (
    <button
      key={action.label}
      type="button"
      onClick={action.onClick}
      aria-label={action.label}
      title={action.label}
      className="fab-in fixed right-4 z-40 flex size-14 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-[0_14px_28px_-10px_var(--primary)] transition active:scale-95 md:hidden"
      style={{ bottom: "calc(var(--bottom-nav-h) + env(safe-area-inset-bottom) + 1rem)" }}
    >
      <Icon className="size-6" aria-hidden />
    </button>
  );
}
