import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NotificationsSocket } from "@/lib/ws";

class FakeWS {
  static instances: FakeWS[] = [];
  readyState = 1;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onclose: ((e: { code: number }) => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(public url: string) {
    FakeWS.instances.push(this);
  }
  send(d: string) {
    this.sent.push(d);
  }
  close() {}
}

function setup(over: Partial<ConstructorParameters<typeof NotificationsSocket>[0]> = {}) {
  let n = 0;
  const opts = {
    fetchTicket: vi.fn(async () => `ticket-${++n}`),
    onEvent: vi.fn(),
    onSessionRevoked: vi.fn(),
    onMeChanged: vi.fn(async () => {}),
    onReconnected: vi.fn(),
    url: () => `ws://x/ws/notifications/?ticket=t`,
    WebSocketImpl: FakeWS as unknown as typeof WebSocket,
    random: () => 0.5,
    ...over,
  };
  return { opts, socket: new NotificationsSocket(opts) };
}
const flush = async () => {
  await vi.advanceTimersByTimeAsync(0);
};

beforeEach(() => {
  vi.useFakeTimers();
  FakeWS.instances = [];
});
afterEach(() => vi.useRealTimers());

describe("NotificationsSocket", () => {
  it("получает тикет, подключается и шлёт ping каждые 25 с", async () => {
    const { opts, socket } = setup();
    socket.start();
    await flush();
    expect(opts.fetchTicket).toHaveBeenCalledTimes(1);
    const ws = FakeWS.instances[0];
    ws.onopen?.();
    await vi.advanceTimersByTimeAsync(25_000);
    expect(ws.sent).toEqual([JSON.stringify({ type: "ping" })]);
    await vi.advanceTimersByTimeAsync(25_000);
    expect(ws.sent).toHaveLength(2);
    socket.stop();
  });

  it("передаёт события и игнорирует мусор", async () => {
    const { opts, socket } = setup();
    socket.start();
    await flush();
    const ws = FakeWS.instances[0];
    ws.onopen?.();
    ws.onmessage?.({ data: JSON.stringify({ type: "unread_count", ts: "x", data: { count: 3 } }) });
    ws.onmessage?.({ data: "not json" });
    expect(opts.onEvent).toHaveBeenCalledTimes(1);
    socket.stop();
  });

  it("4401: новый тикет и переподключение; после переподключения вызывается onReconnected", async () => {
    const { opts, socket } = setup();
    socket.start();
    await flush();
    FakeWS.instances[0].onopen?.();
    expect(opts.onReconnected).not.toHaveBeenCalled(); // первое подключение — не переподключение
    FakeWS.instances[0].onclose?.({ code: 4401 });
    await vi.advanceTimersByTimeAsync(10);
    expect(opts.fetchTicket).toHaveBeenCalledTimes(2);
    expect(FakeWS.instances).toHaveLength(2);
    FakeWS.instances[1].onopen?.();
    expect(opts.onReconnected).toHaveBeenCalledTimes(1);
    socket.stop();
  });

  it("4409: разлогин и без переподключения", async () => {
    const { opts, socket } = setup();
    socket.start();
    await flush();
    FakeWS.instances[0].onopen?.();
    FakeWS.instances[0].onclose?.({ code: 4409 });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(opts.onSessionRevoked).toHaveBeenCalledTimes(1);
    expect(FakeWS.instances).toHaveLength(1);
  });

  it("4403: не переподключается", async () => {
    const { socket } = setup();
    const err = vi.spyOn(console, "error").mockImplementation(() => {});
    socket.start();
    await flush();
    FakeWS.instances[0].onclose?.({ code: 4403 });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeWS.instances).toHaveLength(1);
    err.mockRestore();
  });

  it("4411: перезапрашивает /auth/me/ и переподключается с новым тикетом", async () => {
    const { opts, socket } = setup();
    socket.start();
    await flush();
    FakeWS.instances[0].onopen?.();
    FakeWS.instances[0].onclose?.({ code: 4411 });
    await vi.advanceTimersByTimeAsync(10);
    expect(opts.onMeChanged).toHaveBeenCalledTimes(1);
    expect(opts.fetchTicket).toHaveBeenCalledTimes(2);
    expect(FakeWS.instances).toHaveLength(2);
    socket.stop();
  });

  it("обрыв сети: backoff растёт 1 -> 2 -> 4 с (с джиттером) и ограничен 30 с", async () => {
    const { opts, socket } = setup({ random: () => 0.5 }); // множитель 1.0
    socket.start();
    await flush();
    FakeWS.instances[0].onclose?.({ code: 1006 });
    await vi.advanceTimersByTimeAsync(999);
    expect(FakeWS.instances).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(2);
    expect(FakeWS.instances).toHaveLength(2);
    FakeWS.instances[1].onclose?.({ code: 1006 });
    await vi.advanceTimersByTimeAsync(1999);
    expect(FakeWS.instances).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(2);
    expect(FakeWS.instances).toHaveLength(3);
    expect(opts.fetchTicket).toHaveBeenCalledTimes(3);
    socket.stop();
  });
});
