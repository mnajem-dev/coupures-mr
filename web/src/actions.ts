import type { Incident, ScheduledOutage, User } from './api'

export type Action = 'in_progress' | 'resolved' | 'rejected'

export const OPERATORS = { power: 'somelec', water: 'snde' }

// Route 27 : mêmes règles que backend/apps/incidents/status_views.py, pour ne montrer que les boutons permis.
export function allowedActions(user: Pick<User, 'role' | 'operator'>, incident: Pick<Incident, 'type' | 'status'>): Action[] {
  const actions: Action[] = []
  const operates = user.role === 'admin' || (user.role === 'agent' && user.operator === OPERATORS[incident.type])
  if (operates && incident.status === 'confirmed') actions.push('in_progress')
  if (operates && incident.status === 'in_progress') actions.push('resolved')
  const moderates = user.role === 'admin' || user.role === 'moderator'
  if (moderates && incident.status !== 'resolved' && incident.status !== 'rejected') actions.push('rejected')
  return actions
}

// Routes 30 à 32 : mêmes règles que backend/apps/incidents/scheduled_views.py.
export const canPublishOutages = (user: Pick<User, 'role'>) => user.role === 'agent' || user.role === 'admin'

export function canEditOutage(
  user: Pick<User, 'id' | 'role' | 'operator'>,
  outage: Pick<ScheduledOutage, 'created_by_id' | 'operator' | 'is_cancelled'>,
): boolean {
  if (outage.is_cancelled) return false
  if (user.role === 'admin') return true
  return user.role === 'agent' && user.id === outage.created_by_id && user.operator === outage.operator
}

// L'API ne donne que is_cancelled : le reste se déduit des dates.
export function outageState(outage: Pick<ScheduledOutage, 'is_cancelled' | 'start_at' | 'end_at'>, now = Date.now()) {
  if (outage.is_cancelled) return 'cancelled'
  if (Date.parse(outage.end_at) <= now) return 'finished'
  return Date.parse(outage.start_at) <= now ? 'ongoing' : 'upcoming'
}
