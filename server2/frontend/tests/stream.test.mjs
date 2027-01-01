import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readSSE} from '../src/services/stream.mjs'

test('SSE conserva UTF-8, eventos y líneas fragmentadas byte a byte', async () => {
 const value = 'event: delta\r\ndata: {"type":"delta","text":"¡Sí!\\nEspañol 🐈"}\r\n\r\ndata: {"type":"done"}\r\n\r\n';
 const bytes = new TextEncoder().encode(value);
 const stream = new ReadableStream({start(c){for(const b of bytes)c.enqueue(new Uint8Array([b]));c.close()}});
 const result = []; await readSSE(new Response(stream), e => result.push(e));
 assert.equal(result[0].text, '¡Sí!\nEspañol 🐈'); assert.equal(result[1].type,'done');
});
test('desconexión sin evento terminal se detecta para recuperar historial', async () => {
 await assert.rejects(readSSE(new Response('data: {"type":"delta","text":"parcial"}\n\n'),()=>{}),/interrumpida/);
});
