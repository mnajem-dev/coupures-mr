import type { AppLanguage, ReportType } from "@/src/api/types";

// Formes de docs/api-contract.md v1.0, routes 1, 2, 4, 5, 8 à 11 et 14.

export type User = {
  id: number;
  phone: string;
  full_name: string;
  role: "citizen" | "agent" | "moderator" | "admin";
  operator: "somelec" | "snde" | null;
  language: AppLanguage;
  reliability: number;
  is_blocked: boolean;
  created_at: string;
};

export type Session = { user: User; access: string; refresh: string };

export type LoginInput = { phone: string; password: string };
export type RegisterInput = LoginInput & { full_name: string; language: AppLanguage };
export type ProfileInput = { full_name: string; language: AppLanguage };

export type Neighborhood = {
  id: number;
  name: string;
  moughataa: string;
  city: string;
  center: { lat: number; lng: number };
};

export type SubscriptionTypes = ReportType | "both";
export type SubscriptionSettings = { types: SubscriptionTypes; notify_end: boolean };
export type Subscription = SubscriptionSettings & {
  id: number;
  neighborhood: { id: number; name: string };
};

export type AccountApi = {
  register(input: RegisterInput): Promise<Session>;
  login(input: LoginInput): Promise<Session>;
  getProfile(): Promise<User>;
  updateProfile(input: ProfileInput): Promise<User>;
  listNeighborhoods(): Promise<Neighborhood[]>;
  listSubscriptions(): Promise<Subscription[]>;
  createSubscription(input: SubscriptionSettings & { neighborhood_id: number }): Promise<Subscription>;
  updateSubscription(id: number, input: SubscriptionSettings): Promise<Subscription>;
  deleteSubscription(id: number): Promise<void>;
};

/** Valeurs de `code` que ces routes peuvent renvoyer, plus deux cas propres au téléphone. */
export const apiErrorCodes = [
  "validation_error",
  "not_authenticated",
  "token_expired",
  "forbidden",
  "account_blocked",
  "not_found",
  "duplicate",
  "rate_limited",
  "network",
  "unknown",
] as const;
export type ApiErrorCode = (typeof apiErrorCodes)[number];

export class ApiError extends Error {
  constructor(
    readonly code: ApiErrorCode,
    /** Message du serveur par champ, déjà dans la langue d'Accept-Language. */
    readonly fields: Record<string, string> = {},
  ) {
    super(code);
  }
}
