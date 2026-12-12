import { useCallback, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { departmentsApi, orgApi } from "@/api/endpoints";
import type { Me, PermissionCode } from "@/api/types";
import { useAuthStore } from "@/stores/auth";

export function useMe(): Me {
  const me = useAuthStore((s) => s.me);
  if (!me) throw new Error("useMe вызван вне авторизованной области");
  return me;
}

export function useCan(perm: PermissionCode): boolean {
  return useAuthStore((s) => !!s.me && s.me.permissions.includes(perm));
}

/**
 * Право хотя бы в одном филиале. Только для модулей с областью по филиалам (обучение, продажи, финансы,
 * справочник лиц): доступ к конкретной записи всё равно решает сервер.
 */
export function useCanAnywhere(perm: PermissionCode): boolean {
  return useAuthStore(
    (s) => !!s.me && (s.me.permissions.includes(perm) || !!s.me.scoped_permissions?.includes(perm)),
  );
}

export function useOrganization() {
  return useQuery({ queryKey: ["organization"], queryFn: orgApi.get, staleTime: 10 * 60_000 });
}

export function useDepartments() {
  return useQuery({ queryKey: ["departments"], queryFn: () => departmentsApi.list(), staleTime: 60_000 });
}

/** Отделы, доступные для фильтров/форм: только me.visible_department_ids. */
export function useVisibleDepartments() {
  const me = useAuthStore((s) => s.me);
  const q = useDepartments();
  const visible = new Set(me?.visible_department_ids ?? []);
  return { ...q, data: (q.data ?? []).filter((d) => visible.has(d.id)) };
}

/** Состояние страницы в URL search params (replace, без записи в историю). */
export function useUrlState<K extends string>(defaults: Record<K, string> = {} as Record<K, string>) {
  const [sp, setSp] = useSearchParams();
  const get = useCallback((k: K): string => sp.get(k) ?? defaults[k] ?? "", [sp, defaults]);
  const set = useCallback(
    (patch: Partial<Record<K | "page", string | undefined>>, resetPage = true) => {
      setSp(
        (prev) => {
          const next = new URLSearchParams(prev);
          for (const [k, v] of Object.entries(patch) as [string, string | undefined][]) {
            if (v === undefined || v === "" || v === defaults[k as K]) next.delete(k);
            else next.set(k, v);
          }
          if (resetPage && !("page" in patch)) next.delete("page");
          return next;
        },
        { replace: true },
      );
    },
    [setSp, defaults],
  );
  return { get, set, sp };
}

export function useDebouncedValue<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return v;
}

export function useDocumentTitle(title: string) {
  useEffect(() => {
    document.title = title ? `${title} · CRM` : "CRM";
  }, [title]);
}
