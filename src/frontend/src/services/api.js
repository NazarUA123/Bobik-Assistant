const API_BASE = 'http://127.0.0.1:8001'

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

export async function getWakeWord() {
  const res = await fetch(`${API_BASE}/voice/wake-word`)
  return res.json()
}

export async function setWakeWord(config) {
  const res = await fetch(`${API_BASE}/voice/wake-word`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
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

export async function setToolPermission(name, permission) {
  const res = await fetch(`${API_BASE}/tools/${name}/permission`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(permission),
  })
  return res.json()
}

export async function haConfigure(config) {
  const res = await fetch(`${API_BASE}/home-assistant/configure`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  })
  return res.json()
}

export async function haTest() {
  const res = await fetch(`${API_BASE}/home-assistant/test`)
  return res.json()
}

export async function haListEntities() {
  const res = await fetch(`${API_BASE}/home-assistant/entities`)
  return res.json()
}

export async function haTurnOn(entityId) {
  const res = await fetch(`${API_BASE}/home-assistant/entities/${entityId}/turn_on`, {
    method: 'POST',
  })
  return res.json()
}

export async function haTurnOff(entityId) {
  const res = await fetch(`${API_BASE}/home-assistant/entities/${entityId}/turn_off`, {
    method: 'POST',
  })
  return res.json()
}

export async function haToggle(entityId) {
  const res = await fetch(`${API_BASE}/home-assistant/entities/${entityId}/toggle`, {
    method: 'POST',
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
