import { languageStore } from "@/src/i18n";
import { API_BASE_URL, authFetch, toApiError } from "../authFetch";
import { ApiError, type AccountApi } from "./types";

async function request<T>(method: string, path: string, options: { body?: object; auth?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json", "Accept-Language": languageStore.get() };
  if (options.body) headers["Content-Type"] = "application/json";
  const init = { method, headers, body: options.body && JSON.stringify(options.body) };

  let response: Response;
  try {
    response = await (options.auth ? authFetch(path, init) : fetch(`${API_BASE_URL}${path}`, init));
  } catch (error) {
    throw error instanceof ApiError ? error : new ApiError("network");
  }
  if (!response.ok) throw await toApiError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export const httpAccountApi: AccountApi = {
  register: (body) => request("POST", "/auth/register/", { body }),
  login: (body) => request("POST", "/auth/login/", { body }),
  getProfile: () => request("GET", "/auth/me/", { auth: true }),
  updateProfile: (body) => request("PATCH", "/auth/me/", { body, auth: true }),
  listNeighborhoods: () => request("GET", "/neighborhoods/"),
  listSubscriptions: () => request("GET", "/subscriptions/", { auth: true }),
  createSubscription: (body) => request("POST", "/subscriptions/", { body, auth: true }),
  updateSubscription: (id, body) => request("PATCH", `/subscriptions/${id}/`, { body, auth: true }),
  deleteSubscription: (id) => request("DELETE", `/subscriptions/${id}/`, { auth: true }),
};
