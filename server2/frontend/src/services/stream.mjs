// Streaming TextDecoder preserves UTF-8 across arbitrarily split network chunks.
export async function readSSE(response, receive) {
  if (!response.body) throw new Error('El navegador no admite streaming');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let ended = false;
  function consume(final = false) {
    buffer = buffer.replace(/\r\n/g, '\n');
    let index;
    while ((index = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      const data = block.split('\n').filter(l => l.startsWith('data:')).map(l => l.slice(5).trimStart()).join('\n');
      if (!data) continue;
      const event = JSON.parse(data);
      if (['done', 'error', 'cancelled'].includes(event.type)) ended = true;
      receive(event);
    }
    if (final && !ended) throw new Error('Conexión interrumpida; el historial conserva la respuesta parcial.');
  }
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, {stream: true});
      consume();
    }
    buffer += decoder.decode();
    consume(true);
  } finally { reader.releaseLock(); }
}
