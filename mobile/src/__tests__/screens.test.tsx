import { beforeEach, expect, jest, test } from "@jest/globals";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { act } from "react";
import { createRoot, type Root, type TestInstance } from "test-renderer";
import RootLayout from "@/app/_layout";
import type { Session } from "@/src/api/account/types";
import { fr } from "@/src/i18n/fr";
import { languageStore } from "@/src/i18n";
import { languageStatusStore } from "@/src/language";
import { sessionExpiredStore, sessionReadyStore, sessionStore } from "@/src/session";
import { deferred, fakeServer, refusal, reply, sessionA, settle, user } from "./helpers";

// Écrans, session et client HTTP réels. Simulés : routeur, réseau, stockage natif et chargement de la police.

const mockDisk = new Map<string, string>();
const mockRead = jest.fn(async (key: string) => mockDisk.get(key) ?? null);
jest.mock("expo-secure-store", () => ({
  getItemAsync: (key: string) => mockRead(key),
  setItemAsync: async (key: string, value: string) => void mockDisk.set(key, value),
  deleteItemAsync: async (key: string) => void mockDisk.delete(key),
}));
jest.mock("@react-native-async-storage/async-storage", () =>
  require("@react-native-async-storage/async-storage/jest/async-storage-mock"),
);
jest.mock("@expo-google-fonts/ibm-plex-sans-arabic/useFonts", () => ({ useFonts: () => [true] }));

/** Adresse courante, puis toutes les navigations demandées par l'app. */
const mockRouter = { path: "/", visited: [] as string[], listeners: new Set<() => void>() };
jest.mock("expo-router", () => {
  const { useEffect, useSyncExternalStore, createElement } = require("react") as typeof import("react");
  const go = (href: string) => {
    mockRouter.path = href;
    mockRouter.visited.push(href);
    mockRouter.listeners.forEach((listener) => listener());
  };
  const subscribe = (listener: () => void) => {
    mockRouter.listeners.add(listener);
    return () => void mockRouter.listeners.delete(listener);
  };
  const screens: Record<string, () => React.ComponentType> = {
    "/": () => require("@/app/index").default,
    "/map": () => () => null,
    "/report": () => require("@/app/report").default,
    "/login": () => require("@/app/login").default,
    "/profile": () => require("@/app/profile").default,
  };
  const Stack = () => createElement(screens[useSyncExternalStore(subscribe, () => mockRouter.path)]());
  Stack.Screen = () => null;
  const Redirect = ({ href }: { href: string }) => {
    useEffect(() => go(href), [href]);
    return null;
  };
  const LocaleProvider = ({ children }: { children: React.ReactNode }) => children;
  return { Stack, Redirect, LocaleProvider, useRouter: () => ({ push: go, replace: go }) };
});

const KEY = "coupures.session";
const session: Session = { ...sessionA, user: { ...user, language: "fr" } };
const stored = () => JSON.parse(mockDisk.get(KEY) ?? "null") as Session | null;

let root: Root;
const flush = () => act(async () => {
  for (let i = 0; i < 5; i++) await settle();
});

async function openApp(path: string) {
  mockRouter.path = path;
  root = createRoot({ textComponentTypes: ["Text"] });
  await act(async () => root.render(<RootLayout />));
  await flush();
}

const textOf = (node: TestInstance): string =>
  node.children.map((child) => (typeof child === "string" ? child : textOf(child))).join(" ");
const shown = () => textOf(root.container);
const labelled = (label: string, prop: string) =>
  root.container.queryAll((node) => node.props.accessibilityLabel === label && prop in node.props)[0];
const nameField = () => labelled(fr["field.fullName"], "onChangeText");
const press = (label: string) => act(async () => labelled(label, "onClick").props.onClick({ stopPropagation() {} }));

beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  if (root) await act(async () => root.unmount());
  mockDisk.clear();
  mockRouter.visited = [];
  sessionStore.set(null);
  sessionReadyStore.set(false);
  sessionExpiredStore.set(false);
  languageStore.set("fr");
  // Langue déjà choisie : le premier lancement est testé dans language.test.tsx.
  languageStatusStore.set("unknown");
  await AsyncStorage.setItem("@coupures/language", "fr");
  fakeServer(() => reply(200, session.user));
});

test.each(["/", "/profile"])("ouverture sur %s : aucune navigation avant la fin de la restauration", async (path) => {
  const reading = deferred<string | null>();
  mockRead.mockReturnValueOnce(reading.promise);
  await openApp(path);
  expect(mockRouter.visited).toEqual([]);
  expect(shown()).toContain(fr["common.loading"]);
  expect(shown()).not.toContain(fr["login.submit"]);

  await act(async () => reading.resolve(JSON.stringify(session)));
  await flush();
  expect(shown()).not.toContain(fr["common.loading"]);
  expect(mockRouter.visited).toEqual(path === "/" ? ["/map"] : []);
});

test("session valide : le profil s'affiche, puis se met à jour depuis le serveur", async () => {
  mockDisk.set(KEY, JSON.stringify(session));
  const profile = deferred<Response>();
  const server = fakeServer(() => profile.promise);
  await openApp("/profile");
  expect(shown()).toContain(session.user.phone);
  expect(nameField().props.value).toBe("Aicha Mint Ahmed");

  await act(async () => profile.resolve(reply(200, { ...session.user, full_name: "Aicha Mint Sidi" })));
  await flush();
  expect(server.calls).toMatchObject([{ method: "GET", path: "/auth/me/", bearer: "access-1" }]);
  expect(nameField().props.value).toBe("Aicha Mint Sidi");
  expect(stored()?.user.full_name).toBe("Aicha Mint Sidi");
  expect(mockRouter.visited).toEqual([]);
});

test("session valide mais téléphone hors ligne : l'utilisateur reste connecté", async () => {
  mockDisk.set(KEY, JSON.stringify(session));
  fakeServer(() => {
    throw new TypeError("Network request failed");
  });
  await openApp("/profile");
  expect(nameField().props.value).toBe("Aicha Mint Ahmed");
  expect(stored()).toEqual(session);
});

test("aucune session : la carte s'ouvre, le profil mène à la connexion", async () => {
  const server = fakeServer(() => reply(500));
  await openApp("/");
  expect(mockRouter.visited).toEqual(["/map"]);
  await act(async () => root.unmount());

  mockRouter.visited = [];
  await openApp("/profile");
  expect(mockRouter.visited).toEqual(["/login"]);
  expect(shown()).toContain(fr["login.submit"]);
  expect(shown()).not.toContain(fr["errors.token_expired"]);
  expect(server.calls).toEqual([]);
});

test("profil enregistré pendant un rafraîchissement : le succès s'affiche et tout est gardé", async () => {
  mockDisk.set(KEY, JSON.stringify(session));
  await openApp("/profile");
  const saved = { ...session.user, full_name: "Aicha Mint Sidi" };
  const server = fakeServer((call) => {
    if (call.path === "/auth/refresh/") return reply(200, { access: "access-2" });
    return call.bearer === "access-2" ? reply(200, saved) : refusal(401, "token_expired");
  });

  await act(async () => nameField().props.onChangeText("Aicha Mint Sidi"));
  await press(fr["common.save"]);
  await flush();

  expect(server.calls.map((call) => `${call.method} ${call.path}`)).toEqual([
    "PATCH /auth/me/",
    "POST /auth/refresh/",
    "PATCH /auth/me/",
  ]);
  expect(shown()).toContain(fr["profile.saved"]);
  expect(nameField().props.value).toBe("Aicha Mint Sidi");
  expect(stored()).toEqual({ user: saved, access: "access-2", refresh: "refresh-A" });
  expect(mockRouter.visited).toEqual([]);
});
