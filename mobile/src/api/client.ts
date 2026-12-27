import type { CreateReportInput, CreateReportResponse, Incident, IncidentMap, ReportType } from "./types";
import AsyncStorage from "@react-native-async-storage/async-storage";
import type { AppLanguage, CreateReportOptions, QueuedReportResponse } from "./types";
import { sessionStore } from "@/src/session";
import { ApiError } from "./account/types";
import { authFetch } from "./authFetch";
import { languageStore } from "@/src/i18n";
import mockResponse from "./mocks/report_create.json";
import mockIncidentMap from "./mocks/incidents_map.json";
import mockIncidents from "./mocks/incidents.json";

const QUEUE_KEY = "@coupures/report-queue";

/** `user_id` : auteur du signalement ; null si l'ancien format ne permet pas de le retrouver. */
type QueuedReport = { input: CreateReportInput; language: AppLanguage; user_id: number | null };
/** Ancien format, qui gardait le jeton d'accès. */
type StoredReport = QueuedReport | (Omit<QueuedReport, "user_id"> & { accessToken: string });
type ReportResult = CreateReportResponse | QueuedReportResponse;
class NetworkError extends Error {}
/** Session absente, refusée ou d'un autre compte : le signalement n'a pas été traité. */
class SessionError extends Error {}

/** Lit l'auteur dans le contenu du jeton, sans le vérifier : le serveur reste seul juge à l'envoi. */
function userIdOf(accessToken: string): number | null {
  try {
    const payload = accessToken.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return Number(JSON.parse(atob(payload)).user_id) || null;
  } catch {
    return null;
  }
}

async function readQueue(): Promise<QueuedReport[]> {
  const raw = await AsyncStorage.getItem(QUEUE_KEY);
  const stored: StoredReport[] = raw ? JSON.parse(raw) : [];
  return stored.map((item) =>
    "accessToken" in item
      ? { input: item.input, language: item.language, user_id: userIdOf(item.accessToken) }
      : item,
  );
}

async function writeQueue(queue: QueuedReport[]) {
  await AsyncStorage.setItem(QUEUE_KEY, JSON.stringify(queue));
}

async function post({ input, language, user_id }: QueuedReport): Promise<CreateReportResponse> {
  // Jamais le signalement d'un utilisateur avec le compte d'un autre.
  if (sessionStore.get()?.user.id !== user_id) throw new SessionError("Report belongs to another session");
  let response: Response;
  try {
    response = await authFetch("/reports/", {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "Accept-Language": language,
      },
      body: JSON.stringify(input),
    });
  } catch (error) {
    // Le jeton n'a pas pu être rafraîchi, sans que le réseau soit en cause.
    if (error instanceof ApiError && error.code !== "network") throw new SessionError(error.code);
    throw new NetworkError(error instanceof Error ? error.message : "Network unavailable");
  }
  if (response.status === 401) throw new SessionError("Report request failed: 401");
  if (!response.ok) throw new Error(`Report request failed: ${response.status}`);
  return response.json() as Promise<CreateReportResponse>;
}

async function flushQueue() {
  const queue = await readQueue();
  if (!queue.length) return;
  const remaining: QueuedReport[] = [];
  for (const queued of queue) {
    try { await post(queued); } catch (error) {
      if (error instanceof NetworkError || error instanceof SessionError) remaining.push(queued);
    }
  }
  await writeQueue(remaining);
}

export const reportApi = {
  async create(input: CreateReportInput, options: CreateReportOptions): Promise<ReportResult> {
    if (process.env.EXPO_PUBLIC_USE_MOCKS === "true") {
      return { ...mockResponse, report: { ...mockResponse.report, client_id: input.client_id } };
    }
    const user = sessionStore.get()?.user;
    if (!user) throw new Error("Authentication is required to submit a report");
    const report: QueuedReport = { input, language: options.language, user_id: user.id };
    await flushQueue();
    try {
      return await post(report);
    } catch (error) {
      if (!(error instanceof NetworkError)) throw error;
      const queue = await readQueue();
      await writeQueue([...queue, report]);
      return { queued: true, report: null, incident: null };
    }
  },

  /** Réécrit une file de l'ancien format sans ses jetons. Aucun signalement n'est supprimé. */
  async removeStoredTokens() {
    const raw = await AsyncStorage.getItem(QUEUE_KEY);
    if (raw?.includes('"accessToken"')) await writeQueue(await readQueue());
  },
};

export const incidentApi = {
  async getMap(type?: ReportType): Promise<IncidentMap> {
    if (process.env.EXPO_PUBLIC_USE_MOCKS === "true") {
      const map = mockIncidentMap as IncidentMap;
      return type ? { ...map, features: map.features.filter(({ properties }) => properties.type === type) } : map;
    }
    const query = type ? `?type=${encodeURIComponent(type)}` : "";
    const response = await authFetch(`/incidents/map/${query}`, { method: "GET", headers: { Accept: "application/json", "Accept-Language": languageStore.get() } });
    if (!response.ok) throw new Error(`Incident map request failed: ${response.status}`);
    return response.json() as Promise<IncidentMap>;
  },

  async get(id: number): Promise<Incident> {
    if (process.env.EXPO_PUBLIC_USE_MOCKS === "true") {
      const incident = (mockIncidents as { results: Incident[] }).results.find((item) => item.id === id);
      if (!incident) throw new Error("Incident not found");
      return incident;
    }
    const response = await authFetch(`/incidents/${id}/`, { method: "GET", headers: { Accept: "application/json", "Accept-Language": languageStore.get() } });
    if (!response.ok) throw new Error(`Incident request failed: ${response.status}`);
    return response.json() as Promise<Incident>;
  },
};
