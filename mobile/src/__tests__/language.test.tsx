import { beforeEach, describe, expect, jest, test } from "@jest/globals";
import type { TestInstance } from "test-renderer";
import type { Session } from "@/src/api/account/types";
import type { AppLanguage } from "@/src/api/types";
import { ar } from "@/src/i18n/ar";
import { fr } from "@/src/i18n/fr";
import { deferred, fakeServer, refusal, reply, sessionA, sessionB, settle, user } from "./helpers";

// Démarrage réel de l'app. Simulés : routeur, réseau, stockage, police, sens natif et rechargement.

// Sans cache, le premier test compile toute l'app : les 5 s par défaut peuvent ne pas suffire.
jest.setTimeout(60_000);

const mockDisk = new Map<string, string>();
const mockStorage = {
  getItem: jest.fn(async (key: string) => mockDisk.get(key) ?? null),
  setItem: jest.fn(async (key: string, value: string) => void mockDisk.set(key, value)),
  removeItem: jest.fn(async (key: string) => void mockDisk.delete(key)),
};
const mockSecure = new Map<string, string>();
const mockReload = jest.fn<() => Promise<void>>();
/** Sens reçu par la navigation (en-tête) et par les écrans, à chaque affichage. */
const mockShown: { header: string; screen: string }[] = [];
/** Écran affiché par le faux routeur. */
const mockRoute = { screen: "report" as "report" | "profile" };

jest.mock("@react-native-async-storage/async-storage", () => ({ __esModule: true, default: mockStorage }));
jest.mock("expo-secure-store", () => ({
  getItemAsync: async (key: string) => mockSecure.get(key) ?? null,
  setItemAsync: async (key: string, value: string) => void mockSecure.set(key, value),
  deleteItemAsync: async (key: string) => void mockSecure.delete(key),
}));
jest.mock("expo", () => ({ reloadAppAsync: () => mockReload(), uuid: { v4: () => "id" } }));
jest.mock("@expo-google-fonts/ibm-plex-sans-arabic/useFonts", () => ({ useFonts: () => [true] }));
jest.mock("expo-router", () => {
  const { createContext, createElement, useContext } = require("react") as typeof import("react");
  const Direction = createContext("absent");
  const LocaleProvider = ({ direction, children }: { direction: string; children: React.ReactNode }) =>
    createElement(Direction.Provider, { value: direction }, children);
  const Stack = () => {
    const { useI18n } = require("@/src/i18n") as typeof import("@/src/i18n");
    mockShown.push({ header: useContext(Direction), screen: useI18n().direction });
    return createElement((mockRoute.screen === "profile" ? require("@/app/profile") : require("@/app/report")).default);
  };
  Stack.Screen = () => null;
  return { Stack, LocaleProvider, Redirect: () => null, useRouter: () => ({}) };
});

const LANGUAGE = "@coupures/language";
const SESSION = "coupures.session";
/** Réglage natif : `forced` et `allowed` sont lus au chargement suivant, comme sur un téléphone. */
const native = { forced: false, allowed: true, deviceRtl: false };

let unmount: (() => Promise<void>) | null = null;

/** Ferme puis rouvre l'app : modules neufs, stockage et réglage natif gardés. */
async function openApp() {
  await unmount?.();
  jest.resetModules();
  mockShown.length = 0;
  const isRTL = native.forced || (native.allowed && native.deviceRtl);
  const { I18nManager } = require("react-native") as typeof import("react-native");
  jest.spyOn(I18nManager, "getConstants").mockReturnValue({ isRTL, doLeftAndRightSwapInRTL: true });
  jest.spyOn(I18nManager, "forceRTL").mockImplementation((value) => void (native.forced = value));
  jest.spyOn(I18nManager, "allowRTL").mockImplementation((value) => void (native.allowed = value));

  const { act, createElement } = require("react") as typeof import("react");
  const { createRoot } = require("test-renderer") as typeof import("test-renderer");
  const RootLayout = (require("@/app/_layout") as typeof import("@/app/_layout")).default;
  const { languageStore } = require("@/src/i18n") as typeof import("@/src/i18n");
  const session = require("@/src/session") as typeof import("@/src/session");

  const root = createRoot({ textComponentTypes: ["Text"] });
  const flush = () => act(async () => {
    for (let i = 0; i < 10; i++) await settle();
  });
  await act(async () => root.render(createElement(RootLayout)));
  await flush();
  unmount = () => act(async () => root.unmount());

  const textOf = (node: TestInstance): string =>
    node.children.map((child) => (typeof child === "string" ? child : textOf(child))).join(" ");
  const press = async (label: string) => {
    const button = root.container.queryAll((n) => n.props.accessibilityLabel === label && "onClick" in n.props)[0];
    await act(async () => button.props.onClick({ stopPropagation() {} }));
    await flush();
  };
  const setLanguage = async (language: AppLanguage) => {
    await act(async () => languageStore.set(language));
    await flush();
  };
  /** Tous les sens réellement posés sur les éléments affichés. */
  const directions = () => {
    const { StyleSheet } = require("react-native") as typeof import("react-native");
    const found = root.container.queryAll(() => true).map((n) => StyleSheet.flatten(n.props.style as import("react-native").ViewStyle)?.direction);
    return [...new Set(found.filter(Boolean))];
  };
  const isChecked = (label: string) =>
    root.container.queryAll((n) => n.props.accessibilityLabel === label && "onClick" in n.props)[0].props.accessibilityState
      .checked as boolean;
  return { isRTL, act, flush, languageStore, session, press, setLanguage, directions, isChecked, text: () => textOf(root.container) };
}

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  mockDisk.clear();
  mockSecure.clear();
  jest.clearAllMocks();
  // Un vrai rechargement arrête le code en cours : la promesse ne se termine jamais.
  mockReload.mockImplementation(() => new Promise(() => {}));
  Object.assign(native, { forced: false, allowed: true, deviceRtl: false });
  mockRoute.screen = "report";
  fakeServer(() => reply(500));
});

