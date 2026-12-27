import { languageStore } from "@/src/i18n";
import { expireSession, isCurrentSession, sessionStore, updateSession } from "@/src/session";
import { ApiError, apiErrorCodes, type ApiErrorCode, type Session } from "./account/types";

export const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

const REFRESH_TIMEOUT_MS = 15_000;
/** Réponses de la route 3 qui condamnent le jeton. Une panne ou un compte bloqué garde la session. */
const refusedCodes: ApiErrorCode[] = ["token_expired", "not_authenticated"];

type Request = { method: string; headers: Record<string, string>; body?: string };

export async function toApiError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null);
  const code = apiErrorCodes.find((known) => known === body?.error?.code) ?? "unknown";
  const fields = Object.entries(body?.error?.fields ?? {}).map(([name, reason]) => [
    name,
    Array.isArray(reason) ? reason.join(" ") : String(reason),
  ]);
  return new ApiError(code, Object.fromEntries(fields));
}

/** Route 3. Renvoie null si le jeton est refusé pour de bon ; lève une ApiError si le serveur n'a pas pu trancher. */
async function requestAccess(refresh: string): Promise<string | null> {
  const controller = new AbortController();
  // Toutes les requêtes en 401 attendent cette réponse : elle ne doit pas rester en suspens.
  const timeout = setTimeout(() => controller.abort(), REFRESH_TIMEOUT_MS);
  try {
    const response = await fetch(`${API_BASE_URL}/auth/refresh/`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "Accept-Language": languageStore.get(),
      },
      body: JSON.stringify({ refresh }),
      signal: controller.signal,
    }).catch(() => {
      throw new ApiError("network");
    });
    if (!response.ok) {
      const error = await toApiError(response);
      if (refusedCodes.includes(error.code)) return null;
      throw error;
    }
    const body = await response.json().catch(() => null);
    if (typeof body?.access !== "string" || !body.access) throw new ApiError("unknown");
    return body.access;
  } finally {
    clearTimeout(timeout);
  }
}

let pending: { refresh: string; access: Promise<string | null> } | null = null;

/** Un seul rafraîchissement à la fois, partagé par toutes les requêtes de la session. */
function sharedAccess(refresh: string): Promise<string | null> {
  if (pending?.refresh === refresh) return pending.access;
  const current = {
    refresh,
    access: requestAccess(refresh).finally(() => {
      if (pending === current) pending = null;
    }),
  };
  pending = current;
  return current.access;
}

/** Jeton à utiliser pour réessayer, ou null si la requête ne doit pas être rejouée. */
async function renewAccess(session: Session): Promise<string | null> {
  // Déconnexion ou autre compte entre-temps : ne rien rejouer, ne rien effacer.
  if (!isCurrentSession(session)) return null;
  const known = sessionStore.get()!.access;
  if (known !== session.access) return known;

  const access = await sharedAccess(session.refresh);
  if (!isCurrentSession(session)) return null;
  if (!access) {
    expireSession();
    return null;
  }
  if (sessionStore.get()!.access !== access) updateSession({ access });
  return access;
}

/** Appel authentifié : sur un 401, rafraîchit le jeton puis réessaie une seule fois (contrat v1.0). */
export async function authFetch(path: string, request: Request): Promise<Response> {
  const session = sessionStore.get();
  const send = (access?: string) =>
    fetch(`${API_BASE_URL}${path}`, {
      ...request,
      headers: access ? { ...request.headers, Authorization: `Bearer ${access}` } : request.headers,
    });

  const response = await send(session?.access);
  if (response.status !== 401 || !session) return response;
  const access = await renewAccess(session);
  return access ? send(access) : response;
}
