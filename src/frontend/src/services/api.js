const API_BASE = '/api'

export async function health() {
  const res = await fetch(`${API_BASE}/health`)
  return res.json()
}

export async function setup() {
  const res = await fetch(`${API_BASE}/setup`)
  return res.json()
}

export async function saveConfig(config) {
  const res = await fetch(`${API_BASE}/setup/save`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  })
  return res.json()
}

export async function listProviders() {
  const res = await fetch(`${API_BASE}/providers`)
  return res.json()
}

export async function addProvider(provider) {
  const res = await fetch(`${API_BASE}/providers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(provider),
  })
  return res.json()
}

export async function testProvider(provider) {
  const res = await fetch(`${API_BASE}/providers/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(provider),
  })
  return res.json()
}

export async function deleteProvider(name) {
  const res = await fetch(`${API_BASE}/providers/${name}`, {
    method: 'DELETE',
  })
  return res.json()
}

export async function chat(messages, sessionId = 'default', temperature = 0.7, maxTokens = null) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages,
      session_id: sessionId,
      temperature,
      max_tokens: maxTokens,
    }),
  })
  return res
}

export async function getHistory(sessionId = 'default') {
  const res = await fetch(`${API_BASE}/chat/history?session_id=${encodeURIComponent(sessionId)}`)
  return res.json()
}

export async function resetChat(sessionId = 'default') {
  const res = await fetch(`${API_BASE}/chat/reset`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId }),
  })
  return res.json()
}

export async function listMemory() {
  const res = await fetch(`${API_BASE}/memory`)
  return res.json()
}

export async function getMemory(key) {
  const res = await fetch(`${API_BASE}/memory/${key}`)
  return res.json()
}

export async function setMemory(key, value) {
  const res = await fetch(`${API_BASE}/memory/${key}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value }),
  })
  return res.json()
}

export async function deleteMemory(key) {
  const res = await fetch(`${API_BASE}/memory/${key}`, {
    method: 'DELETE',
  })
  return res.json()
}

export async function systemInfo() {
  const res = await fetch(`${API_BASE}/system/info`)
  return res.json()
}

export async function systemDiagnostic() {
  const res = await fetch(`${API_BASE}/system/diagnostic`)
  return res.json()
}

export async function listTools() {
  const res = await fetch(`${API_BASE}/tools`)
  return res.json()
}

export async function executeTool(name, params = {}) {
  const res = await fetch(`${API_BASE}/tools/${name}/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  })
  return res.json()
}

export async function nimListModels(endpoint, apiKey) {
  const res = await fetch(`${API_BASE}/nim/models`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ endpoint, api_key: apiKey }),
  })
  return res.json()
}

export async function ollamaListModels(endpoint) {
  const res = await fetch(`${API_BASE}/providers/ollama/models`)
  return res.json()
}

export async function ollamaPullModel(endpoint, model) {
  const res = await fetch(`${API_BASE}/providers/ollama/pull`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: model }),
  })
  return res.json()
}

export async function synthesizeTTS(text, voice = 'en-us-amy', sampleRate = 22050) {
  const res = await fetch(`${API_BASE}/voice/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, voice, sample_rate: sampleRate }),
  })
  return res.blob()
}

export async function transcribeSTT(audioBase64, language = 'es') {
  const res = await fetch(`${API_BASE}/voice/stt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ audio_base64: audioBase64, language }),
  })
  return res.json()
}