describe("premier lancement", () => {
  test("le choix s'affiche avant toute route", async () => {
    const app = await openApp();
    expect(app.text()).toContain("العربية");
    expect(app.text()).toContain("Français");
    expect(mockShown).toEqual([]);
    expect(mockDisk.has(LANGUAGE)).toBe(false);
  });

  test("français : l'app s'ouvre de gauche à droite, sans rechargement", async () => {
    const app = await openApp();
    await app.press("Français");
    expect(mockReload).not.toHaveBeenCalled();
    expect(app.text()).toContain(fr["report.submit"]);
    expect(new Set(mockShown.map((d) => `${d.header} ${d.screen}`))).toEqual(new Set(["ltr ltr"]));
    expect(mockDisk.get(LANGUAGE)).toBe("fr");
  });

  test("arabe : rechargement avant toute route, puis tout est de droite à gauche", async () => {
    const first = await openApp();
    await first.press("العربية");
    expect(mockReload).toHaveBeenCalledTimes(1);
    expect(mockShown).toEqual([]);
    expect(native.forced).toBe(true);

    const app = await openApp();
    expect(app.isRTL).toBe(true);
    expect(mockReload).toHaveBeenCalledTimes(1);
    expect(app.text()).toContain(ar["report.submit"]);
    expect(app.text()).not.toContain(fr["report.submit"]);
    expect(new Set(mockShown.map((d) => `${d.header} ${d.screen}`))).toEqual(new Set(["rtl rtl"]));
  });

  test("français sur un téléphone réglé en arabe : le sens natif repasse à gauche-droite", async () => {
    native.deviceRtl = true;
    await (await openApp()).press("Français");
    expect(mockReload).toHaveBeenCalledTimes(1);
    const app = await openApp();
    expect(app.isRTL).toBe(false);
    expect(app.text()).toContain(fr["report.submit"]);
  });
});

describe("lancements suivants", () => {
  test.each(["fr", "ar"] as const)("la langue %s revient, sans question ni rechargement", async (language) => {
    mockDisk.set(LANGUAGE, language);
    native.forced = native.allowed = language === "ar";
    const app = await openApp();
    expect(app.languageStore.get()).toBe(language);
    expect(app.text()).toContain({ fr, ar }[language]["report.submit"]);
    expect(mockShown[0]).toEqual(language === "ar" ? { header: "rtl", screen: "rtl" } : { header: "ltr", screen: "ltr" });
    expect(mockReload).not.toHaveBeenCalled();
  });

  test("une session déjà enregistrée donne la langue du compte, et reste intacte", async () => {
    const session: Session = { ...sessionA, user: { ...user, language: "ar" } };
    mockSecure.set(SESSION, JSON.stringify(session));
    fakeServer((call) => reply(200, call.path === "/neighborhoods/" ? [] : session.user));
    await openApp();
    expect(mockReload).toHaveBeenCalledTimes(1);
    const app = await openApp();
    expect(app.text()).toContain(ar["report.submit"]);
    expect(app.session.sessionStore.get()).toEqual(session);
    expect(JSON.parse(mockSecure.get(SESSION)!)).toEqual(session);
    expect(mockDisk.get(LANGUAGE)).toBe("ar");
  });
});

