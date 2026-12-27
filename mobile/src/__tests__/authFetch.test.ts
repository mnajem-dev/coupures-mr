import { afterEach, beforeEach, describe, expect, jest, test } from "@jest/globals";
import { httpAccountApi as api } from "@/src/api/account/http";
import { endSession, sessionExpiredStore, sessionStore, startSession } from "@/src/session";
import { deferred, fakeServer, refusal, reply, sessionA, sessionB, settle, user, type Call } from "./helpers";

jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => {}),
  deleteItemAsync: jest.fn(async () => {}),
}));

const REFRESH = "/auth/refresh/";
const ME = "/auth/me/";

/** Serveur où seul `access-2` est valable ; `onRefresh` répond à la route 3. */
const expiredServer = (onRefresh: () => Response | Promise<Response>) =>
  fakeServer((call: Call) => {
    if (call.path === REFRESH) return onRefresh();
    return call.bearer === "access-2" ? reply(200, user) : refusal(401, "token_expired");
  });

beforeEach(() => startSession(sessionA));
afterEach(() => {
  jest.useRealTimers();
});

test("un jeton valable ne déclenche aucun rafraîchissement", async () => {
  const server = fakeServer(() => reply(200, user));
  await expect(api.getProfile()).resolves.toEqual(user);
  expect(server.calls).toMatchObject([{ path: ME, method: "GET", bearer: "access-1" }]);
});

test("401 : rafraîchit, garde le jeton, puis rejoue la même requête", async () => {
  const server = expiredServer(() => reply(200, { access: "access-2" }));
  await api.updateProfile({ full_name: "Aicha", language: "fr" });
  const body = { full_name: "Aicha", language: "fr" };
  expect(server.calls).toMatchObject([
    { path: ME, method: "PATCH", bearer: "access-1", body },
    { path: REFRESH, method: "POST", bearer: undefined, body: { refresh: "refresh-A" } },
    { path: ME, method: "PATCH", bearer: "access-2", body },
  ]);
  expect(sessionStore.get()).toEqual({ ...sessionA, access: "access-2" });
});

test("cinq 401 simultanés : un seul rafraîchissement", async () => {
  const server = expiredServer(async () => {
    await settle();
    return reply(200, { access: "access-2" });
  });
  await Promise.all(Array.from({ length: 5 }, () => api.getProfile()));
  expect(server.count(REFRESH)).toBe(1);
  expect(server.count(ME)).toBe(10);
});

test("un 401 tardif réutilise le jeton déjà renouvelé", async () => {
  const late = deferred<Response>();
  let first = true;
  const server = fakeServer((call) => {
    if (call.path === REFRESH) return reply(200, { access: "access-2" });
    if (call.bearer === "access-2") return reply(200, user);
    if (!first) return refusal(401, "token_expired");
    first = false;
    return late.promise;
  });
  const slow = api.getProfile();
  await api.getProfile();
  late.resolve(refusal(401, "token_expired"));
  await expect(slow).resolves.toEqual(user);
  expect(server.count(REFRESH)).toBe(1);
});

test("un second 401 arrête tout : pas de boucle", async () => {
  const server = fakeServer((call) =>
    call.path === REFRESH ? reply(200, { access: "access-2" }) : refusal(401, "token_expired"),
  );
  await expect(api.getProfile()).rejects.toMatchObject({ code: "token_expired" });
  expect(server.calls).toHaveLength(3);
});

