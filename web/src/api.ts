// Client du contrat d'API v1.0 (routes 2, 3, 4, 14, 23, 24).
// Sans VITE_API_URL, on lit les fausses données de docs/mocks/ (web/README.md).

export type Lang = 'fr' | 'ar'
export type Status = 'reported' | 'confirmed' | 'in_progress' | 'resolved' | 'rejected'
export type OutageType = 'power' | 'water'

export interface User {
  id: number
  phone: string
  full_name: string
  role: 'citizen' | 'agent' | 'moderator' | 'admin'
  operator: string | null
}

export interface Incident {
  id: number
  type: OutageType
  status: Status
  severity: 'low' | 'medium' | 'high'
  neighborhood: { id: number; name: string }
  reports_count: number
  still_out_count: number
  restored_count: number
  assigned_agent_id: number | null
  started_at: string
  estimated_end_at: string | null
  resolved_at: string | null
}

export interface Neighborhood {
  id: number
  name: string
}

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface IncidentFilters {
  status?: string
  type?: string
  neighborhood?: string
  page?: number
}

// Forme commune des erreurs du contrat : { error: { code, message, fields } }.
export class ApiError extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

const BASE = import.meta.env.VITE_API_URL as string | undefined
const ACCESS = 'access'
const REFRESH = 'refresh'

let lang: Lang = 'fr'
export const setApiLang = (value: Lang) => {
  lang = value
}

export const hasSession = () => localStorage.getItem(REFRESH) !== null
export const clearSession = () => {
  localStorage.removeItem(ACCESS)
  localStorage.removeItem(REFRESH)
}

async function call<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept-Language', lang)
  if (init.body) headers.set('Content-Type', 'application/json')
  const access = localStorage.getItem(ACCESS)
  if (access) headers.set('Authorization', `Bearer ${access}`)

  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, { ...init, headers })
  } catch {
    throw new ApiError('network', '')
  }
  if (response.ok) return response.json() as Promise<T>

  const body = await response.json().catch(() => null)
  const error = new ApiError(body?.error?.code ?? 'unknown', body?.error?.message ?? '')
  // Route 3 : jeton expiré → on rafraîchit puis on réessaie une seule fois.
  if (error.code === 'token_expired' && retry && (await refresh())) return call<T>(path, init, false)
  if (error.code === 'token_expired' || error.code === 'not_authenticated') clearSession()
  throw error
}

async function refresh(): Promise<boolean> {
  const token = localStorage.getItem(REFRESH)
  if (!token) return false
  try {
    localStorage.removeItem(ACCESS)
    const { access } = await call<{ access: string }>(
      '/auth/refresh/',
      { method: 'POST', body: JSON.stringify({ refresh: token }) },
      false,
    )
    localStorage.setItem(ACCESS, access)
    return true
  } catch {
    return false
  }
}

const mocks = {
  login: () => import('../../docs/mocks/auth_login.json'),
  incidents: () => import('../../docs/mocks/incidents.json'),
  neighborhoods: () => import('../../docs/mocks/neighborhoods.json'),
}

export async function login(phone: string, password: string): Promise<User> {
  const session = BASE
    ? await call<{ user: User; access: string; refresh: string }>('/auth/login/', {
        method: 'POST',
        body: JSON.stringify({ phone, password }),
      })
    : ((await mocks.login()).default as { user: User; access: string; refresh: string })
  localStorage.setItem(ACCESS, session.access)
  localStorage.setItem(REFRESH, session.refresh)
  return session.user
}

export async function me(): Promise<User> {
  if (!BASE) return ((await mocks.login()).default as { user: User }).user
  return call<User>('/auth/me/')
}

export async function listIncidents(filters: IncidentFilters): Promise<Page<Incident>> {
  if (!BASE) {
    const all = (await mocks.incidents()).default as Page<Incident>
    const results = all.results.filter(
      (i) =>
        (!filters.status || i.status === filters.status) &&
        (!filters.type || i.type === filters.type) &&
        (!filters.neighborhood || String(i.neighborhood.id) === filters.neighborhood),
    )
    return { count: results.length, next: null, previous: null, results }
  }
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) if (value) query.set(key, String(value))
  return call<Page<Incident>>(`/incidents/?${query}`)
}

export async function getIncident(id: number): Promise<Incident> {
  if (!BASE) {
    const found = ((await mocks.incidents()).default as Page<Incident>).results.find((i) => i.id === id)
    if (!found) throw new ApiError('not_found', '')
    return found
  }
  return call<Incident>(`/incidents/${id}/`)
}

export async function listNeighborhoods(): Promise<Neighborhood[]> {
  if (!BASE) return (await mocks.neighborhoods()).default as Neighborhood[]
  return call<Neighborhood[]>('/neighborhoods/')
}