describe("changement de langue dans l'app", () => {
  test.each([["fr", "ar"], ["ar", "fr"]] as const)("%s → %s : immédiat, puis gardé au redémarrage", async (from, to) => {
    mockDisk.set(LANGUAGE, from);
    native.forced = native.allowed = from === "ar";
    const app = await openApp();
    await app.act(async () => app.session.startSession(sessionA));
    await app.setLanguage(to);
    const direction = to === "ar" ? "rtl" : "ltr";
    expect(app.text()).toContain({ fr, ar }[to]["report.submit"]);
    expect(mockShown.at(-1)).toEqual({ header: direction, screen: direction });
    expect(app.session.sessionStore.get()).toEqual(sessionA);
    expect(JSON.parse(mockSecure.get(SESSION)!)).toEqual(sessionA);

    mockSecure.clear();
    const reopened = await openApp();
    expect(reopened.languageStore.get()).toBe(to);
    expect(reopened.isRTL).toBe(to === "ar");
    expect(mockReload).not.toHaveBeenCalled();
  });
});

describe("langue changée depuis le profil", () => {
  const texts = { fr, ar };
  const names = { fr: "Français", ar: "العربية" };
  const directionIn = { fr: "ltr", ar: "rtl" };
  const other = { fr: "ar", ar: "fr" } as const;
  const sessionIn = (language: AppLanguage): Session => ({ ...sessionA, user: { ...user, language } });
  const storedSession = () => JSON.parse(mockSecure.get(SESSION) ?? "null") as Session | null;

  /** Vrai écran de profil, connecté ; `onSave` répond à PATCH /auth/me/. */
  async function openProfile(language: AppLanguage, onSave: () => Response | Promise<Response>) {
    mockRoute.screen = "profile";
    mockDisk.set(LANGUAGE, language);
    mockSecure.set(SESSION, JSON.stringify(sessionIn(language)));
    native.forced = native.allowed = language === "ar";
    const server = fakeServer((call) => (call.method === "PATCH" ? onSave() : reply(200, sessionIn(language).user)));
    const app = await openApp();
    const saves = () => server.calls.filter((call) => call.method === "PATCH");
    const expectLanguage = (expected: AppLanguage) => {
      expect(app.languageStore.get()).toBe(expected);
      expect(mockDisk.get(LANGUAGE)).toBe(expected);
      expect(native.forced).toBe(expected === "ar");
      expect(app.text()).toContain(texts[expected]["profile.title"]);
      expect(app.directions()).toEqual([directionIn[expected]]);
      expect(mockShown.at(-1)).toEqual({ header: directionIn[expected], screen: directionIn[expected] });
    };
    expectLanguage(language);
    return { ...app, saves, expectLanguage };
  }

  test.each([["fr", "ar"], ["ar", "fr"]] as const)("%s → %s : choisi, enregistré, appliqué", async (from, to) => {
    const answer = deferred<Response>();
    const app = await openProfile(from, () => answer.promise);
    await app.press(names[to]);
    expect(app.isChecked(names[to])).toBe(true);
    expect(app.saves()).toEqual([]);

    await app.press(texts[from]["common.save"]);
    expect(app.saves()).toMatchObject([
      { path: "/auth/me/", bearer: "access-1", body: { full_name: user.full_name, language: to } },
    ]);
    // Rien ne change avant la réponse du serveur.
    app.expectLanguage(from);
    expect(app.session.sessionStore.get()).toEqual(sessionIn(from));

    await app.act(async () => answer.resolve(reply(200, sessionIn(to).user)));
    await app.flush();
    app.expectLanguage(to);
    expect(app.text()).toContain(texts[to]["profile.saved"]);
    expect(app.session.sessionStore.get()).toEqual(sessionIn(to));
    expect(storedSession()).toEqual(sessionIn(to));
    expect(mockReload).not.toHaveBeenCalled();
  });

  test("la langue appliquée est celle renvoyée par l'API, pas celle demandée", async () => {
    const app = await openProfile("fr", () => reply(200, sessionIn("fr").user));
    await app.press(names.ar);
    await app.press(fr["common.save"]);
    expect(app.saves()).toMatchObject([{ body: { language: "ar" } }]);
    expect(app.text()).toContain(fr["profile.saved"]);
    app.expectLanguage("fr");
    expect(app.session.sessionStore.get()).toEqual(sessionIn("fr"));
  });

  const failures: [string, () => Response, keyof typeof fr][] = [
    ["données refusées", () => refusal(400, "validation_error"), "errors.validation_error"],
    ["panne du serveur", () => reply(500), "errors.unknown"],
    ["hors ligne", () => { throw new TypeError("Network request failed"); }, "errors.network"],
  ];
  test.each(failures.flatMap(([name, answer, key]) => (["fr", "ar"] as const).map((from) => [name, from, answer, key] as const)))(
    "%s (%s) : ni la langue ni la session ne changent",
    async (_, from, answer, key) => {
      const app = await openProfile(from, answer);
      await app.press(names[other[from]]);
      await app.press(texts[from]["common.save"]);
      expect(app.saves()).toHaveLength(1);
      expect(app.text()).toContain(texts[from][key]);
      expect(app.text()).not.toContain(texts[from]["profile.saved"]);
      app.expectLanguage(from);
      expect(app.session.sessionStore.get()).toEqual(sessionIn(from));
      expect(storedSession()).toEqual(sessionIn(from));
    },
  );

  const nextSessions: [string, Session | null][] = [
    ["déconnexion", null],
    ["autre compte", { ...sessionB, user: { ...sessionB.user, language: "fr" } }],
    ["même compte, nouvelle connexion", { ...sessionIn("fr"), access: "access-9", refresh: "refresh-A2" }],
  ];
  test.each(nextSessions)("%s pendant l'enregistrement : la réponse tardive est ignorée", async (_, next) => {
    const answer = deferred<Response>();
    const app = await openProfile("fr", () => answer.promise);
    await app.press(names.ar);
    await app.press(fr["common.save"]);
    expect(app.saves()).toHaveLength(1);

    await app.act(async () => (next ? app.session.startSession(next) : app.session.endSession()));
    await app.act(async () => answer.resolve(reply(200, sessionIn("ar").user)));
    await app.flush();
    expect(app.languageStore.get()).toBe("fr");
    expect(mockDisk.get(LANGUAGE)).toBe("fr");
    expect(native.forced).toBe(false);
    expect(mockShown.at(-1)).toEqual({ header: "ltr", screen: "ltr" });
    expect(app.text()).not.toContain(fr["profile.saved"]);
    expect(app.session.sessionStore.get()).toEqual(next);
    expect(storedSession()).toEqual(next);
  });
});

