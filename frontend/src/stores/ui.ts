import { create } from "zustand";

export type ThemeMode = "light" | "dark" | "system";
const THEME_KEY = "crm-theme";
const SIDEBAR_KEY = "crm-sidebar-collapsed";

function readTheme(): ThemeMode {
  try {
    const v = localStorage.getItem(THEME_KEY);
    if (v === "light" || v === "dark" || v === "system") return v;
  } catch {
    /* ignore */
  }
  return "system";
}

export function applyTheme(mode: ThemeMode) {
  const dark = mode === "dark" || (mode === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

interface UiState {
  theme: ThemeMode;
  sidebarCollapsed: boolean;
  mobileNavOpen: boolean;
  searchOpen: boolean;
  taskDialogOpen: boolean;
  setTaskDialog: (v: boolean) => void;
  setTheme: (m: ThemeMode) => void;
  toggleSidebar: () => void;
  setMobileNav: (v: boolean) => void;
  setSearchOpen: (v: boolean) => void;
}

export const useUiStore = create<UiState>((set, get) => ({
  theme: readTheme(),
  sidebarCollapsed: (() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === "1";
    } catch {
      return false;
    }
  })(),
  mobileNavOpen: false,
  searchOpen: false,
  taskDialogOpen: false,
  setTaskDialog: (taskDialogOpen) => set({ taskDialogOpen }),
  setTheme: (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* ignore */
    }
    applyTheme(theme);
    set({ theme });
  },
  toggleSidebar: () => {
    const v = !get().sidebarCollapsed;
    try {
      localStorage.setItem(SIDEBAR_KEY, v ? "1" : "0");
    } catch {
      /* ignore */
    }
    set({ sidebarCollapsed: v });
  },
  setMobileNav: (mobileNavOpen) => set({ mobileNavOpen }),
  setSearchOpen: (searchOpen) => set({ searchOpen }),
}));

/** Счётчик непрочитанных уведомлений (из GET /notifications/ и WS). */
export const useUnreadStore = create<{ count: number; set: (n: number) => void }>((set) => ({
  count: 0,
  set: (count) => set({ count }),
}));
