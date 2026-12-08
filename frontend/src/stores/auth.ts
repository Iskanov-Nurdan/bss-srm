import { create } from "zustand";
import type { Me } from "@/api/types";

export type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthState {
  /** Access-токен хранится только в памяти (без persist). */
  access: string | null;
  accessExpiresAt: string | null;
  me: Me | null;
  status: AuthStatus;
  setAccess: (access: string, expiresAt: string | null) => void;
  setMe: (me: Me) => void;
  setSession: (access: string, expiresAt: string | null, me: Me) => void;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  access: null,
  accessExpiresAt: null,
  me: null,
  status: "loading",
  setAccess: (access, accessExpiresAt) => set({ access, accessExpiresAt }),
  setMe: (me) => set({ me, status: "authenticated" }),
  setSession: (access, accessExpiresAt, me) => set({ access, accessExpiresAt, me, status: "authenticated" }),
  clear: () => set({ access: null, accessExpiresAt: null, me: null, status: "anonymous" }),
}));

export function hasPermission(me: Me | null | undefined, perm: string): boolean {
  return !!me && (me.permissions as string[]).includes(perm);
}
