import test from 'node:test'
import assert from 'node:assert/strict'
import { chatText } from '../src/services/api.js'

test('recompone eventos, saltos de línea y caracteres UTF-8 divididos', async () => {
  const wire = new TextEncoder().encode('data: {"text":"Ho"}\n\ndata: {"text":"la\\n🐱"}\n\n')
  const response = new Response(new ReadableStream({ start(controller) {
    for (const byte of wire) controller.enqueue(Uint8Array.of(byte))
    controller.close()
  } }))
  let result = ''
  for await (const part of chatText(response)) result += part
  assert.equal(result, 'Hola\n🐱')
})