describe("pannes", () => {
  test("le sens natif ne change pas : un seul rechargement, puis l'app s'ouvre", async () => {
    mockDisk.set(LANGUAGE, "ar");
    await openApp();
    expect(mockReload).toHaveBeenCalledTimes(1);
    native.forced = false;
    const app = await openApp();
    expect(app.isRTL).toBe(false);
    expect(mockReload).toHaveBeenCalledTimes(1);
    expect(app.text()).toContain(ar["report.submit"]);
    expect(mockShown[0]).toEqual({ header: "rtl", screen: "rtl" });
  });

  test("le rechargement échoue : l'app s'ouvre quand même en arabe", async () => {
    mockReload.mockRejectedValue(new Error("indisponible"));
    const app = await openApp();
    await app.press("العربية");
    expect(app.text()).toContain(ar["report.submit"]);
  });

  test("le rechargement n'a pas lieu : l'app s'ouvre après le délai", async () => {
    mockReload.mockResolvedValue(undefined);
    jest.useFakeTimers({ doNotFake: ["setImmediate"] });
    try {
      const app = await openApp();
      await app.press("العربية");
      expect(mockShown).toEqual([]);
      await app.act(async () => jest.advanceTimersByTime(3000));
      await app.flush();
      expect(app.text()).toContain(ar["report.submit"]);
    } finally {
      jest.useRealTimers();
    }
  });

  test("stockage en panne : le choix marche, sans rechargement", async () => {
    mockStorage.getItem.mockRejectedValue(new Error("panne"));
    mockStorage.setItem.mockRejectedValue(new Error("panne"));
    const app = await openApp();
    await app.press("العربية");
    expect(mockReload).not.toHaveBeenCalled();
    expect(app.text()).toContain(ar["report.submit"]);
    mockStorage.getItem.mockImplementation(async (key) => mockDisk.get(key) ?? null);
    mockStorage.setItem.mockImplementation(async (key, value) => void mockDisk.set(key, value));
  });
});

test("i18next remplace les paramètres sans rien échapper", async () => {
  mockDisk.set(LANGUAGE, "fr");
  await openApp();
  const { createElement, act } = require("react") as typeof import("react");
  const { createRoot } = require("test-renderer") as typeof import("test-renderer");
  const { useI18n } = require("@/src/i18n") as typeof import("@/src/i18n");
  const seen: string[] = [];
  const Probe = () => {
    const { t } = useI18n();
    seen.push(t("subscriptions.confirmRemove", { name: "M'Bagne <1>" }), t("incident.reports", { count: "4" }));
    return null;
  };
  await act(async () => createRoot({}).render(createElement(Probe)));
  expect(seen).toEqual(["Ne plus suivre M'Bagne <1> ?", "4 signalement(s)"]);
});
