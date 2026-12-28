/// <reference types="node" />
import { readFileSync } from "fs";
import { join } from "path";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { beforeEach, expect, jest, test } from "@jest/globals";
import { act } from "react";
import { createRoot, type Root, type TestInstance } from "test-renderer";
import ReportScreen from "@/app/report";
import { ar } from "@/src/i18n/ar";
import { fr } from "@/src/i18n/fr";
import { languageStore } from "@/src/i18n";
import { startSession } from "@/src/session";
import { fakeServer, reply, sessionA, settle, type Call } from "./helpers";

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

const list = [
  { id: 41, name: "Arafat", moughataa: "Arafat", city: "Nouakchott", center: { lat: 18.05, lng: -15.95 } },
  { id: 47, name: "Tevragh Zeina", moughataa: "Tevragh Zeina", city: "Nouakchott", center: { lat: 18.1, lng: -15.97 } },
];
const answer = (call: Call) =>
  call.path === "/neighborhoods/" ? reply(200, list) : reply(201, { report: { id: 1 }, incident: null });
const offline = () => {
  throw new TypeError("Network request failed");
};
const reports = (calls: Call[]) => calls.filter((call) => call.path === "/reports/");

beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  if (root) await act(async () => root.unmount());
  await AsyncStorage.clear();
  languageStore.set("fr");
  startSession(sessionA);
});

test("on choisit un quartier par son nom, et l'identifiant du serveur est envoyé", async () => {
  const server = fakeServer(answer);
  await openScreen();
  await press("Tevragh Zeina");
  await press(fr["report.submit"]);
  expect(reports(server.calls)).toMatchObject([{ method: "POST", body: { neighborhood_id: 47, client_id: "id-1" } }]);
  expect(shown()).toContain(fr["report.sent"]);
});

test("sans quartier choisi, rien n'est envoyé", async () => {
  const server = fakeServer(answer);
  await openScreen();
  await press(fr["report.submit"]);
  expect(reports(server.calls)).toEqual([]);
  expect(shown()).not.toContain(fr["report.sent"]);
});

test("hors ligne : la dernière liste reçue permet encore de signaler", async () => {
  fakeServer(answer);
  await openScreen();
  await act(async () => root.unmount());

  fakeServer(offline);
  await openScreen();
  await press("Arafat");
  await press(fr["report.submit"]);
  const queue = JSON.parse((await AsyncStorage.getItem("@coupures/report-queue")) ?? "[]");
  expect(queue).toMatchObject([{ input: { neighborhood_id: 41 } }]);
});

test("liste indisponible : la raison s'affiche, et « Réessayer » la charge", async () => {
  fakeServer(offline);
  await openScreen();
  expect(shown()).toContain(fr["errors.network"]);
  fakeServer(answer);
  await press(fr["common.retry"]);
  expect(shown()).toContain("Tevragh Zeina");
  expect(shown()).not.toContain(fr["errors.network"]);
});

test("changer de langue recharge les noms et garde le choix", async () => {
  const server = fakeServer((call) =>
    call.path === "/neighborhoods/" && languageStore.get() === "ar"
      ? reply(200, [{ ...list[0], name: "عرفات" }, { ...list[1], name: "تفرغ زينة" }])
      : answer(call),
  );
  await openScreen();
  await press("Arafat");
  await act(async () => languageStore.set("ar"));
  await flush();
  expect(shown()).toContain("عرفات");
  await press(ar["report.submit"]);
  expect(reports(server.calls)).toMatchObject([{ body: { neighborhood_id: 41 } }]);
});

test("les mocks ont les identifiants que load_neighborhoods donne sur une base vide", () => {
  const read = (path: string) => JSON.parse(readFileSync(join(__dirname, "../../..", path), "utf8"));
  const source = read("backend/apps/geo/data/neighborhoods.geojson").features as { properties: { name_fr: string } }[];
  const idOf = Object.fromEntries(source.map(({ properties }, index) => [properties.name_fr, index + 1]));
  for (const folder of ["docs/mocks", "mobile/src/api/mocks"]) {
    const incidents = read(`${folder}/incidents.json`).results as { neighborhood: { id: number; name: string } }[];
    const used = [...read(`${folder}/neighborhoods.json`), ...incidents.map((incident) => incident.neighborhood)];
    expect(used.length).toBeGreaterThan(0);
    for (const { id, name } of used) expect([name, id]).toEqual([name, idOf[name]]);
  }
});
