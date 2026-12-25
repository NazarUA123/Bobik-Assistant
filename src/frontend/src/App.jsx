import { useState, useEffect, useRef } from 'react'
import {
  Plus, PlusCircle, Mic, Volume2, Settings, Bot, Monitor, Shield, 
  Database, History, Wifi, AlertTriangle, CheckCircle, X, 
  Play, Save, Copy, Send, LayoutDashboard, Trash2, Edit3, 
  Globe, Brain, MicOff, VolumeX, Smartphone, Terminal, Cpu, 
  HardDrive, Wifi as WifiIcon, Lock, Key, Command
} from 'lucide-react'
import * as api from './services/api'

// ---------- Componentes pequeños ----------

function Button({ children, className = '', onClick, type = 'button', disabled }) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center rounded-md border border-transparent bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none transition ${className}`}
    >
      {children}
    </button>
  )
}

function Input({ id, label, type = 'text', value, onChange, placeholder, className = '' }) {
  return (
    <div className="mb-4">
      <label htmlFor={id} className="block text-sm font-medium text-gray-700 mb-1">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value || ''}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder || ''}
        className={`block w-full rounded-md border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:ring-indigo-500 border ${className}`}
      />
    </div>
  )
}

function Card({ children, className = '' }) {
  return (
    <div className={`bg-white rounded-xl border border-gray-200 shadow-sm p-6 ${className}`}>
      {children}
    </div>
  )
}

function Badge({ children, variant = 'default' }) {
  const variants = {
    default: 'bg-indigo-100 text-indigo-700',
    success: 'bg-green-100 text-green-700',
    warning: 'bg-yellow-100 text-yellow-700',
    error: 'bg-red-100 text-red-700',
    gray: 'bg-gray-100 text-gray-700',
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${variants[variant]}`}>
      {children}
    </span>
  )
}

// ---------- Página: Setup Wizard (NVIDIA NIM) ----------

