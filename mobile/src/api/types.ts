export type ReportType = "water" | "power";

export type CreateReportInput = {
  client_id: string;
  type: ReportType;
  lat?: number;
  lng?: number;
  neighborhood_id?: number;
  comment?: string;
  reported_at: string;
};

export type CreateReportResponse = {
  report: { id: number; client_id: string; status: string; incident_id: number | null };
  incident: { id: number; status: string; reports_count: number } | null;
};
