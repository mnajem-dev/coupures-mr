export type ReportType = "water" | "power";
export type AppLanguage = "fr" | "ar";
export type IncidentStatus = "reported" | "confirmed" | "in_progress" | "resolved" | "rejected";
export type IncidentSeverity = "low" | "medium" | "high";

export type Incident = {
  id: number;
  type: ReportType;
  status: IncidentStatus;
  severity: IncidentSeverity;
  neighborhood: { id: number; name: string };
  reports_count: number;
  still_out_count: number;
  restored_count: number;
  assigned_agent_id: number | null;
  scheduled_outage_id: number | null;
  started_at: string;
  estimated_end_at: string | null;
  resolved_at: string | null;
  my_confirmation: "still_out" | "restored" | null;
};

export type IncidentMap = {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: { type: "Point"; coordinates: [number, number] };
    properties: {
      id: number;
      type: ReportType;
      status: IncidentStatus;
      severity: IncidentSeverity;
      reports_count: number;
      started_at: string;
    };
  }>;
};

export type CreateReportInput = {
  client_id: string;
  type: ReportType;
  lat?: number;
  lng?: number;
  neighborhood_id?: number;
  comment?: string;
  reported_at: string;
};

export type CreateReportOptions = { language: AppLanguage };

export type QueuedReportResponse = { queued: true; report: null; incident: null };

export type CreateReportResponse = {
  report: { id: number; client_id: string; status: string; incident_id: number | null };
  incident: { id: number; status: string; reports_count: number } | null;
};