function SetupWizard({ onComplete }) {
  const [step, setStep] = useState(1)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [models, setModels] = useState([])
  const [selectedModel, setSelectedModel] = useState('')
  const [form, setForm] = useState({
    provider_type: 'nvidia_nim',
    name: 'NVIDIA NIM',
    display_name: 'NVIDIA NIM',
    endpoint: 'https://integrate.api.nvidia.com/v1',
    api_key: '',
    model: '',
    temperature: 0.7,
    max_tokens: 1024,
    active: true,
  })

  async function testConnection() {
    if (!form.endpoint || !form.api_key) {
      setMessage('❌ Completa la URL y la API Key')
      return
    }
    setLoading(true)
    try {
      const res = await api.nimListModels(form.endpoint, form.api_key)
      if (res.models && res.models.length > 0) {
        setModels(res.models)
        setSelectedModel(res.models[0].id)
        setMessage(`✅ Conexión exitosa - ${res.models.length} modelos disponibles`)
        setStep(2)
      } else {
        setMessage('⚠️ Conexión OK pero no se encontraron modelos')
      }
    } catch (e) {
      setMessage(`❌ Error: ${e.message || 'No se pudo conectar'}`)
    } finally {
      setLoading(false)
    }
  }

  async function finish() {
    if (!form.api_key || !selectedModel) {
      setMessage('❌ Completa la API Key y selecciona un modelo')
      return
    }
    setLoading(true)
    try {
      await api.saveConfig({
        ollama_url: form.endpoint,
        ollama_model: selectedModel,
        gpu_selection: 0,
        providers: [
          {
            name: form.name,
            display_name: form.display_name,
            provider_type: form.provider_type,
            endpoint: form.endpoint,
            api_key: form.api_key,
            model: selectedModel,
            temperature: form.temperature,
            max_tokens: form.max_tokens,
            active: form.active,
          },
        ],
        voice_config: {
          stt_model: 'vosk-model-es-0.22',
          tts_voice: 'en-us-amy',
          vad_aggressiveness: 3,
          wake_word_sensitivity: 0.5,
        },
      })
      onComplete()
    } catch (e) {
      setMessage('❌ Error guardando configuración')
    } finally {
      setLoading(false)
    }
  }

  const progress = step === 1 ? 40 : 80

  return (
    <Card className="max-w-2xl mx-auto mt-8">
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-2">
          <Globe className="text-indigo-600 w-5 h-5" />
          <h1 className="text-2xl font-bold text-gray-900">Configuración de NVIDIA NIM</h1>
        </div>
        <p className="text-gray-600 mt-1">Conecta con los modelos de IA de NVIDIA en la nube</p>
      </div>

      <div className="w-full bg-gray-200 rounded-full h-2 mb-6">
        <div className={`bg-indigo-600 h-2 rounded-full transition-all duration-300`} style={{ width: `${progress}%` }} />
      </div>

      {/* Paso 1: Credenciales */}
      {step === 1 && (
        <>
          <h2 className="text-lg font-semibold mb-4">Paso 1 de 2: Credenciales de NVIDIA</h2>
          <div className="p-6 border rounded-lg bg-gray-50">
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-1">URL del Endpoint</label>
              <input
                id="nim-endpoint"
                type="text"
                value={form.endpoint}
                onChange={(e) => setForm({ ...form, endpoint: e.target.value })}
                placeholder="https://integrate.api.nvidia.com/v1"
                className="block w-full rounded-md border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:ring-indigo-500 border"
              />
              <p className="text-xs text-gray-500 mt-1">Ejemplo: https://integrate.api.nvidia.com/v1</p>
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-1">API Key</label>
              <input
                id="nim-api-key"
                type="password"
                value={form.api_key}
                onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                placeholder="nvapi-..."
                className="block w-full rounded-md border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:ring-indigo-500 border"
              />
              <p className="text-xs text-gray-500 mt-1">Obtén tu clave en build.nvidia.com/settings/api-keys</p>
            </div>
            <Button onClick={testConnection} disabled={loading || !form.api_key} className="w-full">
              {loading ? 'Probando conexión...' : 'Probar conexión y listar modelos'}
            </Button>
            {message && (
              <p className={`mt-3 text-sm ${message.includes('✅') ? 'text-green-600' : 'text-red-600'}`}>
                {message}
              </p>
            )}
          </div>
          <div className="flex justify-end mt-6">
            <Button onClick={() => setStep(2)} disabled={models.length === 0} className="bg-indigo-600 text-white">
              Seleccionar modelo →
            </Button>
          </div>
        </>
      )}

      {/* Paso 2: Seleccionar Modelo */}
      {step === 2 && (
        <>
          <h2 className="text-lg font-semibold mb-4">Paso 2 de 2: Seleccionar Modelo</h2>
          <div className="p-6 border rounded-lg bg-gray-50">
            <p className="text-sm text-gray-600 mb-4">Elige el modelo de NVIDIA NIM que quieres usar:</p>
            <div className="space-y-2">
              {models.map((m) => (
                <div
                  key={m.id}
                  className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer ${selectedModel === m.id ? 'bg-indigo-50 border-indigo-200 text-indigo-900' : 'bg-white border-gray-200 hover:bg-gray-100'}`}
                  onClick={() => setSelectedModel(m.id)}
                >
                  <input
                    type="radio"
                    name="nim-model"
                    checked={selectedModel === m.id}
                    onChange={() => setSelectedModel(m.id)}
                    className="w-4 h-4 text-indigo-600"
                  />
                  <div>
                    <div className="font-medium text-gray-900">{m.id}</div>
                    <div className="text-xs text-gray-500">Propietario: {m.owned_by || 'nvidia'} • {m.object || 'model'}</div>
                  </div>
                </div>
              ))}
              {models.length === 0 && (
                <p className="text-gray-500 text-center py-8">No hay modelos disponibles</p>
              )}
            </div>
          </div>
          <div className="flex justify-between mt-6">
            <Button onClick={() => setStep(1)} className="bg-gray-200 text-gray-700">
              ← Cambiar credenciales
            </Button>
            <Button onClick={finish} disabled={!selectedModel || loading} className="bg-indigo-600 text-white">
              {loading ? 'Guardando...' : 'Comenzar a usar BOBIK'}
            </Button>
          </div>
        </>
      )}
    </Card>
  )
}

// ---------- Página: Chat ----------

function ChatPage() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState('default')
  const [providers, setProviders] = useState([])
  const [activeProvider, setActiveProvider] = useState('ollama')
  const [voiceEnabled, setVoiceEnabled] = useState(false)
  const [ttsEnabled, setTtsEnabled] = useState(false)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    loadProviders()
    loadHistory()
  }, [])

  function scrollToBottom() {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  async function loadProviders() {
    try {
      const data = await api.listProviders()
      setProviders(data)
      const active = data.find((p) => p.active)
      if (active) setActiveProvider(active.name)
    } catch (e) {
      console.error('Error cargando proveedores', e)
    }
  }

  async function loadHistory() {
    try {
      const data = await api.getHistory(sessionId)
      setMessages(data)
      scrollToBottom()
    } catch (e) {
      console.error('Error cargando historial', e)
    }
  }

  const [streaming, setStreaming] = useState(false)
  const [connectionError, setConnectionError] = useState('')

  async function sendMessage(e) {
    e.preventDefault()
    if (!input.trim()) return

    const userMsg = { role: 'user', content: input }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)
    setStreaming(false)
    setConnectionError('')
    scrollToBottom()

    try {
      const res = await api.chat(
        [...messages, userMsg],
        sessionId,
        0.7,
        null
      )
      if (!res.ok) throw new Error(`Error del servidor: ${res.status}`)

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let assistantText = ''
      let firstChunkReceived = false
      let chunkTimeout = null

      setMessages((prev) => [...prev, { role: 'assistant', content: '', id: Date.now() }])

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const chunk = decoder.decode(value, { stream: true })
        const lines = chunk.split('\n')
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const content = line.slice(6)
            assistantText += content
            if (!firstChunkReceived && content.trim()) {
              firstChunkReceived = true
              setStreaming(true)
              if (chunkTimeout) clearTimeout(chunkTimeout)
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.role === 'assistant' && m.id === Date.now() - 1 ? { ...m, content: assistantText } : m
              )
            )
            scrollToBottom()
          }
        }
      }

      setStreaming(false)

      // Si no se recibió ningún contenido, mostrar error
      if (!assistantText.trim() && !firstChunkReceived) {
        setMessages((prev) =>
          prev.map((m) =>
            m.role === 'assistant' && m.id === Date.now() - 1
              ? { ...m, content: '❌ No se recibió respuesta de BOBIK. Verifica que Ollama esté ejecutándose y el modelo esté cargado.' }
              : m
          )
        )
      }

      setMessages((prev) =>
        prev.map((m) =>
          m.role === 'assistant' && m.content === assistantText
            ? { ...m, id: Date.now() }
            : m
        )
      )

      // Auto-TTS si está habilitado
      if (ttsEnabled && assistantText.trim()) {
        try {
          const blob = await api.synthesizeTTS(assistantText)
          const url = URL.createObjectURL(blob)
          const audio = new Audio(url)
          audio.play()
        } catch (e) {
          console.error('TTS error', e)
        }
      }
    } catch (err) {
      setStreaming(false)
      setConnectionError(err.message)
      setMessages((prev) => [...prev, { role: 'assistant', content: `❌ Error: ${err.message}` }])
    } finally {
      setLoading(false)
      scrollToBottom()
    }
  }

  async function toggleMic() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mediaRecorder = new MediaRecorder(stream)
      const chunks = []
      mediaRecorder.ondataavailable = (e) => chunks.push(e.data)
      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop())
        const blob = new Blob(chunks, { type: 'audio/wav' })
        const arrayBuffer = await blob.arrayBuffer()
        const base64 = btoa(String.fromCharCode(...new Uint8Array(arrayBuffer)))
        try {
          const res = await api.transcribeSTT(base64)
          if (res.text) {
            setInput(res.text)
          }
        } catch (e) {
          console.error('STT error', e)
        }
      }
      mediaRecorder.start()
      setTimeout(() => mediaRecorder.stop(), 5000)
    } catch (e) {
      alert('No se pudo acceder al micrófono')
    }
  }

  async function speakLastMessage() {
    const last = messages[messages.length - 1]
    if (last && last.role === 'assistant') {
      try {
        const blob = await api.synthesizeTTS(last.content)
        const url = URL.createObjectURL(blob)
        const audio = new Audio(url)
        audio.play()
      } catch (e) {
        console.error('TTS error', e)
      }
    }
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <header className="border-b bg-white px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Bot className="text-indigo-600 w-6 h-6" />
          <h1 className="text-lg font-bold text-gray-900">BOBIK</h1>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs font-medium text-gray-500 uppercase">Sesión: {sessionId}</span>
          {connectionError && (
            <Badge variant="error" className="text-xs">{connectionError}</Badge>
          )}
          <Button onClick={toggleMic} className={voiceEnabled ? 'px-3 py-1.5 text-xs bg-red-100 hover:bg-red-200 text-red-700' : 'px-3 py-1.5 text-xs bg-gray-100 hover:bg-gray-200 text-gray-700'}>
            {voiceEnabled ? (<><MicOff className="w-3 h-3 mr-1" /> Mic OFF</>) : (<><Mic className="w-3 h-3 mr-1" /> Dictar</>)}
          </Button>
          <Button onClick={speakLastMessage} className={ttsEnabled ? 'px-3 py-1.5 text-xs bg-indigo-100 hover:bg-indigo-200 text-indigo-700' : 'px-3 py-1.5 text-xs bg-gray-100 hover:bg-gray-200 text-gray-700'}>
            {ttsEnabled ? (<><VolumeX className="w-3 h-3 mr-1" /> TTS OFF</>) : (<><Volume2 className="w-3 h-3 mr-1" /> TTS ON</>)}
          </Button>
          <Button onClick={async () => { await api.resetChat(sessionId); setMessages([]); loadHistory() }} className="px-3 py-1.5 text-xs bg-gray-100 hover:bg-gray-200 text-gray-700">Nuevo chat</Button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto p-6" ref={messagesEndRef}>
        {messages.length === 0 && (
          <div className="text-center text-gray-500 mt-20">
            <p>Escribe tu primer mensaje para comenzar</p>
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i || msg.id} className={`mb-4 ${msg.role === 'user' ? 'text-right' : 'text-left'}`}>
            <div className={`inline-block rounded-lg p-3 max-w-[80%] ${
              msg.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-white text-gray-900 border border-gray-200'
            }`}>
              {msg.content}
            </div>
          </div>
        ))}
        {loading && !streaming && (
          <div className="text-left mb-4">
            <div className="inline-block rounded-lg bg-white text-gray-900 border border-indigo-200 p-3 animate-pulse">
              <span className="text-indigo-600">⏳</span> BOBIK está cargando el modelo de IA, por favor espera…
            </div>
          </div>
        )}
        {streaming && (
          <div className="text-left mb-4">
            <div className="inline-block rounded-lg bg-white text-gray-900 border border-indigo-200 p-3 animate-pulse">
              <span className="text-indigo-600">⌨️</span> BOBIK está escribiendo<span className="animate-pulse">…</span>
            </div>
          </div>
        )}
      </main>

      <footer className="border-t bg-white p-4">
        <form onSubmit={sendMessage} className="flex gap-2">
          <input
            className="flex-1 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none"
            placeholder="Escribe un mensaje..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
          />
          <Button type="submit" disabled={loading || !input.trim()}>
            <Send className="w-4 h-4" />
          </Button>
        </form>
      </footer>
    </div>
  )
}

// ---------- Página: Gestión de Proveedores ----------

function ProviderManagement() {
  const [providers, setProviders] = useState([])
  const [loading, setLoading] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    name: '',
    display_name: '',
    provider_type: 'ollama',
    endpoint: '',
    api_key: '',
    model: '',
    temperature: 0.7,
    max_tokens: null,
    active: false,
  })
  [testResult, setTestResult] = useState(null)

  useEffect(() => {
    loadProviders()
  }, [])

  async function loadProviders() {
    setLoading(true)
    try {
      const data = await api.listProviders()
      setProviders(data)
    } catch (e) {
      console.error('Error', e)
    } finally {
      setLoading(false)
    }
  }

  async function addProvider() {
    setLoading(true)
    try {
      const res = await api.addProvider(form)
      setProviders([...providers, res])
      setShowForm(false)
      setForm({
        name: '', display_name: '', provider_type: 'ollama', endpoint: '', api_key: '', model: '', temperature: 0.7, max_tokens: null, active: false,
      })
    } catch (e) {
      alert('Error agregando proveedor')
    } finally {
      setLoading(false)
    }
  }

  async function testProviderConfig() {
    try {
      const res = await api.testProvider(form)
      setTestResult(res)
    } catch (e) {
      setTestResult({ success: false, message: 'Error de conexión' })
    }
  }

  async function deleteProvider(name) {
    if (!confirm(`¿Eliminar proveedor ${name}?`)) return
    try {
      await api.deleteProvider(name)
      setProviders(providers.filter(p => p.name !== name))
    } catch (e) {
      alert('Error eliminando proveedor')
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-gray-900">Gestión de Proveedores de IA</h2>
        <Button onClick={() => setShowForm(true)} className="px-3 py-2 text-sm">
          <Plus className="w-4 h-4 mr-2" /> Agregar proveedor
        </Button>
      </div>

      {loading && <p className="text-gray-500">Cargando...</p>}

      {!loading && providers.length === 0 && (
        <p className="text-gray-500 text-center py-8">No hay proveedores configurados.</p>
      )}

      {!loading && providers.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Nombre</th>
                <th className="pb-2">Tipo</th>
                <th className="pb-2">Modelo</th>
                <th className="pb-2">Activo</th>
                <th className="pb-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p, i) => (
                <tr key={i} className="border-b">
                  <td className="py-2 font-medium">{p.name}</td>
                  <td className="py-2">{p.provider_type}</td>
                  <td className="py-2">{p.model || '-'}</td>
                  <td className="py-2">{p.active ? <Badge variant="success">Activo</Badge> : <Badge variant="gray">Inactivo</Badge>}</td>
                  <td className="py-2">
                    <Button onClick={() => deleteProvider(p.name)} className="px-2 py-1 text-xs bg-red-50 hover:bg-red-100 text-red-600 border border-red-100">
                      <Trash2 className="w-3 h-3 mr-1" /> Eliminar
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showForm && (
        <Card className="mt-6 p-4 border border-indigo-200 bg-indigo-50">
          <h3 className="font-semibold mb-4">Agregar proveedor</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input label="Nombre" value={form.name} onChange={v => setForm({...form, name: v})} placeholder="ollama-local" />
            <Input label="Nombre para mostrar" value={form.display_name} onChange={v => setForm({...form, display_name: v})} placeholder="Ollama Local" />
            <select
              value={form.provider_type}
              onChange={e => setForm({...form, provider_type: e.target.value})}
              className="block w-full rounded-md border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:ring-indigo-500 border"
            >
              <option value="ollama">Ollama (local)</option>
              <option value="openai">OpenAI / Compatible</option>
              <option value="anthropic">Anthropic (Claude)</option>
            </select>
            <Input label="Endpoint URL" value={form.endpoint} onChange={v => setForm({...form, endpoint: v})} placeholder="http://127.0.0.1:11434" />
            <Input label="API Key" type="password" value={form.api_key} onChange={v => setForm({...form, api_key: v})} placeholder="sk-..." />
            <Input label="Modelo" value={form.model} onChange={v => setForm({...form, model: v})} placeholder="gpt-oss:20b" />
            <Input label="Temperature" type="number" value={form.temperature} onChange={v => setForm({...form, temperature: parseFloat(v) || 0.7})} placeholder="0.7" />
            <Input label="Max tokens" type="number" value={form.max_tokens || ''} onChange={v => setForm({...form, max_tokens: v ? parseInt(v) : null})} placeholder="opcional" />
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.active} onChange={e => setForm({...form, active: e.target.checked})} className="rounded text-indigo-600" />
              <span className="text-sm">Establecer como activo</span>
            </label>
          </div>
          {testResult && (
            <div className="mt-4 p-3 rounded bg-gray-50 text-sm">
              {testResult.success ? <Badge variant="success">✅ Conexión exitosa</Badge> : <Badge variant="error">❌ {testResult.message}</Badge>}
              {testResult.models && testResult.models.length > 0 && (
                <p className="mt-2 text-xs text-gray-600">Modelos: {testResult.models.join(', ')}</p>
              )}
            </div>
          )}
          <div className="flex justify-end mt-4 gap-2">
            <Button onClick={testProviderConfig} className="px-4 py-2 text-sm bg-gray-200 hover:bg-gray-300 text-gray-700">Probar conexión</Button>
            <Button onClick={addProvider} disabled={loading} className="px-4 py-2 text-sm">Guardar proveedor</Button>
          </div>
        </Card>
      )}
    </Card>
  )
}

// ---------- Página: Gestión de Memoria ----------

function MemoryManagement() {
  const [memory, setMemory] = useState([])
  const [loading, setLoading] = useState(false)
  const [newKey, setNewKey] = useState('')
  const [newValue, setNewValue] = useState('')

  useEffect(() => {
    loadMemory()
  }, [])

  async function loadMemory() {
    setLoading(true)
    try {
      const data = await api.listMemory()
      setMemory(data)
    } catch (e) {
      console.error('Error', e)
    } finally {
      setLoading(false)
    }
  }

  async function saveMemory() {
    if (!newKey.trim()) return
    setLoading(true)
    try {
      await api.setMemory(newKey, newValue)
      setNewKey('')
      setNewValue('')
      await loadMemory()
    } catch (e) {
      alert('Error guardando memoria')
    } finally {
      setLoading(false)
    }
  }

  async function deleteMem(key) {
    try {
      await api.deleteMemory(key)
      await loadMemory()
    } catch (e) {
      alert('Error eliminando memoria')
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-gray-900">Memoria persistente</h2>
      </div>

      <div className="mb-6 p-4 border rounded-lg bg-gray-50">
        <h3 className="font-medium mb-3">Agregar/clave-valor</h3>
        <div className="flex gap-2">
          <input
            className="flex-1 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:ring-indigo-500 outline-none"
            placeholder="Clave"
            value={newKey}
            onChange={(e) => setNewKey(e.target.value)}
          />
          <input
            className="flex-1 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:ring-indigo-500 outline-none"
            placeholder="Valor"
            value={newValue}
            onChange={(e) => setNewValue(e.target.value)}
          />
          <Button onClick={saveMemory} className="px-4 py-2 text-sm">Guardar</Button>
        </div>
      </div>

      {loading && <p className="text-gray-500">Cargando...</p>}

      {!loading && memory.length === 0 && (
        <p className="text-gray-500 text-center py-8">No hay entradas en la memoria.</p>
      )}

      {!loading && memory.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="pb-2">Clave</th>
                <th className="pb-2">Valor</th>
                <th className="pb-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {memory.map((item, i) => (
                <tr key={i} className="border-b">
                  <td className="py-2 font-medium">{item.key}</td>
                  <td className="py-2 truncate max-w-[200px]">{item.value}</td>
                  <td className="py-2">
                    <Button onClick={() => deleteMem(item.key)} className="px-2 py-1 text-xs bg-red-50 hover:bg-red-100 text-red-600 border border-red-100">
                      <Trash2 className="w-3 h-3 mr-1" /> Eliminar
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}

// ---------- Página: Administración del Sistema ----------

function SystemAdmin() {
  const [tools, setTools] = useState([])
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState({})
  const [executing, setExecuting] = useState(false)

  useEffect(() => {
    loadTools()
  }, [])

  async function loadTools() {
    setLoading(true)
    try {
      const data = await api.listTools()
      setTools(data.tools || [])
    } catch (e) {
      console.error('Error cargando herramientas', e)
    } finally {
      setLoading(false)
    }
  }

  async function runTool(toolName, params = {}) {
    setExecuting(true)
    try {
      const res = await api.executeTool(toolName, params)
      setResults((prev) => ({ ...prev, [toolName]: res }))
    } catch (e) {
      setResults((prev) => ({ ...prev, [toolName]: { success: false, error: e.message } }))
    } finally {
      setExecuting(false)
    }
  }

  async function togglePermission(toolName, currentAllowed) {
    try {
      await api.setToolPermission(toolName, {
        level: 'none',
        allowed: !currentAllowed,
        require_confirmation: false,
      })
      await loadTools()
    } catch (e) {
      alert('Error cambiando permiso')
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-gray-900">Administración del sistema</h2>
        <Button onClick={loadTools} className="px-3 py-2 text-sm">
          <Command className="w-4 h-4 mr-1" /> Refrescar
        </Button>
      </div>

      {loading && <p className="text-gray-500 text-center py-8">Cargando herramientas...</p>}

      {!loading && tools.length === 0 && (
        <p className="text-gray-500 text-center py-8">No hay herramientas disponibles.</p>
      )}

      {!loading && tools.length > 0 && (
        <div className="space-y-4">
          {tools.map((tool, i) => (
            <div key={i} className="p-4 border rounded-lg bg-white">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h3 className="font-medium text-gray-900">{tool.name}</h3>
                  <p className="text-sm text-gray-600">{tool.description}</p>
                  <p className="text-xs text-gray-500 mt-1">Categoría: {tool.category} • Nivel: {tool.permission_level}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={tool.allowed ? 'success' : 'error'}>{tool.allowed ? 'Habilitada' : 'Deshabilitada'}</Badge>
                  <Button onClick={() => togglePermission(tool.name, tool.allowed)} className="px-2 py-1 text-xs">
                    {tool.allowed ? 'Deshabilitar' : 'Habilitar'}
                  </Button>
                </div>
              </div>

              <div className="flex gap-2 mb-3">
                {tool.examples && tool.examples.slice(0, 3).map((ex, j) => (
                  <Button key={j} onClick={() => runTool(tool.name, {})} className="px-3 py-1.5 text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 border border-gray-200">
                    Ejecutar
                  </Button>
                ))}
              </div>

              {results[tool.name] && (
                <div className="mt-3 p-3 rounded bg-gray-50 text-xs overflow-x-auto">
                  <pre className="text-gray-700">{JSON.stringify(results[tool.name], null, 2)}</pre>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

// ---------- Página: Dashboard ----------

function Dashboard() {
  const [diagnostic, setDiagnostic] = useState(null)
  const [loading, setLoading] = useState(false)

  async function runDiagnostic() {
    setLoading(true)
    try {
      const data = await api.systemDiagnostic()
      setDiagnostic(data)
    } catch (e) {
      alert('Error ejecutando diagnóstico')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Diagnóstico del sistema</h1>
        <Button onClick={runDiagnostic} disabled={loading} className="px-4 py-2 text-sm">
          {loading ? 'Analizando...' : 'Ejecutar diagnóstico'}
        </Button>
      </div>

      {diagnostic && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card>
            <h3 className="font-semibold mb-2">Sistema</h3>
            <p className="text-sm text-gray-600">{diagnostic.system.platform}</p>
            <p className="text-sm text-gray-600">Python: {diagnostic.system.python_version}</p>
            <p className="text-sm text-gray-600">RAM: {diagnostic.system.ram_gb.toFixed(1)} GB</p>
            <p className="text-sm text-gray-600">Disco libre: {diagnostic.system.disk_free_gb.toFixed(1)} GB</p>
          </Card>
          <Card>
            <h3 className="font-semibold mb-2">Estado</h3>
            <Badge variant={diagnostic.health.status === 'ok' ? 'success' : 'error'}>{diagnostic.health.status}</Badge>
            <p className="text-sm text-gray-600 mt-2">Versión: {diagnostic.health.version}</p>
            <p className="text-sm text-gray-600">Proveedores: {diagnostic.health.providers_active}</p>
          </Card>
          <Card>
            <h3 className="font-semibold mb-2">Configuración</h3>
            <p className="text-sm text-gray-600">Ruta: {diagnostic.config_path}</p>
            <p className="text-sm text-gray-600">Fecha: {new Date(diagnostic.timestamp).toLocaleString()}</p>
          </Card>
        </div>
      )}

      {diagnostic && diagnostic.providers && (
        <Card>
          <h3 className="font-semibold mb-4">Proveedores de IA</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="pb-2">Nombre</th>
                  <th className="pb-2">Tipo</th>
                  <th className="pb-2">Activo</th>
                  <th className="pb-2">Estado</th>
                  <th className="pb-2">Mensaje</th>
                </tr>
              </thead>
              <tbody>
                {diagnostic.providers.map((p, i) => (
                  <tr key={i} className="border-b">
                    <td className="py-2">{p.name}</td>
                    <td className="py-2">{p.type}</td>
                    <td className="py-2">{p.active ? <Badge variant="success">Sí</Badge> : <Badge variant="gray">No</Badge>}</td>
                    <td className="py-2">{p.test_success ? <Badge variant="success">OK</Badge> : <Badge variant="error">Error</Badge>}</td>
                    <td className="py-2 text-gray-600">{p.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {!diagnostic && !loading && (
        <Card className="text-center py-20">
          <p className="text-gray-500">Haz clic en "Ejecutar diagnóstico" para verificar el estado del sistema.</p>
        </Card>
      )}
    </div>
  )
}

// ---------- App principal ----------

export default function App() {
  const [view, setView] = useState('setup') // 'setup' | 'chat' | 'dashboard' | 'providers' | 'memory'
  const [setupDone, setSetupDone] = useState(false)
  const [checkingSetup, setCheckingSetup] = useState(true)

  useEffect(() => {
    async function checkProviders() {
      try {
        const data = await api.listProviders()
        if (data && data.length > 0) {
          // Ya hay proveedores configurados, ir directo al chat
          setSetupDone(true)
          setView('chat')
        } else {
          // No hay proveedores, mostrar setup wizard
          setSetupDone(false)
          setView('setup')
        }
      } catch (e) {
        // Backend no disponible o error, mostrar setup para configurar
        setSetupDone(false)
        setView('setup')
      } finally {
        setCheckingSetup(false)
      }
    }
    checkProviders()
  }, [])

  return (
    <div className="min-h-screen bg-gray-50">
      {checkingSetup ? (
        <div className="flex items-center justify-center min-h-screen">
          <div className="text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mx-auto mb-4"></div>
            <p className="text-gray-600">Cargando configuración...</p>
          </div>
        </div>
      ) : setupDone ? (
        <>
          <nav className="bg-white border-b px-6 py-4">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setView('chat')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'chat' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <Bot className="w-4 h-4 mr-2" /> Chat
              </button>
              <button
                onClick={() => setView('dashboard')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'dashboard' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <LayoutDashboard className="w-4 h-4 mr-2" /> Diagnóstico
              </button>
              <button
                onClick={() => setView('providers')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'providers' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <Globe className="w-4 h-4 mr-2" /> Proveedores
              </button>
              <button
                onClick={() => setView('memory')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'memory' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <Brain className="w-4 h-4 mr-2" /> Memoria
              </button>
              <button
                onClick={() => setView('system')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'system' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <Terminal className="w-4 h-4 mr-2" /> Sistema
              </button>
              <button
                onClick={() => setView('setup')}
                className={`px-3 py-2 rounded-md text-sm font-medium transition ${
                  view === 'setup' ? 'bg-indigo-600 text-white' : 'text-gray-600 hover:bg-gray-100'
                }`}
              >
                <Settings className="w-4 h-4 mr-2" /> Configuración
              </button>
            </div>
          </nav>

          <div className="p-4">
            {view === 'chat' && <ChatPage />}
            {view === 'dashboard' && <Dashboard />}
            {view === 'providers' && <ProviderManagement />}
            {view === 'memory' && <MemoryManagement />}
            {view === 'system' && <SystemAdmin />}
            {view === 'setup' && <SetupWizard onComplete={() => { setSetupDone(true); setView('chat'); }} />}
          </div>
        </>
      ) : (
        <div className="flex items-center justify-center min-h-screen">
          <SetupWizard onComplete={() => { setSetupDone(true); setView('chat'); }} />
        </div>
      )}
    </div>
  )
}
