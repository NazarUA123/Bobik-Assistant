import { useState, useEffect, useRef } from 'react'
import {
  AlertCircle, Bot, Brain, CheckCircle, Command, Eye, EyeOff,
  Globe, LayoutDashboard, Mic, MicOff, Plus, Search, Send,
  Settings, Terminal, Trash2, Volume2, VolumeX,
} from 'lucide-react'
import * as api from './services/api'

// ============================================================
// COMPONENTES BASE
// ============================================================

function Button({ children, className = '', onClick, type = 'button', disabled, variant = 'primary' }) {
  const base = 'inline-flex items-center justify-center rounded-lg px-4 py-2.5 text-sm font-medium shadow-sm focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none transition-all duration-200'
  const variants = {
    primary: 'bg-bobik-600 text-white hover:bg-bobik-500 focus:ring-bobik-500',
    secondary: 'bg-dark-800 text-gray-200 border border-dark-700 hover:bg-dark-700 focus:ring-dark-500',
    success: 'bg-green-600 text-white hover:bg-green-500 focus:ring-green-500',
    ghost: 'text-gray-400 hover:text-white hover:bg-dark-800 focus:ring-dark-800',
    danger: 'bg-red-600 text-white hover:bg-red-500 focus:ring-red-500',
  }
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`${base} ${variants[variant]} ${className}`}
    >
      {children}
    </button>
  )
}

function Input({ id, label, type = 'text', value, onChange, placeholder, className = '', helper }) {
  return (
    <div className={`mb-4 ${className}`}>
      <label htmlFor={id} className="block text-sm font-medium text-gray-300 mb-1.5">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value || ''}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder || ''}
        className="block w-full rounded-lg border border-dark-700 bg-dark-900 px-3 py-2.5 text-sm text-gray-100 focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none transition-all"
      />
      {helper && <p className="mt-1 text-xs text-gray-500">{helper}</p>}
    </div>
  )
}

function Card({ children, className = '' }) {
  return (
    <div className={`bg-dark-900 border border-dark-800 rounded-2xl shadow-lg p-6 ${className}`}>
      {children}
    </div>
  )
}

