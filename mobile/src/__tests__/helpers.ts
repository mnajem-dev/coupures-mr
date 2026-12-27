import { jest } from "@jest/globals";
import type { Session, User } from "@/src/api/account/types";

export const user: User = {
  id: 12,
  phone: "+22236000000",
  full_name: "Aicha Mint Ahmed",
  role: "citizen",
  operator: null,
  language: "ar",
  reliability: 1,
  is_blocked: false,
  created_at: "2026-12-24T09:12:00Z",
};

export const sessionA: Session = { user, access: "access-1", refresh: "refresh-A" };
export const sessionB: Session = { user: { ...user, id: 13 }, access: "access-B", refresh: "refresh-B" };

export const reply = (status: number, body: unknown = {}) =>
  ({ ok: status < 400, status, json: async () => body }) as Response;
export const refusal = (status: number, code: string) => reply(status, { error: { code, message: "", fields: {} } });

export type Call = { path: string; method: string; bearer?: string; body?: any; signal?: AbortSignal };

/** Faux serveur : note chaque appel et répond avec `handler`. */
export function fakeServer(handler: (call: Call) => Response | Promise<Response>) {
  const calls: Call[] = [];
  globalThis.fetch = jest.fn(async (url: any, init: any) => {
    const call: Call = {
      path: String(url).replace(/^.*\/api\/v1/, ""),
      method: init.method,
      bearer: init.headers.Authorization?.replace("Bearer ", ""),
      body: init.body && JSON.parse(init.body),
      signal: init.signal,
    };
    calls.push(call);
    return handler(call);
  }) as typeof fetch;
  return { calls, count: (path: string) => calls.filter((call) => call.path === path).length };
}

export function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => (resolve = done));
  return { promise, resolve };
}

/** Laisse finir les écritures et les promesses en cours. */
export const settle = () => new Promise<void>((resolve) => setImmediate(resolve));
