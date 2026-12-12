import axios from "axios";
import { API_URL } from "./client";
import { toApiError } from "./errors";
import type { ISODateTime, UUID } from "./types";

export interface KioskQr {
  checkpoint: { id: UUID; name: string };
  path: string;
  expires_in: number;
  server_time: ISODateTime;
}

const STORAGE_KEY = "crm-kiosk-key";

/** Ссылка подключения. Ключ во фрагменте: он не уходит на сервер и не попадает в логи nginx. */
export function kioskLink(key: string): string {
  return `${window.location.origin}/kiosk#${key}`;
}

/**
 * Ключ экрана: из ссылки подключения либо сохранённый на устройстве раньше.
 * Это ключ одного экрана, а не access-токен пользователя, поэтому он хранится в localStorage
 * и переживает перезагрузку планшета.
 */
export function readKioskKey(): string | null {
  const fromLink = window.location.hash.slice(1);
  try {
    if (fromLink) {
      localStorage.setItem(STORAGE_KEY, fromLink);
      window.history.replaceState(window.history.state, "", window.location.pathname);
      return fromLink;
    }
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return fromLink || null;
  }
}

/** Отдельный запрос мимо общего клиента: без cookie и без токена пользователя. */
export async function fetchKioskQr(key: string): Promise<KioskQr> {
  try {
    const res = await axios.get<KioskQr>(`${API_URL}/kiosk/qr/`, {
      headers: { Authorization: `Kiosk ${key}` },
      timeout: 15_000,
    });
    return res.data;
  } catch (e) {
    if (!axios.isAxiosError(e)) throw e;
    throw toApiError(e.response?.status ?? 0, e.response?.data);
  }
}
