import AsyncStorage from "@react-native-async-storage/async-storage";
import { beforeEach, expect, jest, test } from "@jest/globals";
import { act } from "react";
import { createRoot, type Root, type TestInstance } from "test-renderer";
import ReportScreen from "@/app/report";
import { fr } from "@/src/i18n/fr";
import { languageStore } from "@/src/i18n";
import { sessionStore, startSession } from "@/src/session";
import { fakeServer, refusal, reply, sessionA, settle } from "./helpers";

// Écran, client HTTP et file d'attente réels. Simulés : réseau, stockage natif, police et routeur.

jest.mock("expo-secure-store", () => ({ getItemAsync: async () => null, setItemAsync: async () => {}, deleteItemAsync: async () => {} }));
jest.mock("@react-native-async-storage/async-storage", () =>
  require("@react-native-async-storage/async-storage/jest/async-storage-mock"),
);
jest.mock("@expo-google-fonts/ibm-plex-sans-arabic/useFonts", () => ({ useFonts: () => [true] }));
jest.mock("expo", () => ({ uuid: { v4: () => "id-1" } }));
jest.mock("expo-router", () => ({ Stack: { Screen: () => null } }));

let root: Root;
const flush = () => act(async () => {
  for (let i = 0; i < 5; i++) await settle();
});
const textOf = (node: TestInstance): string =>
  node.children.map((child) => (typeof child === "string" ? child : textOf(child))).join(" ");
const shown = () => textOf(root.container);
/** Appuie sur l'élément cliquable le plus proche de ce texte. */
async function press(label: string) {
  const targets = root.container.queryAll((node) => "onClick" in node.props && textOf(node) === label);
  await act(async () => targets[targets.length - 1].props.onClick({ stopPropagation() {} }));
  await flush();
}
async function openScreen() {
  root = createRoot({ textComponentTypes: ["Text"] });
  await act(async () => root.render(<ReportScreen />));
  await flush();
}

/** Ouvre l'écran, indique le quartier 1 puis envoie ; `answer` répond à la route 20. */
async function submitReport(answer: () => Response) {
  const server = fakeServer((call) => {
    if (call.path === "/neighborhoods/") return reply(200, [{ id: 1, name: "Arafat" }]);
    return call.path === "/auth/refresh/" ? refusal(401, "token_expired") : answer();
  });
  await openScreen();
  // Champ à saisir, ou liste de quartiers (#68) : ce test vaut pour les deux.
  const field = root.container.queryAll((node) => node.props.keyboardType === "number-pad" && "onChangeText" in node.props)[0];
  if (field) await act(async () => field.props.onChangeText("1"));
  else await press("Arafat");
  await press(fr["report.submit"]);
  return server;
}

beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  if (root) await act(async () => root.unmount());
  await AsyncStorage.clear();
  languageStore.set("fr");
  startSession(sessionA);
});

test.each<[string, () => Response, string]>([
  ["429 : limite de signalements", () => refusal(429, "rate_limited"), fr["errors.rate_limited"]],
  ["401 : session expirée", () => refusal(401, "token_expired"), fr["errors.token_expired"]],
  ["403 : compte bloqué", () => refusal(403, "account_blocked"), fr["errors.account_blocked"]],
  ["500 : raison inconnue", () => reply(500, null), fr["report.error"]],
])("%s", async (_, answer, message) => {
  await submitReport(answer);
  expect(shown()).toContain(message);
  if (message !== fr["report.error"]) expect(shown()).not.toContain(fr["report.error"]);
  expect(shown()).not.toContain(fr["report.sent"]);
});

test("400 : le détail du serveur s'affiche", async () => {
  const body = { error: { code: "validation_error", message: "Données invalides.", fields: { neighborhood_id: ["Quartier introuvable."] } } };
  await submitReport(() => reply(400, body));
  expect(shown()).toContain(`${fr["errors.validation_error"]} Quartier introuvable.`);
});

test("sans session : l'utilisateur est invité à se connecter", async () => {
  sessionStore.set(null);
  const server = await submitReport(() => reply(201));
  expect(shown()).toContain(fr["errors.not_authenticated"]);
  expect(server.count("/reports/")).toBe(0);
});

test("sans quartier : le message dit quoi remplir", async () => {
  const server = fakeServer(() => reply(200, []));
  await openScreen();
  await press(fr["report.submit"]);
  expect(shown()).toContain(fr["report.neighborhoodRequired"]);
  expect(server.count("/reports/")).toBe(0);
});

test("hors ligne : « en attente », jamais « envoyé »", async () => {
  await submitReport(() => {
    throw new TypeError("Network request failed");
  });
  expect(shown()).toContain(fr["report.queued"]);
  expect(shown()).not.toContain(fr["report.sent"]);
});

test("réseau disponible : « envoyé »", async () => {
  await submitReport(() => reply(201, { report: { id: 1 }, incident: null }));
  expect(shown()).toContain(fr["report.sent"]);
  expect(shown()).not.toContain(fr["report.queued"]);
});
