import type { CreateReportInput, CreateReportResponse } from "./types";
import AsyncStorage from "@react-native-async-storage/async-storage";
import type { AppLanguage, CreateReportOptions, QueuedReportResponse } from "./types";
import mockResponse from "./mocks/report_create.json";

const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
const QUEUE_KEY = "@coupures/report-queue";
const ACCESS_TOKEN_KEY = "@coupures/access-token";

type QueuedReport = { input: CreateReportInput; language: AppLanguage; accessToken: string };
type ReportResult = CreateReportResponse | QueuedReportResponse;
class NetworkError extends Error {}

async function readQueue(): Promise<QueuedReport[]> {
  const raw = await AsyncStorage.getItem(QUEUE_KEY);
  return raw ? (JSON.parse(raw) as QueuedReport[]) : [];
}

async function writeQueue(queue: QueuedReport[]) {
  await AsyncStorage.setItem(QUEUE_KEY, JSON.stringify(queue));
}

async function post(input: CreateReportInput, options: CreateReportOptions): Promise<CreateReportResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/reports/`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "Accept-Language": options.language,
        Authorization: `Bearer ${options.accessToken}`,
      },
      body: JSON.stringify(input),
    });
  } catch (error) {
    throw new NetworkError(error instanceof Error ? error.message : "Network unavailable");
  }
  if (!response.ok) throw new Error(`Report request failed: ${response.status}`);
  return response.json() as Promise<CreateReportResponse>;
}

async function flushQueue() {
  const queue = await readQueue();
  if (!queue.length) return;
  const remaining: QueuedReport[] = [];
  for (const queued of queue) {
    try { await post(queued.input, queued); } catch (error) {
      if (error instanceof NetworkError) remaining.push(queued);
    }
  }
  await writeQueue(remaining);
}

export const reportApi = {
  async create(input: CreateReportInput, options: CreateReportOptions): Promise<ReportResult> {
    if (process.env.EXPO_PUBLIC_USE_MOCKS === "true") {
      return { ...mockResponse, report: { ...mockResponse.report, client_id: input.client_id } };
    }
    if (!options.accessToken) throw new Error("Authentication is required to submit a report");
    await flushQueue();
    try {
      return await post(input, options);
    } catch (error) {
      if (!(error instanceof NetworkError)) throw error;
      const queue = await readQueue();
      await writeQueue([...queue, { input, ...options }]);
      return { queued: true, report: null, incident: null };
    }
  },

  async getStoredAccessToken() { return AsyncStorage.getItem(ACCESS_TOKEN_KEY); },
};
