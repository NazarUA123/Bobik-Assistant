import test from 'node:test'
import assert from 'node:assert/strict'
import * as api from '../src/services/api.js'

test('proveedores y memoria rechazan errores HTTP con cuerpo JSON', async t => {
  t.mock.method(globalThis, 'fetch', async () => Response.json({ detail: 'Conflicto' }, { status: 409 }))
  for (const request of [
    () => api.listProviders(),
    () => api.addProvider({ name: 'local' }),
    () => api.deleteProvider('local'),
    () => api.listMemory(),
    () => api.getMemory('nota'),
    () => api.setMemory('nota', 'texto'),
    () => api.deleteMemory('nota'),
  ]) {
    await assert.rejects(request, /Conflicto/)
  }
})

test('los nombres y claves se conservan como un segmento de la URL', async t => {
  const routes = []
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    routes.push([options?.method || 'GET', url])
    return Response.json({ ok: true })
  })
  const key = 'A#B?C%'
  await api.deleteProvider(key)
  await api.getMemory(key)
  await api.setMemory(key, 'texto')
  await api.deleteMemory(key)
  assert.deepEqual(routes, [
    ['DELETE', '/api/providers/A%23B%3FC%25'],
    ['GET', '/api/memory/A%23B%3FC%25'],
    ['POST', '/api/memory/A%23B%3FC%25'],
    ['DELETE', '/api/memory/A%23B%3FC%25'],
  ])
})
