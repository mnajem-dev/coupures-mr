import type { CreateReportInput, CreateReportResponse } from "./types";
import mockResponse from "./mocks/report_create.json";

const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export const reportApi = {
  async create(input: CreateReportInput): Promise<CreateReportResponse> {
    if (process.env.EXPO_PUBLIC_USE_MOCKS === "true") {
      return { ...mockResponse, report: { ...mockResponse.report, client_id: input.client_id } };
    }
    const response = await fetch(`${API_BASE_URL}/reports/`, {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json", "Accept-Language": "fr" },
      body: JSON.stringify(input),
    });
    if (!response.ok) throw new Error(`Report request failed: ${response.status}`);
    return response.json() as Promise<CreateReportResponse>;
  },
};
