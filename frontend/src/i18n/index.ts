import { ru } from "./ru";

export type MessageKey = keyof typeof ru;

/** Хелпер локализации. Подстановки вида {name}. Неизвестный ключ возвращается как есть. */
export function t(key: string, params?: Record<string, string | number>): string {
  const msg = (ru as Record<string, string>)[key] ?? key;
  if (!params) return msg;
  return msg.replace(/\{(\w+)\}/g, (_, k: string) => (k in params ? String(params[k]) : `{${k}}`));
}