function Badge({ children, variant = 'default' }) {
  const variants = {
    default: 'bg-dark-800 text-gray-300',
    success: 'bg-green-500/20 text-green-400 border border-green-500/30',
    warning: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
    error: 'bg-red-500/20 text-red-400 border border-red-500/30',
    info: 'bg-bobik-500/20 text-bobik-400 border border-bobik-500/30',
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold border ${variants[variant]}`}>
      {children}
    </span>
  )
}

function Spinner({ className = '' }) {
  return (
    <div className={`animate-spin rounded-full h-5 w-5 border-b-2 border-bobik-500 ${className}`}></div>
  )
}

function Stepper({ currentStep, totalSteps, labels }) {
  return (
    <div className="w-full mb-8">
      <div className="flex items-center justify-between mb-3">
        {labels.map((label, i) => {
          const isActive = i === currentStep - 1
          const isCompleted = i < currentStep - 1
          return (
            <div key={i} className="flex-1 relative">
              <div className="flex items-center justify-center w-8 h-8 rounded-full transition-colors duration-300">
                {isCompleted ? (
                  <CheckCircle className="w-4 h-4 text-white" />
                ) : (
                  <span className="text-sm font-medium">{i + 1}</span>
                )}
              </div>
              {i < totalSteps - 1 && (
                <div className="absolute inset-x-0 top-4 w-full h-0.5">
                  <div className={`h-0.5 w-full ${isCompleted ? 'bg-bobik-500' : 'bg-dark-700'}`}></div>
                </div>
              )}
            </div>
          )
        })}
      </div>
      <div className="flex justify-between text-xs text-gray-500 mt-2">
        {labels.map((label, i) => (
          <span key={i} className={`text-center ${i === currentStep - 1 ? 'text-bobik-500 font-medium' : ''}`}>
            {label}
          </span>
        ))}
      </div>
    </div>
  )
}

// ============================================================
// COMPONENTE: SETUP WIZARD (NVIDIA NIM)
// ============================================================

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
    showKey: false,
  })
  const [manualModel, setManualModel] = useState('')
  const [manualModelName, setManualModelName] = useState('')

  // Paso 1: Credenciales NVIDIA NIM
  async function testConnection() {
    if (!form.endpoint || !form.api_key) {
      setMessage('❌ Completa la URL y la API Key')
      return
    }
    setLoading(true)
    setMessage('')
    try {
      const res = await api.nimListModels(form.endpoint, form.api_key)
      if (res.models && res.models.length > 0) {
        setModels(res.models)
        if (!selectedModel) setSelectedModel(res.models[0].id)
        setMessage(`✅ Conexión exitosa - ${res.models.length} modelos disponibles`)
        setStep(2)
      } else {
        setMessage('⚠️ Conexión OK pero no se encontraron modelos')
      }
    } catch (e) {
      setMessage(`❌ Error: ${e.message || 'No se pudo conectar a NVIDIA NIM'}`)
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

  const progress = step === 1 ? 33 : step === 2 ? 66 : 100

  return (
    <div className="flex flex-col min-h-[calc(100vh-4rem)] max-w-3xl mx-auto p-4">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-4">
          <div className="bg-bobik-500/20 rounded-xl p-3 text-bobik-500">
            <Globe className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">Configuración de BOBIK</h1>
            <p className="text-gray-400">Configura tu proveedor de IA para comenzar</p>
          </div>
        </div>
        <Stepper currentStep={step} totalSteps={3} labels={['Credenciales', 'Seleccionar Modelo', 'Finalizar']} />
      </div>

      {/* Paso 1: Credenciales */}
      {step === 1 && (
        <Card className="max-w-xl mx-auto">
          <div className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1.5">URL del Endpoint</label>
              <input
                id="nim-endpoint"
                type="text"
                value={form.endpoint}
                onChange={(e) => setForm({ ...form, endpoint: e.target.value })}
                placeholder="https://integrate.api.nvidia.com/v1"
                className="block w-full rounded-lg border border-dark-700 bg-dark-900 px-3 py-2.5 text-sm text-gray-100 focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
              />
              <p className="text-xs text-gray-500 mt-1">Ejemplo: https://integrate.api.nvidia.com/v1</p>
            </div>
            <div className="relative">
              <label className="block text-sm font-medium text-gray-300 mb-1.5">API Key</label>
              <div className="relative">
                <input
                  id="nim-api-key"
                  type={form.showKey ? 'text' : 'password'}
                  value={form.api_key}
                  onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                  placeholder="nvapi-..."
                  className="block w-full rounded-lg border border-dark-700 bg-dark-900 pl-3 pr-10 py-2.5 text-sm text-gray-100 focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
                />
                <button
                  type="button"
                  onClick={() => setForm({ ...form, showKey: !form.showKey })}
                  className="absolute right-3 top-2.5 text-gray-400 hover:text-white transition-colors"
                >
                  {form.showKey ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-xs text-gray-500 mt-1">Obtén tu clave gratuita en build.nvidia.com/settings/api-keys</p>
            </div>
            <Button onClick={testConnection} disabled={loading || !form.api_key} className="w-full">
              {loading ? (
                <div className="flex items-center justify-center gap-2">
                  <Spinner className="text-white" />
                  <span>Probando conexión...</span>
                </div>
              ) : (
                'Probar conexión y listar modelos'
              )}
            </Button>
            {message && (
              <p className={`mt-3 text-sm px-3 py-2 rounded-lg ${message.includes('✅') ? 'bg-green-500/20 text-green-400 border border-green-500/30' : 'bg-red-500/20 text-red-400 border border-red-500/30'}`}>
                {message}
              </p>
            )}
            {!form.api_key && (
              <div className="mt-4 p-3 rounded bg-dark-800/50 border border-dark-800/50 text-sm text-gray-400">
                <p className="mb-2">💡 ¿No tienes una API Key?</p>
                <ol className="text-xs text-gray-400 list-disc list-inside space-y-1">
                  <li>Ve a <a href="https://build.nvidia.com" target="_blank" rel="noopener noreferrer" className="text-bobik-400 hover:underline">build.nvidia.com</a></li>
                  <li>Inicia sesión con tu cuenta (gratis, sin tarjeta)</li>
                  <li>Abre cualquier modelo del catálogo</li>
                  <li>Pulsa "Generate API Key"</li>
                  <li>Copia la clave que empieza con <code className="text-gray-200">nvapi-...</code></li>
                </ol>
              </div>
            )}
          </div>
          <div className="flex justify-end mt-8">
            <Button onClick={() => setStep(2)} disabled={models.length === 0} className="bg-indigo-600 text-white hover:bg-indigo-500">
              Seleccionar modelo →
            </Button>
          </div>
        </Card>
      )}

      {/* Paso 2: Seleccionar Modelo */}
      {step === 2 && (
        <Card className="max-w-xl mx-auto">
          <div className="space-y-5">
            <div>
              <h3 className="text-lg font-semibold text-white mb-4">Selecciona el modelo de NVIDIA NIM</h3>
              <p className="text-sm text-gray-400 mb-4">Elige el modelo que quieres usar para BOBIK:</p>
            </div>

            {/* Buscador */}
            <div className="relative mb-4">
              <Search className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Buscar modelo..."
                className="w-full rounded-lg border border-dark-700 bg-dark-900 pl-10 pr-3 py-2.5 text-sm text-gray-100 focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
              />
            </div>

            {models.length > 0 ? (
              <div className="space-y-2 max-h-[400px] overflow-y-auto pr-2">
                {models.map((m) => (
                  <div
                    key={m.id}
                    className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-all ${selectedModel === m.id ? 'bg-indigo-500/20 border-indigo-400' : 'bg-dark-800 border-dark-700 hover:border-dark-600'}`}
                    onClick={() => setSelectedModel(m.id)}
                  >
                    <input
                      type="radio"
                      name="nim-model"
                      checked={selectedModel === m.id}
                      onChange={() => setSelectedModel(m.id)}
                      className="w-4 h-4 rounded text-indigo-600 bg-dark-900 border-gray-600 focus:ring-bobik-500"
                    />
                    <div className="flex-1">
                      <div className="font-medium text-gray-100">{m.id}</div>
                      <div className="text-xs text-gray-500">Propietario: {m.owned_by || 'nvidia'} • {m.object || 'model'}</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-gray-500">
                <AlertCircle className="w-8 h-8 mx-auto mb-2" />
                <p>No hay modelos disponibles</p>
              </div>
            )}

            {/* Entrada manual de modelo */}
            <div className="p-4 border border-dark-700 rounded-lg bg-dark-800/50 mt-4">
              <h4 className="text-sm font-medium text-gray-300 mb-3">Introducir modelo manualmente</h4>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={manualModel}
                  onChange={(e) => setManualModel(e.target.value)}
                  placeholder="nvidia/nemotron-3.5-super-120b-a12b"
                  className="flex-1 rounded-md border border-dark-700 bg-dark-900 px-3 py-2.5 text-sm focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
                />
                <Button onClick={() => {
                  if (manualModel.trim()) {
                    setSelectedModel(manualModel.trim())
                    setModels([...models, { id: manualModel.trim(), object: 'model', created: 0, owned_by: 'manual' }])
                  }
                }} className="px-4 py-2 text-sm bg-bobik-600 text-white hover:bg-bobik-500">
                  Añadir
                </Button>
              </div>
              <p className="text-xs text-gray-500 mt-1">Escribe el identificador exacto del modelo (ej: nvidia/llama-3.1-70b-instruct)</p>
            </div>
          </div>
          <div className="flex justify-between mt-8">
            <Button onClick={() => setStep(1)} className="bg-dark-800 text-gray-200 hover:bg-dark-700">
              ← Cambiar credenciales
            </Button>
            <Button onClick={finish} disabled={!selectedModel || loading} className="bg-bobik-600 text-white hover:bg-bobik-500">
              {loading ? 'Guardando...' : 'Comenzar a usar BOBIK'}
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}

