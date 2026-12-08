import { useCallback, useRef } from "react";

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/**
 * Ключ создаётся при открытии формы, переиспользуется при повторе
 * (сетевая ошибка, 5xx, 400 — сервер хранит только 2xx) и обновляется после успеха.
 */
export function useIdempotencyKey() {
  const ref = useRef<string>(newIdempotencyKey());
  const rotate = useCallback(() => {
    ref.current = newIdempotencyKey();
  }, []);
  const get = useCallback(() => ref.current, []);
  return { get, rotate };
}
