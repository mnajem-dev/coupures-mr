// Client du contrat d'API v1.1.1 (routes 2, 3, 4, 14, 19, 23, 24, 27 à 35).
// Sans VITE_API_URL, on lit les fausses données de docs/mocks/ (web/README.md).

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

// Route 19 : GeoJSON, donc coordonnées dans l'ordre lng, lat.
export interface MapFeature {
  geometry: { coordinates: [number, number] }
  properties: Pick<Incident, 'id' | 'type' | 'status' | 'severity' | 'reports_count' | 'started_at'>
}

export type ReportStatus = 'pending' | 'attached' | 'rejected'

export interface Author {
  id: number
  full_name: string
  reliability: number
  is_blocked: boolean
}

export interface Report {
  id: number
  type: OutageType
  neighborhood: { id: number; name: string }
  incident_id: number | null
  photo: string | null
  comment: string
  status: ReportStatus
  rejection_reason: string | null
  reported_at: string
  author: Author
}

export interface ScheduledOutage {
  id: number
  operator: string
  type: OutageType
  title: string
  description: string
  neighborhoods: { id: number; name: string }[]
  start_at: string
  end_at: string
  created_by_id: number
  is_cancelled: boolean
}

export interface ScheduledOutageInput {
  operator?: string
  type: OutageType
  title: string
  description: string
  neighborhood_ids: number[]
  start_at: string
  end_at: string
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

export interface ReportFilters {
  status?: string
  suspect?: string
  page?: number
}

export interface ScheduledOutageFilters {
  from?: string
  to?: string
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

export const hasSession = () => localStorage.getItem(REFRESH) !== null
export const clearSession = () => {
  localStorage.removeItem(ACCESS)
  localStorage.removeItem(REFRESH)
}

async function call<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept-Language', 'fr')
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
  // En 400, message dit seulement « Données invalides. » : le détail est dans fields.
  const details = Object.values(body?.error?.fields ?? {}).flat().filter((d) => typeof d === 'string').join(' ')
  const error = new ApiError(body?.error?.code ?? 'unknown', details || (body?.error?.message ?? ''))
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
  map: () => import('../../docs/mocks/incidents_map.geojson?raw'),
  outages: () => import('../../docs/mocks/scheduled_outages.json'),
  moderation: () => import('../../docs/mocks/moderation.json'),
}

// Le mock de connexion est un citoyen : on le passe admin pour voir tous les écrans sans backend.
const mockUser = async () => ({ ...((await mocks.login()).default as { user: User }).user, role: 'admin' }) as User
const mockReports = async () => (await mocks.moderation()).default.reports.response.results as Report[]

// Modifié sur place : sans backend, une coupure créée ou annulée reste visible jusqu'au rechargement.
const mockOutages = async () => (await mocks.outages()).default.results as ScheduledOutage[]
const mockOutage = async ({ neighborhood_ids, ...input }: ScheduledOutageInput) => ({
  ...input,
  operator: input.operator ?? '',
  neighborhoods: (await listNeighborhoods()).filter((n) => neighborhood_ids.includes(n.id)),
})

const queryOf = (filters: object) => {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) if (value) query.set(key, String(value))
  return query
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
  return BASE ? session.user : mockUser()
}

export async function me(): Promise<User> {
  if (!BASE) return mockUser()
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
  return call<Page<Incident>>(`/incidents/?${queryOf(filters)}`)
}

export async function getIncident(id: number): Promise<Incident> {
  if (!BASE) {
    const found = ((await mocks.incidents()).default as Page<Incident>).results.find((i) => i.id === id)
    if (!found) throw new ApiError('not_found', '')
    return found
  }
  return call<Incident>(`/incidents/${id}/`)
}

export async function setIncidentStatus(id: number, status: Status, note: string): Promise<Incident> {
  if (!BASE) return { ...(await getIncident(id)), status }
  return call<Incident>(`/incidents/${id}/status/`, { method: 'PATCH', body: JSON.stringify({ status, note }) })
}