// ============================================================
// COMPONENTE: CHAT PRINCIPAL
// ============================================================

function ChatPage() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState('default')
  const [providers, setProviders] = useState([])
  const [activeProvider, setActiveProvider] = useState(null)
  const [voiceEnabled, setVoiceEnabled] = useState(false)
  const recorder = useRef(null)
  const [ttsEnabled, setTtsEnabled] = useState(false)
  const messagesEndRef = useRef(null)
  const [configChecked, setConfigChecked] = useState(false)

  useEffect(() => {
    loadProviders()
    loadHistory()
    setConfigChecked(true)
    return () => {
      if (recorder.current) {
        recorder.current.onstop = null
        recorder.current.stream.getTracks().forEach(t => t.stop())
        recorder.current = null
      }
      window.speechSynthesis?.cancel()
    }
  }, [])

  function scrollToBottom() {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  async function loadProviders() {
    try {
      const data = await api.listProviders()
      setProviders(data)
      const active = data.find((p) => p.active)
      if (active) setActiveProvider(active)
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

  async function sendMessage(e) {
    e.preventDefault()
    if (loading || !input.trim()) return

    const userMsg = { role: 'user', content: input }
    const replyId = `reply-${Date.now()}`
    setMessages((prev) => [...prev, { ...userMsg, id: Date.now() }])
    setInput('')
    setLoading(true)
    scrollToBottom()

    try {
      const res = await api.chat(
        [...messages.filter(m => !m.failed), userMsg],
        sessionId,
        0.7,
        null
      )
      if (!res.ok) throw new Error((await res.json()).detail || 'Error en el chat')
      let assistantText = ''
      setMessages(prev => [...prev, { role: 'assistant', content: '', id: replyId }])
      for await (const text of api.chatText(res)) {
        assistantText += text
        const content = assistantText
        setMessages(prev => prev.map(m => m.id === replyId ? { ...m, content } : m))
        scrollToBottom()
      }

      if (ttsEnabled && assistantText.trim()) {
        try {
          speak(assistantText)
        } catch (e) {
          console.error('TTS error', e)
        }
      }
    } catch (err) {
      setMessages(prev => [...prev.filter(m => m.id !== replyId), { role: 'assistant', failed: true, content: `❌ Error: ${err.message}`, id: replyId }])
    } finally {
      setLoading(false)
      scrollToBottom()
    }
  }

  async function toggleMic() {
    if (recorder.current) {
      if (recorder.current.state === 'recording') recorder.current.stop()
      return
    }
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mediaRecorder = new MediaRecorder(stream)
      recorder.current = mediaRecorder
      setVoiceEnabled(true)
      const chunks = []
      mediaRecorder.ondataavailable = (e) => chunks.push(e.data)
      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop())
        setVoiceEnabled(false)
        recorder.current = null
        try {
          const ctx = new OfflineAudioContext(1, 16000 * 6, 16000)
          const audio = await ctx.decodeAudioData(await new Blob(chunks).arrayBuffer())
          const pcm = Int16Array.from(audio.getChannelData(0), x => Math.max(-1, Math.min(1, x)) * 32767)
          const bytes = new Uint8Array(pcm.buffer)
          let raw = ''
          for (let i = 0; i < bytes.length; i += 8192) raw += String.fromCharCode(...bytes.subarray(i, i + 8192))
          const base64 = btoa(raw)
          const res = await api.transcribeSTT(base64)
          if (res.text) {
            setInput(res.text)
          }
        } catch (e) {
          alert(e.message)
        }
      }
      mediaRecorder.start()
      setTimeout(() => { if (mediaRecorder.state === 'recording') mediaRecorder.stop() }, 5000)
    } catch (e) {
      stream?.getTracks().forEach(t => t.stop())
      recorder.current = null
      setVoiceEnabled(false)
      alert('No se pudo acceder al micrófono')
    }
  }

  function speak(text) {
    if (!window.speechSynthesis) return alert('Este navegador no dispone de síntesis de voz')
    const speech = new SpeechSynthesisUtterance(text)
    speech.lang = 'es-ES'
    window.speechSynthesis.cancel()
    window.speechSynthesis.speak(speech)
  }

  async function speakLastMessage() {
    setTtsEnabled(!ttsEnabled)
    if (ttsEnabled) return window.speechSynthesis?.cancel()
    const last = messages[messages.length - 1]
    if (last && last.role === 'assistant') {
      try {
        speak(last.content)
      } catch (e) {
        console.error('TTS error', e)
      }
    }
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <header className="border-b border-dark-800 bg-dark-900 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-bobik-500/20 flex items-center justify-center text-bobik-500">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">BOBIK</h1>
            <p className="text-xs text-gray-400">{activeProvider?.name || 'Configurando...'}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant={activeProvider ? 'success' : 'warning'}>{activeProvider ? 'Configurado' : 'Sin proveedor'}</Badge>
          <Button onClick={toggleMic} className={voiceEnabled ? 'bg-red-600 hover:bg-red-500 text-white px-3 py-1.5 text-xs' : 'bg-dark-800 text-gray-300 hover:bg-dark-700 px-3 py-1.5 text-xs'}>
            {voiceEnabled ? (
              <>
                <MicOff className="w-3 h-3 mr-1" /> Detener
              </>
            ) : (
              <>
                <Mic className="w-3 h-3 mr-1" /> Dictar
              </>
            )}
          </Button>
          <Button onClick={speakLastMessage} className={ttsEnabled ? 'bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 text-xs' : 'bg-dark-800 text-gray-300 hover:bg-dark-700 px-3 py-1.5 text-xs'}>
            {ttsEnabled ? (
              <>
                <VolumeX className="w-3 h-3 mr-1" /> TTS OFF
              </>
            ) : (
              <>
                <Volume2 className="w-3 h-3 mr-1" /> TTS ON
              </>
            )}
          </Button>
          <Button disabled={loading} onClick={async () => {
            if (!window.confirm('¿Borrar el historial de esta conversación?')) return
            setLoading(true)
            try { await api.resetChat(sessionId); setMessages([]) }
            catch (e) { alert(e.message) }
            finally { setLoading(false) }
          }} className="px-3 py-1.5 text-xs bg-dark-800 text-gray-300 hover:bg-dark-700">
            Nuevo chat
          </Button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto p-6" ref={messagesEndRef}>
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-gray-500">
            <Bot className="w-12 h-12 mb-4 text-gray-600" />
            <p>Escribe tu primer mensaje para comenzar</p>
          </div>
        )}
        {messages.map(msg => (
          <div key={msg.id} className={`mb-4 ${msg.role === 'user' ? 'text-right' : 'text-left'}`}>
            <div className={`inline-block rounded-xl p-3 max-w-[80%] whitespace-pre-wrap break-words text-left ${
              msg.role === 'user' ? 'bg-bobik-600 text-white' : 'bg-dark-800 text-gray-100 border border-dark-700'
            }`}>
              {msg.content}
            </div>
          </div>
        ))}
        {loading && (
          <div className="text-left mb-4">
            <div className="inline-block rounded-xl bg-white text-gray-900 border border-dark-700 p-3 animate-pulse">
              BOBIK está escribiendo<span className="animate-pulse">…</span>
            </div>
          </div>
        )}
      </main>

      <footer className="border-t border-dark-800 bg-white/5 p-4">
        <form onSubmit={sendMessage} className="flex gap-2">
          <input
            className="flex-1 rounded-lg border border-dark-700 bg-dark-900 px-4 py-2.5 text-sm focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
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

