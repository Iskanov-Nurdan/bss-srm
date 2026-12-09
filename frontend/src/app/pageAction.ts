import { useEffect, useRef } from "react";
import type { LucideIcon } from "lucide-react";
import { create } from "zustand";

/** Основное действие страницы (на мобильном — FAB). */
export interface PageAction {
  icon: LucideIcon;
  label: string;
  onClick: () => void;
}

interface PageActionState {
  /** undefined — страница ничего не регистрировала (FAB берёт действие по умолчанию); null — действия нет. */
  action: PageAction | null | undefined;
  set: (a: PageAction | null) => void;
  clear: () => void;
}

export const usePageActionStore = create<PageActionState>((set) => ({
  action: undefined,
  set: (action) => set({ action }),
  clear: () => set({ action: undefined }),
}));

/**
 * Регистрирует основное действие страницы для FAB в AppShell.
 * `null` — на странице осознанно нет действия (FAB скрыт). При уходе со страницы регистрация снимается.
 * onClick можно менять между рендерами без перерегистрации.
 */
export function usePageAction(action: PageAction | null) {
  const ref = useRef(action);
  ref.current = action;
  const label = action?.label;
  const icon = action?.icon;
  useEffect(() => {
    const { set, clear } = usePageActionStore.getState();
    set(label && icon ? { icon, label, onClick: () => ref.current?.onClick() } : null);
    return clear;
  }, [label, icon]);
}
