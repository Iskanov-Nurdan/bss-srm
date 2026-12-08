import type { WsEvent } from "@/api/types";

export interface WsClientOptions {
  /** Получить одноразовый тикет (POST /auth/ws-ticket/). Вызывается перед каждым подключением. */
  fetchTicket: () => Promise<string>;
  onEvent: (event: WsEvent) => void;
  /** Код 4409 — сессия отозвана. */
  onSessionRevoked: () => void;
  /** Код 4411 — права изменились: перезапросить /auth/me/ до переподключения. */
  onMeChanged: () => Promise<void> | void;
  /** После любого переподключения (не первого подключения). */
  onReconnected: () => void;
  /** Код 4403 — Origin не разрешён. */
  onForbidden?: () => void;
  url?: () => string;
  WebSocketImpl?: typeof WebSocket;
  pingMs?: number;
  minDelayMs?: number;
  maxDelayMs?: number;
  random?: () => number;
}

export function defaultWsUrl(ticket: string): string {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}/ws/notifications/?ticket=${encodeURIComponent(ticket)}`;
}

/** Одно соединение на вкладку: тикет, ping 25 с, backoff 1 -> 30 с с джиттером, обработка кодов закрытия. */
export class NotificationsSocket {
  private ws: WebSocket | null = null;
  private pingTimer: ReturnType<typeof setInterval> | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private attempt = 0;
  private stopped = true;
  private everConnected = false;
  private connecting = false;

  constructor(private readonly o: WsClientOptions) {}

  start() {
    if (!this.stopped) return;
    this.stopped = false;
    void this.connect();
  }

  stop() {
    this.stopped = true;
    if (this.retryTimer) clearTimeout(this.retryTimer);
    this.retryTimer = null;
    this.clearPing();
    const ws = this.ws;
    this.ws = null;
    if (ws) {
      ws.onclose = null;
      ws.close();
    }
  }

  private clearPing() {
    if (this.pingTimer) clearInterval(this.pingTimer);
    this.pingTimer = null;
  }

  private nextDelay(): number {
    const min = this.o.minDelayMs ?? 1000;
    const max = this.o.maxDelayMs ?? 30_000;
    const base = Math.min(max, min * 2 ** this.attempt);
    const rnd = (this.o.random ?? Math.random)();
    return Math.round(base * (0.75 + rnd * 0.5));
  }

  private scheduleReconnect(immediate = false) {
    if (this.stopped) return;
    if (this.retryTimer) clearTimeout(this.retryTimer);
    const delay = immediate ? 0 : this.nextDelay();
    this.attempt += 1;
    this.retryTimer = setTimeout(() => void this.connect(), delay);
  }

  private async connect() {
    if (this.stopped || this.connecting) return;
    this.connecting = true;
    try {
      let ticket: string;
      try {
        ticket = await this.o.fetchTicket();
      } catch {
        this.connecting = false;
        this.scheduleReconnect();
        return;
      }
      if (this.stopped) {
        this.connecting = false;
        return;
      }
      const Impl = this.o.WebSocketImpl ?? WebSocket;
      const ws = new Impl(this.o.url ? this.o.url() : defaultWsUrl(ticket));
      this.ws = ws;
      ws.onopen = () => {
        this.attempt = 0;
        this.connecting = false;
        const re = this.everConnected;
        this.everConnected = true;
        this.clearPing();
        this.pingTimer = setInterval(() => {
          if (ws.readyState === 1) ws.send(JSON.stringify({ type: "ping" }));
        }, this.o.pingMs ?? 25_000);
        if (re) this.o.onReconnected();
      };
      ws.onmessage = (ev: MessageEvent) => {
        try {
          const msg = JSON.parse(String(ev.data)) as WsEvent;
          if (msg && typeof msg.type === "string") this.o.onEvent(msg);
        } catch {
          /* игнорируем мусор */
        }
      };
      ws.onclose = (ev: CloseEvent) => {
        this.connecting = false;
        this.clearPing();
        if (this.ws === ws) this.ws = null;
        void this.handleClose(ev.code);
      };
      ws.onerror = () => {
        /* закрытие обработает onclose */
      };
    } catch {
      this.connecting = false;
      this.scheduleReconnect();
    }
  }

  private async handleClose(code: number) {
    if (this.stopped) return;
    switch (code) {
      case 4403:
        this.stopped = true;
        console.error("WebSocket: Origin не разрешён (4403)");
        this.o.onForbidden?.();
        return;
      case 4409:
        this.stopped = true;
        this.o.onSessionRevoked();
        return;
      case 4411:
        try {
          await this.o.onMeChanged();
        } catch {
          /* всё равно переподключаемся */
        }
        this.scheduleReconnect(true);
        return;
      case 4401:
      case 4408:
      default:
        this.scheduleReconnect(code === 4401 || code === 4408);
    }
  }
}