// ============================================================
// COMPONENTE: DIAGNÓSTICO
// ============================================================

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
        <h1 className="text-2xl font-bold text-white">Diagnóstico del sistema</h1>
        <Button onClick={runDiagnostic} disabled={loading} className="px-4 py-2 text-sm bg-bobik-600 text-white hover:bg-bobik-500">
          {loading ? 'Analizando...' : 'Ejecutar diagnóstico'}
        </Button>
      </div>

      {diagnostic && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card>
            <h3 className="font-semibold mb-2 text-white">Sistema</h3>
            <p className="text-sm text-gray-600">{diagnostic.system.platform}</p>
            <p className="text-sm text-gray-600">Python: {diagnostic.system.python_version}</p>
            <p className="text-sm text-gray-600">RAM: {diagnostic.system.ram_gb.toFixed(1)} GB</p>
            <p className="text-sm text-gray-600">Disco libre: {diagnostic.system.disk_free_gb.toFixed(1)} GB</p>
          </Card>
          <Card>
            <h3 className="font-semibold mb-2 text-white">Estado</h3>
            <Badge variant={diagnostic.health.status === 'ok' ? 'success' : 'error'}>{diagnostic.health.status}</Badge>
            <p className="text-sm text-gray-600 mt-2">Versión: {diagnostic.health.version}</p>
            <p className="text-sm text-gray-600">Proveedores: {diagnostic.health.providers_active}</p>
          </Card>
          <Card>
            <h3 className="font-semibold mb-2 text-white">Configuración</h3>
            <p className="text-sm text-gray-600">Ruta: {diagnostic.config_path}</p>
            <p className="text-sm text-gray-600">Fecha: {new Date(diagnostic.timestamp).toLocaleString()}</p>
          </Card>
        </div>
      )}

      {diagnostic && diagnostic.providers && (
        <Card>
          <h3 className="font-semibold mb-4 text-white">Proveedores de IA</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-dark-700 text-gray-500">
                  <th className="pb-2">Nombre</th>
                  <th className="pb-2">Tipo</th>
                  <th className="pb-2">Activo</th>
                  <th className="pb-2">Estado</th>
                  <th className="pb-2">Mensaje</th>
                </tr>
              </thead>
              <tbody>
                {diagnostic.providers.map((p, i) => (
                  <tr key={i} className="border-b border-dark-800">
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

// ============================================================
// COMPONENTE: GESTIÓN DE PROVEEDORES
// ============================================================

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
  const [testResult, setTestResult] = useState(null)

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
        <h2 className="text-lg font-semibold text-white">Gestión de Proveedores de IA</h2>
        <Button onClick={() => setShowForm(true)} className="px-3 py-2 text-sm bg-bobik-600 text-white hover:bg-bobik-500">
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
              <tr className="border-b border-dark-700 text-gray-500">
                <th className="pb-2">Nombre</th>
                <th className="pb-2">Tipo</th>
                <th className="pb-2">Modelo</th>
                <th className="pb-2">Activo</th>
                <th className="pb-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p, i) => (
                <tr key={i} className="border-b border-dark-800">
                  <td className="py-2 font-medium">{p.name}</td>
                  <td className="py-2">{p.provider_type}</td>
                  <td className="py-2">{p.model || '-'}</td>
                  <td className="py-2">{p.active ? <Badge variant="success">Activo</Badge> : <Badge variant="gray">Inactivo</Badge>}</td>
                  <td className="py-2">
                    <Button onClick={() => deleteProvider(p.name)} className="px-2 py-1 text-xs bg-red-600 hover:bg-red-500 text-white border border-red-600/30">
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
        <Card className="mt-6 p-4 border border-indigo-200/20 bg-indigo-500/5">
          <h3 className="font-semibold mb-4 text-white">Agregar proveedor</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input label="Nombre" value={form.name} onChange={v => setForm({...form, name: v})} placeholder="nvidia-nim" />
            <Input label="Nombre para mostrar" value={form.display_name} onChange={v => setForm({...form, display_name: v})} placeholder="NVIDIA NIM" />
            <select
              value={form.provider_type}
              onChange={e => setForm({...form, provider_type: e.target.value})}
              className="block w-full rounded-lg border border-dark-700 bg-dark-900 px-3 py-2 text-sm shadow-sm focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
            >
              <option value="ollama">Ollama (local)</option>
              <option value="openai">OpenAI / Compatible</option>
              <option value="nvidia_nim">NVIDIA NIM</option>
            </select>
            <Input label="Endpoint URL" value={form.endpoint} onChange={v => setForm({...form, endpoint: v})} placeholder="https://integrate.api.nvidia.com/v1" />
            <Input label="API Key" type="password" value={form.api_key} onChange={v => setForm({...form, api_key: v})} placeholder="nvapi-..." />
            <Input label="Modelo" value={form.model} onChange={v => setForm({...form, model: v})} placeholder="nvidia/llama-3.1-70b-instruct" />
            <Input label="Temperature" type="number" value={form.temperature} onChange={v => setForm({...form, temperature: parseFloat(v) || 0.7})} placeholder="0.7" />
            <Input label="Max tokens" type="number" value={form.max_tokens || ''} onChange={v => setForm({...form, max_tokens: v ? parseInt(v) : null})} placeholder="opcional" />
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.active} onChange={e => setForm({...form, active: e.target.checked})} className="rounded text-indigo-600" />
              <span className="text-sm">Establecer como activo</span>
            </label>
          </div>
          {testResult && (
            <div className="mt-4 p-3 rounded bg-dark-800/50 text-sm">
              {testResult.success ? <Badge variant="success">✅ Conexión exitosa</Badge> : <Badge variant="error">❌ {testResult.message}</Badge>}
              {testResult.models && testResult.models.length > 0 && (
                <p className="mt-2 text-xs text-gray-600">Modelos: {testResult.models.join(', ')}</p>
              )}
            </div>
          )}
          <div className="flex justify-end mt-4 gap-2">
            <Button onClick={testProviderConfig} className="px-4 py-2 text-sm bg-dark-800 hover:bg-dark-700 text-gray-700">Probar conexión</Button>
            <Button onClick={addProvider} disabled={loading} className="px-4 py-2 text-sm bg-bobik-600 text-white">Guardar proveedor</Button>
          </div>
        </Card>
      )}
    </Card>
  )
}

