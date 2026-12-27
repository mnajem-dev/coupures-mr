import { beforeEach, describe, expect, jest, test } from "@jest/globals";
import { sessionA, sessionB, settle, user } from "./helpers";

const mockDisk = new Map<string, string>();
const mockSecureStore = {
  getItemAsync: jest.fn(async (key: string) => mockDisk.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => void mockDisk.set(key, value)),
  deleteItemAsync: jest.fn(async (key: string) => void mockDisk.delete(key)),
};
jest.mock("expo-secure-store", () => mockSecureStore);

const KEY = "coupures.session";
const stored = () => JSON.parse(mockDisk.get(KEY) ?? "null");

/** Recharge les modules : équivaut à fermer puis rouvrir l'application. */
function openApp(mocks = "false") {
  process.env.EXPO_PUBLIC_USE_MOCKS = mocks;
  jest.resetModules();
  return {
    ...(require("@/src/session") as typeof import("@/src/session")),
    languageStore: (require("@/src/i18n") as typeof import("@/src/i18n")).languageStore,
  };
}

beforeEach(() => {
  mockDisk.clear();
  jest.clearAllMocks();
});

describe("restauration", () => {
  test("la session et la langue reviennent après un redémarrage", async () => {
    openApp().startSession(sessionA);
    await settle();
    const app = openApp();
    expect(app.sessionStore.get()).toBeNull();
    expect(app.sessionReadyStore.get()).toBe(false);
    await app.restoreSession();
    expect(app.sessionStore.get()).toEqual(sessionA);
    expect(app.languageStore.get()).toBe("ar");
    expect(app.sessionReadyStore.get()).toBe(true);
  });

  test("n'est pas prête avant la fin de la lecture", async () => {
    let finish!: (value: string | null) => void;
    mockSecureStore.getItemAsync.mockReturnValueOnce(new Promise((resolve) => (finish = resolve)));
    const app = openApp();
    const restoring = app.restoreSession();
    await settle();
    expect(app.sessionReadyStore.get()).toBe(false);
    finish(null);
    await restoring;
    expect(app.sessionReadyStore.get()).toBe(true);
  });

  test.each([["absente", undefined], ["illisible", "{oups"], ["incomplète", '{"user":{"id":1}}'], ["vide", "null"]])(
    "une session %s ouvre l'app sans session",
    async (_, raw) => {
      if (raw) mockDisk.set(KEY, raw);
      const app = openApp();
      await app.restoreSession();
      expect(app.sessionStore.get()).toBeNull();
      expect(app.sessionReadyStore.get()).toBe(true);
    },
  );

  test("un stockage en panne ne bloque pas l'ouverture", async () => {
    mockSecureStore.getItemAsync.mockRejectedValueOnce(new Error("keystore"));
    const app = openApp();
    await app.restoreSession();
    expect(app.sessionReadyStore.get()).toBe(true);
  });
});

describe("écriture", () => {
  test("la déconnexion efface la session, sans parler d'expiration", async () => {
    const app = openApp();
    app.startSession(sessionA);
    app.endSession();
    await settle();
    expect(mockDisk.size).toBe(0);
    expect(app.sessionExpiredStore.get()).toBe(false);
  });

  test("l'expiration efface la session et le signale", async () => {
    const app = openApp();
    app.startSession(sessionA);
    app.expireSession();
    await settle();
    expect(mockDisk.size).toBe(0);
    expect(app.sessionExpiredStore.get()).toBe(true);
  });

  test("le dernier état gagne, même si une écriture précédente est lente", async () => {
    mockSecureStore.setItemAsync.mockImplementationOnce(async (key, value) => {
      await settle();
      mockDisk.set(key, value);
    });
    const app = openApp();
    app.startSession(sessionA);
    app.endSession();
    app.startSession(sessionB);
    for (let i = 0; i < 4; i++) await settle();
    expect(stored()).toEqual(sessionB);
  });

  test("si l'écriture échoue, l'ancienne session ne revient pas", async () => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    mockSecureStore.setItemAsync.mockRejectedValueOnce(new Error("plein"));
    app.startSession(sessionB);
    await settle();
    expect(app.sessionStore.get()).toEqual(sessionB);
    expect(stored()).toBeNull();
  });

  test("si l'effacement échoue, la session ne revient pas", async () => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    mockSecureStore.deleteItemAsync.mockRejectedValueOnce(new Error("keystore"));
    app.endSession();
    await settle();
    expect(stored()).toBeNull();
  });

  test("updateSession garde le reste de la session", async () => {
    const app = openApp();
    app.startSession(sessionA);
    app.updateSession({ access: "access-2" });
    app.updateSession({ user: { ...user, full_name: "Aicha" } });
    await settle();
    expect(stored()).toEqual({ user: { ...user, full_name: "Aicha" }, access: "access-2", refresh: "refresh-A" });
  });
});

describe("échec d'écriture", () => {
  const failNextWrite = () => mockSecureStore.setItemAsync.mockRejectedValueOnce(new Error("keystore"));
  const reopened = async () => {
    const app = openApp();
    await app.restoreSession();
    return app.sessionStore.get();
  };

  test("nouveau jeton d'accès, même refresh : la session enregistrée est gardée", async () => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    failNextWrite();
    app.updateSession({ access: "access-2" });
    await settle();
    expect(app.sessionStore.get()?.access).toBe("access-2");
    expect(mockSecureStore.deleteItemAsync).not.toHaveBeenCalled();
    expect(await reopened()).toEqual(sessionA);
  });

  test("même chose pour une session restaurée au démarrage", async () => {
    mockDisk.set(KEY, JSON.stringify(sessionA));
    const app = openApp();
    await app.restoreSession();
    failNextWrite();
    app.updateSession({ access: "access-2" });
    await settle();
    expect(await reopened()).toEqual(sessionA);
  });

  test("l'écriture suivante enregistre le dernier jeton", async () => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    failNextWrite();
    app.updateSession({ access: "access-2" });
    app.updateSession({ access: "access-3" });
    await settle();
    expect(await reopened()).toEqual({ ...sessionA, access: "access-3" });
  });

  test.each([
    ["autre compte", sessionB],
    ["autre compte, même refresh", { ...sessionB, refresh: sessionA.refresh }],
    ["même compte, nouvelle connexion", { ...sessionA, refresh: "refresh-A2" }],
  ])("%s : l'ancienne session est effacée", async (_, next) => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    failNextWrite();
    app.startSession(next);
    await settle();
    expect(app.sessionStore.get()).toEqual(next);
    expect(await reopened()).toBeNull();
  });

  test("une déconnexion après l'échec efface bien la session", async () => {
    const app = openApp();
    app.startSession(sessionA);
    await settle();
    failNextWrite();
    app.updateSession({ access: "access-2" });
    app.endSession();
    await settle();
    expect(await reopened()).toBeNull();
  });

  test("déconnexion puis échec à la connexion suivante : rien ne revient", async () => {
    const app = openApp();
    app.startSession(sessionA);
    app.endSession();
    await settle();
    failNextWrite();
    app.startSession(sessionB);
    await settle();
    expect(await reopened()).toBeNull();
  });
});

test("le mode mock ne lit et n'écrit rien sur le téléphone", async () => {
  mockDisk.set(KEY, JSON.stringify(sessionB));
  const app = openApp("true");
  await app.restoreSession();
  expect(app.sessionReadyStore.get()).toBe(true);
  expect(app.sessionStore.get()).toBeNull();
  app.startSession(sessionA);
  app.endSession();
  await settle();
  expect(stored()).toEqual(sessionB);
});
