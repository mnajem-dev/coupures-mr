import AsyncStorage from "@react-native-async-storage/async-storage";
import { beforeEach, describe, expect, jest, test } from "@jest/globals";
import { reportApi } from "@/src/api/client";
import { sessionStore, startSession } from "@/src/session";
import { fakeServer, refusal, reply, sessionA, sessionB } from "./helpers";

jest.mock("@react-native-async-storage/async-storage", () =>
  require("@react-native-async-storage/async-storage/jest/async-storage-mock"),
);
jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => {}),
  deleteItemAsync: jest.fn(async () => {}),
}));

const KEY = "@coupures/report-queue";
const input = (client_id: string) =>
  ({ client_id, type: "power", neighborhood_id: 1, reported_at: "2026-12-26T10:00:00Z" }) as const;
const queued = (client_id: string, user_id: number | null) => ({ input: input(client_id), language: "fr", user_id });
const base64url = (text: string) => btoa(text).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const jwt = (payload: object) => `e30.${base64url(JSON.stringify(payload))}.signature`;
const legacy = (client_id: string, accessToken: string) => ({ input: input(client_id), language: "fr", accessToken });
const save = (queue: object[]) => AsyncStorage.setItem(KEY, JSON.stringify(queue));
const queue = async () => JSON.parse((await AsyncStorage.getItem(KEY)) ?? "[]");
const created = { report: { id: 1 }, incident: null };
const offline = () => {
  throw new TypeError("Network request failed");
};

beforeEach(async () => {
  await AsyncStorage.clear();
  startSession(sessionA);
});

test("hors ligne : la file garde l'auteur, aucun jeton", async () => {
  fakeServer(offline);
  await expect(reportApi.create(input("a"), { language: "fr" })).resolves.toMatchObject({ queued: true });
  expect(await queue()).toEqual([queued("a", 12)]);
  expect(await AsyncStorage.getItem(KEY)).not.toMatch(/access|refresh/i);
});

test("jeton expiré : la file et le nouveau signalement partent après un seul rafraîchissement", async () => {
  await save([queued("ancien", 12)]);
  const server = fakeServer((call) => {
    if (call.path === "/auth/refresh/") return reply(200, { access: "access-2" });
    return call.bearer === "access-2" ? reply(201, created) : refusal(401, "token_expired");
  });
  await expect(reportApi.create(input("nouveau"), { language: "fr" })).resolves.toEqual(created);
  expect(server.calls.filter((call) => call.bearer === "access-2").map((call) => call.body.client_id)).toEqual(["ancien", "nouveau"]);
  expect(server.count("/auth/refresh/")).toBe(1);
  expect(await queue()).toEqual([]);
});

test.each<[string, () => Response]>([
  ["refusé", () => refusal(401, "token_expired")],
  ["en panne", () => reply(500, null)],
  ["compte bloqué", () => refusal(403, "account_blocked")],
])("rafraîchissement %s : la file n'est pas perdue", async (_, answer) => {
  await save([queued("a", 12), queued("b", 12)]);
  fakeServer((call) => (call.path === "/auth/refresh/" ? answer() : refusal(401, "token_expired")));
  await expect(reportApi.create(input("c"), { language: "fr" })).rejects.toBeDefined();
  expect(await queue()).toEqual([queued("a", 12), queued("b", 12)]);
});

test("le signalement d'un autre compte attend son auteur", async () => {
  await save([queued("de-A", 12)]);
  startSession(sessionB);
  const server = fakeServer(() => reply(201, created));
  await reportApi.create(input("de-B"), { language: "fr" });
  expect(server.calls.map((call) => call.body.client_id)).toEqual(["de-B"]);
  expect(await queue()).toEqual([queued("de-A", 12)]);
});

test("sans session, rien n'est envoyé", async () => {
  sessionStore.set(null);
  const server = fakeServer(() => reply(201, created));
  await expect(reportApi.create(input("a"), { language: "fr" })).rejects.toMatchObject({ code: "not_authenticated" });
  expect(server.calls).toHaveLength(0);
});

describe("ancien format", () => {
  test("les jetons disparaissent, tous les signalements restent", async () => {
    await save([legacy("a", jwt({ user_id: 12 })), legacy("b", jwt({ user_id: "13" })), legacy("c", "illisible"), queued("d", 12)]);
    await reportApi.removeStoredTokens();
    expect(await queue()).toEqual([queued("a", 12), queued("b", 13), queued("c", null), queued("d", 12)]);
    expect(await AsyncStorage.getItem(KEY)).not.toContain("accessToken");
  });

  test("un signalement sans auteur connu n'est ni envoyé ni supprimé", async () => {
    await save([legacy("inconnu", "illisible")]);
    const server = fakeServer(() => reply(201, created));
    await reportApi.create(input("a"), { language: "fr" });
    expect(server.calls.map((call) => call.body.client_id)).toEqual(["a"]);
    expect(await queue()).toEqual([queued("inconnu", null)]);
  });

  test("une file absente ou déjà au nouveau format n'est pas réécrite", async () => {
    await reportApi.removeStoredTokens();
    expect(await AsyncStorage.getItem(KEY)).toBeNull();
  });
});