// ============================================================
// COMPONENTE: MEMORIA
// ============================================================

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
        <h2 className="text-lg font-semibold text-white">Memoria persistente</h2>
      </div>

      <div className="mb-6 p-4 border border-dark-800 rounded-lg bg-dark-800/50">
        <h3 className="font-medium mb-3 text-white">Agregar clave-valor</h3>
        <div className="flex gap-2">
          <input
            className="flex-1 rounded-md border border-dark-700 bg-dark-900 px-3 py-2 text-sm focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
            placeholder="Clave"
            value={newKey}
            onChange={(e) => setNewKey(e.target.value)}
          />
          <input
            className="flex-1 rounded-md border border-dark-700 bg-dark-900 px-3 py-2 text-sm focus:border-bobik-500 focus:ring-1 focus:ring-bobik-500 outline-none"
            placeholder="Valor"
            value={newValue}
            onChange={(e) => setNewValue(e.target.value)}
          />
          <Button onClick={saveMemory} className="px-4 py-2 text-sm bg-bobik-600 text-white">Guardar</Button>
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
              <tr className="border-b border-dark-700 text-gray-500">
                <th className="pb-2">Clave</th>
                <th className="pb-2">Valor</th>
                <th className="pb-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {memory.map((item, i) => (
                <tr key={i} className="border-b border-dark-800">
                  <td className="py-2 font-medium">{item.key}</td>
                  <td className="py-2 truncate max-w-[200px]">{item.value}</td>
                  <td className="py-2">
                    <Button onClick={() => deleteMem(item.key)} className="px-2 py-1 text-xs bg-red-600 hover:bg-red-500 text-white border border-red-600/30">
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

