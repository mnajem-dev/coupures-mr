import { languageStore } from "@/src/i18n";
import { expireSession, sessionStore } from "@/src/session";
import { ApiError, apiErrorCodes, type AccountApi } from "./types";

const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

async function toApiError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null);
  const code = apiErrorCodes.find((known) => known === body?.error?.code) ?? "unknown";
  const fields = Object.entries(body?.error?.fields ?? {}).map(([name, reason]) => [
    name,
    Array.isArray(reason) ? reason.join(" ") : String(reason),
  ]);
  return new ApiError(code, Object.fromEntries(fields));
}

async function request<T>(method: string, path: string, options: { body?: object; auth?: boolean } = {}): Promise<T> {
  const access = options.auth ? sessionStore.get()?.access : undefined;
  const headers: Record<string, string> = { Accept: "application/json", "Accept-Language": languageStore.get() };
  if (options.body) headers["Content-Type"] = "application/json";
  if (access) headers.Authorization = `Bearer ${access}`;

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: options.body && JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError("network");
  }
  if (!response.ok) {
    // Sans rafraîchissement du jeton (issue #19), une session refusée renvoie à la connexion.
    // La comparaison ignore la réponse tardive d'une session déjà remplacée.
    if (response.status === 401 && access && access === sessionStore.get()?.access) expireSession();
    throw await toApiError(response);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export const httpAccountApi: AccountApi = {
  register: (body) => request("POST", "/auth/register/", { body }),
  login: (body) => request("POST", "/auth/login/", { body }),
  updateProfile: (body) => request("PATCH", "/auth/me/", { body, auth: true }),
  listNeighborhoods: () => request("GET", "/neighborhoods/"),
  listSubscriptions: () => request("GET", "/subscriptions/", { auth: true }),
  createSubscription: (body) => request("POST", "/subscriptions/", { body, auth: true }),
  updateSubscription: (id, body) => request("PATCH", `/subscriptions/${id}/`, { body, auth: true }),
  deleteSubscription: (id) => request("DELETE", `/subscriptions/${id}/`, { auth: true }),
};
