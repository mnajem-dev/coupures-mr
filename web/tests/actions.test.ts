import assert from 'node:assert/strict'
import test from 'node:test'
import { allowedActions } from '../src/actions.ts'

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

test('un citoyen ne peut rien faire', () => {
  assert.deepEqual(allowedActions({ role: 'citizen', operator: null }, { type: 'power', status: 'confirmed' }), [])
})