// ============================================================
// COMPONENTE: ADMINISTRACIÓN DEL SISTEMA
// ============================================================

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

  return (
    <Card>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-white">Administración del sistema</h2>
        <Button onClick={loadTools} className="px-3 py-2 text-sm bg-dark-800 hover:bg-dark-700 text-gray-300">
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
            <div key={i} className="p-4 border border-dark-700 rounded-lg bg-white/5">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <h3 className="font-medium text-gray-900">{tool.name}</h3>
                  <p className="text-sm text-gray-600">{tool.description}</p>
                  <p className="text-xs text-gray-500 mt-1">Categoría: {tool.category} • Nivel: {tool.permission_level}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={tool.allowed ? 'success' : 'error'}>{tool.allowed ? 'Habilitada' : 'Deshabilitada'}</Badge>
                </div>
              </div>

              <div className="flex gap-2 mb-3">
                {tool.examples && tool.examples.slice(0, 3).map((ex, j) => (
                  <Button key={j} onClick={() => runTool(tool.name, {})} className="px-3 py-1.5 text-xs bg-dark-800 hover:bg-dark-700 text-gray-300 border border-dark-700">
                    Ejecutar
                  </Button>
                ))}
              </div>

              {results[tool.name] && (
                <div className="mt-3 p-3 rounded bg-dark-800/50 text-xs overflow-x-auto">
                  <pre className="text-gray-400">{JSON.stringify(results[tool.name], null, 2)}</pre>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

// ============================================================
// APP PRINCIPAL
// ============================================================

export default function App() {
  const [view, setView] = useState('setup') // 'setup' | 'chat' | 'dashboard' | 'providers' | 'memory' | 'system'
  const [setupDone, setSetupDone] = useState(false)
  const [checkingSetup, setCheckingSetup] = useState(true)

  useEffect(() => {
    async function checkProviders() {
      try {
        const data = await api.listProviders()
        if (data && data.length > 0) {
          setSetupDone(true)
          setView('chat')
        } else {
          setSetupDone(false)
          setView('setup')
        }
      } catch (e) {
        setSetupDone(false)
        setView('setup')
      } finally {
        setCheckingSetup(false)
      }
    }
    checkProviders()
  }, [])

  return (
    <div className="min-h-screen bg-dark-950">
      {checkingSetup ? (
        <div className="flex items-center justify-center min-h-screen">
          <div className="text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-bobik-600 mx-auto mb-4"></div>
            <p className="text-gray-400">Cargando configuración...</p>
          </div>
        </div>
      ) : setupDone ? (
        <>
          <nav className="bg-dark-900 border-b border-dark-800 px-6 py-4">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setView('chat')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'chat' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
              >
                <Bot className="w-4 h-4 mr-2" /> Chat
              </button>
              <button
                onClick={() => setView('dashboard')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'dashboard' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
              >
                <LayoutDashboard className="w-4 h-4 mr-2" /> Diagnóstico
              </button>
              <button
                onClick={() => setView('providers')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'providers' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
              >
                <Globe className="w-4 h-4 mr-2" /> Proveedores
              </button>
              <button
                onClick={() => setView('memory')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'memory' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
              >
                <Brain className="w-4 h-4 mr-2" /> Memoria
              </button>
              <button
                onClick={() => setView('system')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'system' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
              >
                <Terminal className="w-4 h-4 mr-2" /> Sistema
              </button>
              <button
                onClick={() => setView('setup')}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${view === 'setup' ? 'bg-bobik-600 text-white' : 'text-gray-400 hover:bg-dark-800'}`}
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