describe("échec du rafraîchissement", () => {
  test.each([[401, "token_expired"], [401, "not_authenticated"]])(
    "refus définitif %i %s : session effacée",
    async (status, code) => {
      const server = expiredServer(() => refusal(status, code));
      await expect(api.getProfile()).rejects.toMatchObject({ code: "token_expired" });
      expect(sessionStore.get()).toBeNull();
      expect(sessionExpiredStore.get()).toBe(true);
      expect(server.count(ME)).toBe(1);
    },
  );

  test.each<[string, () => Response, string]>([
    ["400 validation_error", () => refusal(400, "validation_error"), "validation_error"],
    ["compte bloqué", () => refusal(403, "account_blocked"), "account_blocked"],
    ["panne du serveur", () => reply(500, null), "unknown"],
    ["400 qui ne vient pas de l'API (DisallowedHost)", () => reply(400, null), "unknown"],
    ["réponse 200 sans jeton", () => reply(200, {}), "unknown"],
    ["réseau coupé", () => { throw new TypeError("Network request failed"); }, "network"],
  ])("%s : session conservée", async (_, onRefresh, code) => {
    const server = expiredServer(onRefresh);
    await expect(api.getProfile()).rejects.toMatchObject({ code });
    expect(sessionStore.get()).toEqual(sessionA);
    expect(sessionExpiredStore.get()).toBe(false);
    expect(server.count(ME)).toBe(1);
  });

  test("après une panne, la requête suivante peut rafraîchir de nouveau", async () => {
    let down = true;
    expiredServer(() => (down ? reply(500, null) : reply(200, { access: "access-2" })));
    await expect(api.getProfile()).rejects.toBeDefined();
    down = false;
    await expect(api.getProfile()).resolves.toEqual(user);
  });

  test("un rafraîchissement sans réponse est abandonné", async () => {
    jest.useFakeTimers();
    fakeServer((call) =>
      call.path === REFRESH
        ? new Promise<Response>((_, reject) => call.signal!.addEventListener("abort", () => reject(new Error("abort"))))
        : refusal(401, "token_expired"),
    );
    const outcome = expect(api.getProfile()).rejects.toMatchObject({ code: "network" });
    await jest.advanceTimersByTimeAsync(15_000);
    await outcome;
    expect(sessionStore.get()).toEqual(sessionA);
  });
});

test("compte bloqué sur une route : ni rafraîchissement, ni déconnexion", async () => {
  const server = fakeServer(() => refusal(403, "account_blocked"));
  await expect(api.getProfile()).rejects.toMatchObject({ code: "account_blocked" });
  expect(server.count(REFRESH)).toBe(0);
  expect(sessionStore.get()).toEqual(sessionA);
  expect(sessionExpiredStore.get()).toBe(false);
});

describe("session remplacée pendant le rafraîchissement", () => {
  test.each<[string, () => Response]>([
    ["accepté", () => reply(200, { access: "access-2" })],
    ["refusé", () => refusal(401, "token_expired")],
  ])("%s après une déconnexion : rien ne revient", async (_, answer) => {
    const refresh = deferred<Response>();
    const server = expiredServer(() => refresh.promise);
    const request = expect(api.getProfile()).rejects.toBeDefined();
    await settle();
    endSession();
    refresh.resolve(answer());
    await request;
    expect(sessionStore.get()).toBeNull();
    expect(sessionExpiredStore.get()).toBe(false);
    expect(server.count(ME)).toBe(1);
  });

  test.each<[string, () => Response]>([
    ["accepté", () => reply(200, { access: "access-2" })],
    ["refusé", () => refusal(401, "token_expired")],
  ])("%s après un changement de compte : le nouveau compte est intact", async (_, answer) => {
    const refresh = deferred<Response>();
    const server = expiredServer(() => refresh.promise);
    const request = expect(api.getProfile()).rejects.toBeDefined();
    await settle();
    startSession(sessionB);
    refresh.resolve(answer());
    await request;
    expect(sessionStore.get()).toEqual(sessionB);
    expect(server.count(ME)).toBe(1);
  });
});

test("un mauvais mot de passe ne touche ni la session ni le rafraîchissement", async () => {
  endSession();
  const server = fakeServer(() => refusal(401, "not_authenticated"));
  await expect(api.login({ phone: "+22236000000", password: "faux" })).rejects.toMatchObject({ code: "not_authenticated" });
  expect(server.calls).toHaveLength(1);
  expect(sessionExpiredStore.get()).toBe(false);
});