export async function listMapIncidents(type: string): Promise<MapFeature[]> {
  if (!BASE) {
    const all = JSON.parse((await mocks.map()).default) as { features: MapFeature[] }
    return all.features.filter((f) => !type || f.properties.type === type)
  }
  return (await call<{ features: MapFeature[] }>(`/incidents/map/?${queryOf({ type })}`)).features
}

export async function listReports(filters: ReportFilters): Promise<Page<Report>> {
  if (!BASE) {
    const results = (await mockReports()).filter(
      (r) => (!filters.status || r.status === filters.status) && (!filters.suspect || r.author.reliability < 0.5),
    )
    return { count: results.length, next: null, previous: null, results }
  }
  return call<Page<Report>>(`/moderation/reports/?${queryOf(filters)}`)
}

export async function rejectReport(id: number, reason: string): Promise<Report> {
  if (!BASE) {
    const report = (await mockReports()).find((r) => r.id === id)!
    return { ...report, status: 'rejected', rejection_reason: reason }
  }
  return call<Report>(`/moderation/reports/${id}/reject/`, { method: 'POST', body: JSON.stringify({ reason }) })
}

export async function blockUser(id: number, reason: string): Promise<Author> {
  if (!BASE) return { ...(await mockReports()).find((r) => r.author.id === id)!.author, is_blocked: true }
  return call<Author>(`/moderation/users/${id}/block/`, { method: 'POST', body: JSON.stringify({ reason }) })
}

export async function listScheduledOutages(filters: ScheduledOutageFilters): Promise<Page<ScheduledOutage>> {
  if (!BASE) {
    const results = (await mockOutages()).filter(
      (o) =>
        (!filters.type || o.type === filters.type) &&
        (!filters.neighborhood || o.neighborhoods.some((n) => String(n.id) === filters.neighborhood)) &&
        (!filters.from || o.end_at.slice(0, 10) >= filters.from) &&
        (!filters.to || o.start_at.slice(0, 10) <= filters.to),
    )
    return { count: results.length, next: null, previous: null, results }
  }
  return call<Page<ScheduledOutage>>(`/scheduled-outages/?${queryOf(filters)}`)
}

export async function getScheduledOutage(id: number): Promise<ScheduledOutage> {
  if (!BASE) {
    const found = (await mockOutages()).find((o) => o.id === id)
    if (!found) throw new ApiError('not_found', '')
    return found
  }
  return call<ScheduledOutage>(`/scheduled-outages/${id}/`)
}

export async function createScheduledOutage(input: ScheduledOutageInput): Promise<ScheduledOutage> {
  if (!BASE) {
    const all = await mockOutages()
    const id = Math.max(...all.map((o) => o.id)) + 1
    const outage = { ...(await mockOutage(input)), id, created_by_id: (await mockUser()).id, is_cancelled: false }
    all.push(outage)
    return outage
  }
  return call<ScheduledOutage>('/scheduled-outages/', { method: 'POST', body: JSON.stringify(input) })
}

export async function updateScheduledOutage(id: number, input: ScheduledOutageInput): Promise<ScheduledOutage> {
  if (!BASE) return Object.assign(await getScheduledOutage(id), await mockOutage(input))
  return call<ScheduledOutage>(`/scheduled-outages/${id}/`, { method: 'PATCH', body: JSON.stringify(input) })
}

export async function cancelScheduledOutage(id: number): Promise<ScheduledOutage> {
  if (!BASE) return Object.assign(await getScheduledOutage(id), { is_cancelled: true })
  return call<ScheduledOutage>(`/scheduled-outages/${id}/cancel/`, { method: 'POST' })
}

export async function listNeighborhoods(): Promise<Neighborhood[]> {
  if (!BASE) return (await mocks.neighborhoods()).default as Neighborhood[]
  return call<Neighborhood[]>('/neighborhoods/')
}
