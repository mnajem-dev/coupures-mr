import type { Incident, User } from './api'

export type Action = 'in_progress' | 'resolved' | 'rejected'

const OPERATORS = { power: 'somelec', water: 'snde' }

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
