import { beforeEach, expect, jest, test } from "@jest/globals";
import { act } from "react";
import { createRoot, type Root, type TestInstance } from "test-renderer";
import MapScreen from "@/app/map";
import { fr } from "@/src/i18n/fr";
import { fakeServer, reply, settle } from "./helpers";

// Écran et client HTTP réels. Simulés : réseau, carte native, police, stockage et focus du routeur.

jest.mock("expo-secure-store", () => ({ getItemAsync: async () => null, setItemAsync: async () => {}, deleteItemAsync: async () => {} }));
jest.mock("@react-native-async-storage/async-storage", () =>
  require("@react-native-async-storage/async-storage/jest/async-storage-mock"),
);
jest.mock("@expo-google-fonts/ibm-plex-sans-arabic/useFonts", () => ({ useFonts: () => [true] }));
jest.mock("react-native-maps", () => {
  const { createElement } = require("react") as typeof import("react");
  const { View } = require("react-native") as typeof import("react-native");
  const Box = ({ children, title }: { children?: React.ReactNode; title?: string }) =>
    createElement(View, { accessibilityLabel: title }, children);
  return { __esModule: true, default: Box, Marker: Box };
});

/** Comme expo-router : l'effet suit le focus et ses dépendances ; l'écran reste monté quand il le perd. */
const mockFocus = { focused: true, listeners: new Set<() => void>() };
jest.mock("expo-router", () => {
  const { useEffect, useSyncExternalStore } = require("react") as typeof import("react");
  const subscribe = (listener: () => void) => {
    mockFocus.listeners.add(listener);
    return () => void mockFocus.listeners.delete(listener);
  };
  const useFocusEffect = (effect: () => void) => {
    const focused = useSyncExternalStore(subscribe, () => mockFocus.focused);
    useEffect(() => (focused ? effect() : undefined), [focused, effect]);
  };
  return { useFocusEffect, Link: () => null, Stack: { Screen: () => null }, router: { push: () => {} } };
});

const feature = (id: number, type: "power" | "water") => ({
  type: "Feature",
  geometry: { type: "Point", coordinates: [-15.97, 18.1] },
  properties: { id, type, status: "reported", severity: "low", reports_count: 1, started_at: "2026-12-27T10:00:00Z" },
});

let root: Root;
const flush = () => act(async () => {
  for (let i = 0; i < 5; i++) await settle();
});
const setFocus = async (focused: boolean) => {
  await act(async () => {
    mockFocus.focused = focused;
    mockFocus.listeners.forEach((listener) => listener());
  });
  await flush();
};
const labelled = (label: string): TestInstance[] =>
  root.container.queryAll((node) => node.props.accessibilityLabel === label);

beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  if (root) await act(async () => root.unmount());
  mockFocus.focused = true;
  root = createRoot({ textComponentTypes: ["Text"] });
});

test("retour sur la carte : le nouvel incident apparaît, sans rouvrir l'écran", async () => {
  let features = [feature(1, "power")];
  const server = fakeServer(() => reply(200, { type: "FeatureCollection", features }));
  await act(async () => root.render(<MapScreen />));
  await flush();
  expect(server.count("/incidents/map/")).toBe(1);
  expect(labelled(fr["incident.water"])).toHaveLength(0);

  // Pendant que l'écran de signalement est ouvert, rien n'est demandé.
  await setFocus(false);
  features = [...features, feature(2, "water")];
  expect(server.count("/incidents/map/")).toBe(1);

  await setFocus(true);
  expect(server.count("/incidents/map/")).toBe(2);
  expect(labelled(fr["incident.water"])).not.toHaveLength(0);
});

test("changer de filtre recharge une seule fois, et le filtre est gardé au retour", async () => {
  const server = fakeServer(() => reply(200, { type: "FeatureCollection", features: [] }));
  await act(async () => root.render(<MapScreen />));
  await flush();
  const water = labelled(`💧 ${fr["type.water"]}`).find((node) => "onClick" in node.props)!;
  await act(async () => water.props.onClick({ stopPropagation() {} }));
  await flush();
  await setFocus(false);
  await setFocus(true);
  expect(server.calls.map((call) => call.path)).toEqual(["/incidents/map/", "/incidents/map/?type=water", "/incidents/map/?type=water"]);
});
