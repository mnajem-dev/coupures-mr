import assert from 'node:assert/strict'
import test from 'node:test'
import { allowedActions, canEditOutage, outageState } from '../src/actions.ts'

const somelec = { role: 'agent', operator: 'somelec' } as const
const moderator = { role: 'moderator', operator: null } as const
const admin = { role: 'admin', operator: null } as const

test("un agent n'agit que sur les incidents de son opérateur", () => {
  assert.deepEqual(allowedActions(somelec, { type: 'power', status: 'confirmed' }), ['in_progress'])
  assert.deepEqual(allowedActions(somelec, { type: 'power', status: 'in_progress' }), ['resolved'])
  assert.deepEqual(allowedActions(somelec, { type: 'power', status: 'reported' }), [])
  assert.deepEqual(allowedActions(somelec, { type: 'water', status: 'confirmed' }), [])
})

test('un modérateur peut seulement rejeter', () => {
  assert.deepEqual(allowedActions(moderator, { type: 'water', status: 'confirmed' }), ['rejected'])
})

test('un admin peut tout faire, sauf sur un incident fermé', () => {
  assert.deepEqual(allowedActions(admin, { type: 'water', status: 'confirmed' }), ['in_progress', 'rejected'])
  assert.deepEqual(allowedActions(admin, { type: 'power', status: 'resolved' }), [])
  assert.deepEqual(allowedActions(admin, { type: 'power', status: 'rejected' }), [])
})

test("une coupure programmée se modifie par son auteur ou un admin, jamais une fois annulée", () => {
  const outage = { created_by_id: 7, operator: 'somelec', is_cancelled: false }
  assert.equal(canEditOutage({ id: 7, ...somelec }, outage), true)
  assert.equal(canEditOutage({ id: 8, ...somelec }, outage), false)
  assert.equal(canEditOutage({ id: 7, role: 'agent', operator: 'snde' }, outage), false)
  assert.equal(canEditOutage({ id: 7, ...moderator }, outage), false)
  assert.equal(canEditOutage({ id: 1, ...admin }, outage), true)
  assert.equal(canEditOutage({ id: 1, ...admin }, { ...outage, is_cancelled: true }), false)
})

test('un citoyen ne peut rien faire', () => {
  assert.deepEqual(allowedActions({ role: 'citizen', operator: null }, { type: 'power', status: 'confirmed' }), [])
})

test("le statut d'une coupure programmée suit les dates, sauf si elle est annulée", () => {
  const outage = { is_cancelled: false, start_at: '2026-12-28T08:00:00Z', end_at: '2026-12-28T12:00:00Z' }
  assert.equal(outageState(outage, Date.parse('2026-12-28T07:59:00Z')), 'upcoming')
  assert.equal(outageState(outage, Date.parse('2026-12-28T08:00:00Z')), 'ongoing')
  assert.equal(outageState(outage, Date.parse('2026-12-28T12:00:00Z')), 'finished')
  assert.equal(outageState({ ...outage, is_cancelled: true }, Date.parse('2026-12-28T09:00:00Z')), 'cancelled')
})
