import {test} from 'node:test'
import assert from 'node:assert/strict'
import {errorMessage} from '../src/services/errors.mjs'
test('errores de configuración explican la solución en español', () => {
  assert.match(errorMessage('not_configured',422),/Ajustes/)
  assert.match(errorMessage('api_key_missing',422),/Guardar configuración/)
  assert.match(errorMessage('credential_unavailable',503),/Windows/)
  assert.match(errorMessage([],422),/campos/)
})
