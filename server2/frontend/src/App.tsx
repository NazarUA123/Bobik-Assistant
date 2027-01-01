import {useEffect, useRef, useState} from 'react'
import TypingMessage from './components/TypingMessage'
import {ArrowUp, Check, Copy, Menu, MessageSquare, Mic, Plus, RefreshCw, Settings as SettingsIcon, ShieldCheck, Square, Trash2, Volume2, VolumeX, X, Pencil} from 'lucide-react'
import {api, json, request} from './services/api'
import {readSSE} from './services/stream.mjs'
import WakeCalibration from './components/WakeCalibration'
import GoogleCalendarPanel from './components/GoogleCalendarPanel'
import AppearanceSettings from './components/AppearanceSettings'

type Conversation = {id: string; title: string; updated: string}
type Message = {id: string; role: string; content: string; status: string; model?: string}
type Provider = {id: string; enabled: boolean; base_url: string; model: string; temperature: number | null; max_tokens: number; timeout: number; reasoning: string; has_key?: boolean; api_key?: string; clear_key?: boolean; status?: {state: string}}
type Configuration = {selected_provider: string; selection: string; routes: Record<string, string>; providers: Provider[]}
const names: Record<string, string> = {ollama: 'Ollama · Local', gemini: 'Google Gemini', openai: 'OpenAI compatible', groq: 'Groq', nvidia: 'NVIDIA NIM'}
const states: Record<string, string> = {pending: 'Pendiente de comprobar', valid: 'Conexión válida', rejected: 'API rechazada', unavailable: 'Proveedor no disponible', not_configured: 'API sin configurar', model_unavailable: 'Modelo no disponible', credential_unavailable: 'Credencial no recuperable', quota: 'Cuota agotada'}

function useSpeech(enabled: boolean, fail: (message: string) => void, language?: 'es' | 'uk') {
  const [speaking, setSpeaking] = useState(false)
  const active = useRef<{controller: AbortController; player?: HTMLAudioElement; url?: string} | null>(null)
  const allowed = useRef(enabled); allowed.current = enabled
  function stop() {
    const playback = active.current; active.current = null
    playback?.controller.abort(); playback?.player?.pause()
    if(playback?.url) URL.revokeObjectURL(playback.url)
    setSpeaking(false)
  }
  useEffect(() => {if(!enabled) stop()}, [enabled])
  useEffect(() => stop, [])
  async function speak(text: string) {
    stop()
    if(!allowed.current) return
    const playback = {controller: new AbortController()} as NonNullable<typeof active.current>
    active.current = playback
    const current = () => active.current === playback && allowed.current && !playback.controller.signal.aborted
    try {
      const response = await request(language ? '/audio/tts/preview' : '/audio/tts', {...json('POST', {text: text.slice(0, 5000), ...(language ? {language} : {})}), signal: playback.controller.signal})
      const blob = await response.blob()
      if(!current()) return
      playback.url = URL.createObjectURL(blob); playback.player = new Audio(playback.url)
      playback.player.onended = () => {if(current()) stop()}
      playback.player.onerror = () => {if(current()) {stop(); fail('No se pudo reproducir la voz')}}
      await playback.player.play()
      if(current()) setSpeaking(true)
    } catch(e) {
      if(active.current === playback) {const cancelled = playback.controller.signal.aborted; stop(); if(!cancelled) fail(String(e))}
    }
  }
  return {speaking, speak, stop}
}

function Cat({mode = 'normal', large = false}: {mode?: string; large?: boolean}) {
  const frame = useRef<HTMLIFrameElement>(null)
  function update() {
    const win = frame.current?.contentWindow as (Window & {setModo?: (mode: string) => void}) | null
    try {win?.setModo?.(mode)} catch {/* Frame still loading */}
  }
  useEffect(update, [mode])
  return <iframe ref={frame} onLoad={update} src="/bobik-original.html" title="Gato original de BOBIK" className={large ? 'cat large' : 'cat'} tabIndex={-1}/>
}

function CopyButton({text}: {text: string}) {
  const [copied, setCopied] = useState(false)
  return <button className="quiet" aria-label="Copiar respuesta" onClick={async () => {try {await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1800)} catch {setCopied(false)}}}>{copied ? <Check size={15}/> : <Copy size={15}/>} {copied ? 'Copiado' : 'Copiar'}</button>
}

function BrowserPairing() {
  const [pairing, setPairing] = useState<{code: string; expires: number} | null>(null)
  const [error, setError] = useState('')
  return <section><h2>Web de casa · Emparejar navegador</h2><p>Abre <a href="https://192.168.0.42:9443" target="_blank" rel="noopener noreferrer">https://192.168.0.42:9443</a> en el otro PC. Confía primero en el certificado HTTPS de BOBIK.</p><button onClick={() => api('/web/pairing', json('POST')).then(setPairing).catch(e => setError(String(e)))}>Crear código para otro PC</button>{pairing && <p role="status">Código de un solo uso: <strong style={{fontSize:28,letterSpacing:5}}>{pairing.code}</strong> · Válido hasta {new Date(pairing.expires * 1000).toLocaleTimeString('es-ES')}. Los códigos anteriores quedan anulados.</p>}{error && <p role="alert">{error}</p>}<p>Los navegadores emparejados comparten recetas, agenda y compra web. Android mantiene sus datos. Para revocarlos: scripts/pair-browser.ps1 -RevokeAll.</p></section>
}

function voiceQuality(id: string) {
  const quality = id.match(/-(high|medium|low|x_low)$/i)?.[1]?.toLowerCase()
  return ({high: 'Alta (HIGH)', medium: 'Media (MEDIUM)', low: 'Baja (LOW)', x_low: 'Muy baja (X_LOW)'} as Record<string, string>)[quality || ''] || 'Sin calidad indicada'
}

function voiceLocale(id: string) {
  return id.match(/^([a-z]{2,3}_[A-Z]{2})-/)?.[1]?.replace('_', '-') || 'Idioma sin indicar'
}

function voiceSettings(settings: any = {}) {
  const legacyUkrainian = settings.voice?.startsWith('uk_UA-')
  return {...settings, ukrainian_voice: settings.ukrainian_voice || (legacyUkrainian ? settings.voice : 'uk_UA-ukrainian_tts-medium'), ukrainian_speaker_id: settings.ukrainian_voice ? settings.ukrainian_speaker_id ?? null : settings.ukrainian_speaker_id ?? (legacyUkrainian ? settings.speaker_id ?? null : null)}
}

function ukrainianVoiceName(id: string) {
  return ({'uk_UA-tetiana-high': 'Tetiana', 'uk_UA-mykyta-high': 'Mykyta', 'uk_UA-lada-medium': 'Lada', 'uk_UA-ukrainian_tts-medium': 'Clásica · 3 hablantes'} as Record<string, string>)[id] || id
}

function ConfigurationPage({config, voice, onSave, onVoice, onVoiceRefresh, fail}: {config: Configuration; voice: any; onSave: (c: Configuration) => Promise<void>; onVoice: (v: any) => Promise<void>; onVoiceRefresh: () => Promise<void>; fail: (s: string) => void}) {
  const [draft, setDraft] = useState<Configuration>(structuredClone(config))
  const [models, setModels] = useState<any[]>([])
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [v, setV] = useState<any>(() => voiceSettings(voice?.settings))
  const [savedVoice, setSavedVoice] = useState<any>(() => voiceSettings(voice?.settings))
  const [voiceBusy, setVoiceBusy] = useState(false)
  const voiceSaveLock = useRef(false)
  const [voiceNotice, setVoiceNotice] = useState('')
  const [voiceError, setVoiceError] = useState('')
  const [devices, setDevices] = useState<any[]>([])
  const installedVoices = [...new Set<string>(voice?.tts?.voices || [])].sort((a, b) => Number(b.startsWith('es_ES-')) - Number(a.startsWith('es_ES-')) || a.localeCompare(b))
  const spanishVoices = installedVoices.filter(id => id.startsWith('es_'))
  const ukrainianVoices = installedVoices.filter(id => id.startsWith('uk_UA-'))
  const speakers: {id: number; name: string}[] = voice?.tts?.voice_speakers?.[v.voice] || []
  const ukrainianVoice = v.ukrainian_voice || (v.voice?.startsWith('uk_UA-') ? v.voice : 'uk_UA-ukrainian_tts-medium')
  const ukrainianSpeaker = v.ukrainian_voice ? v.ukrainian_speaker_id : v.voice?.startsWith('uk_UA-') ? v.speaker_id : null
  const ukrainianSpeakers: {id: number; name: string}[] = voice?.tts?.voice_speakers?.[ukrainianVoice] || []
  const voiceDirty = JSON.stringify(v) !== JSON.stringify(savedVoice)
  const voiceStatus = !voice ? 'Cargando ajustes de voz…' : voiceBusy ? 'Guardando preferencias de voz…' : voiceError || (voiceDirty ? 'Cambios sin guardar. Pulsa Guardar voz para aplicarlos.' : voiceNotice || 'No hay cambios sin guardar.')
  const preview = useSpeech(Boolean(voice), fail, 'es')
  const previewUk = useSpeech(Boolean(voice), fail, 'uk')
  useEffect(() => {if(voice) {const settings = voiceSettings(voice.settings); setV(settings); setSavedVoice(settings)}}, [Boolean(voice)])
  useEffect(() => setDraft(structuredClone(config)), [config])
  const p = draft.providers.find(p => p.id === draft.selected_provider)!
  const patch = (change: Partial<Provider>) => setDraft({...draft, providers: draft.providers.map(item => item.id === p.id ? {...item, ...change} : item)})
  function patchVoice(change: Record<string, unknown>) {
    setV({...v, ...change}); setVoiceError(''); setVoiceNotice('')
  }
  async function saveVoice() {
    if(!voice || voiceSaveLock.current) return
    voiceSaveLock.current = true
    setVoiceBusy(true); setVoiceError(''); setVoiceNotice('')
    try {
      await onVoice(v)
      setSavedVoice(v); setVoiceNotice('Preferencias de voz guardadas')
    } catch(e) {
      setVoiceError('No se pudo guardar la voz. Los cambios siguen sin guardar. ' + String(e))
    } finally {voiceSaveLock.current = false; setVoiceBusy(false)}
  }
  async function discover() {
    setBusy(true); setNotice('Comprobando proveedor…')
    try {
      const {has_key, status, ...safe} = p
      const result = await api('/settings/provider/models', json('POST', safe))
      setModels(result.models); setNotice(p.id === 'nvidia' && ['valid', 'pending'].includes(result.state) ? 'Catálogo disponible. Clave pendiente de validar con una respuesta.' : states[result.state] || result.state)
    } catch (e) {fail(String(e))} finally {setBusy(false)}
  }
  async function save() {
    setNotice('')
    if (p.id !== 'ollama' && !p.has_key && !p.api_key?.trim() && !p.clear_key) {
      fail('No hay una API key guardada. Introduce la clave y pulsa Guardar configuración.')
      return
    }
    if (p.clear_key && p.api_key?.trim()) {
      fail('Desmarca Eliminar credencial para guardar una clave nueva.')
      return
    }
    setBusy(true)
    try {
      await onSave(draft)
      setDraft(current => ({...current, providers: current.providers.map(({api_key, ...provider}) => provider)}))
      setNotice(p.clear_key ? 'Credencial eliminada del PC.' : 'Guardado en el PC. Consulta el estado de conexión en la cabecera.')
    } catch (e) {fail(String(e))} finally {setBusy(false)}
  }
  return <div className="settings-page"><div className="eyebrow">TU ASISTENTE, TUS REGLAS</div><h1>Ajustes</h1><p className="muted">Todo bajo tu control, desde este PC.</p>
    <AppearanceSettings/>
    <BrowserPairing/>
    <GoogleCalendarPanel admin/>
    <section><div className="section-title"><ShieldCheck/><div><h2>Inteligencia artificial</h2><p>Credenciales protegidas por Windows DPAPI.</p></div></div>
      <label>Proveedor<select disabled={busy} value={draft.selected_provider} onChange={e => {setDraft({...draft, selected_provider: e.target.value}); setModels([]); setNotice('')}}>{draft.providers.map(p => <option key={p.id} value={p.id}>{names[p.id]}</option>)}</select></label>
      {p.id === 'nvidia' && <p className="hint">Obtén tu clave y el ID de modelo en <a href="https://build.nvidia.com" target="_blank" rel="noopener noreferrer">build.nvidia.com</a>. URL habitual: https://integrate.api.nvidia.com/v1. El catálogo público no valida la clave ni consume inferencia; se comprueba al generar una respuesta.</p>}
      <label className="toggle"><input type="checkbox" checked={p.enabled} onChange={e => patch({enabled: e.target.checked})}/> Proveedor habilitado</label>
      <label>URL base<input type="url" value={p.base_url} onChange={e => patch({base_url: e.target.value})}/></label>
      {p.id !== 'ollama' && <><label>API key <span className="muted">{p.has_key ? '· Configurada; déjala vacía para conservarla' : '· Sin configurar'}</span><input type="password" autoComplete="new-password" spellCheck={false} value={p.api_key || ''} onChange={e => patch({api_key: e.target.value})} placeholder="Introduce la clave para guardarla en el PC"/></label><label className="toggle"><input type="checkbox" checked={p.clear_key || false} onChange={e => patch({clear_key: e.target.checked})}/> Eliminar la credencial guardada</label></>}
      <div className="model-row"><label>Modelo<input list="models" value={p.model} onChange={e => patch({model: e.target.value})} placeholder="Descubre modelos o introduce un ID"/><datalist id="models">{models.map(m => <option key={m.id} value={m.id}/>)}</datalist></label><button disabled={busy} onClick={discover}><RefreshCw size={16}/> Comprobar y listar</button></div>
      {models.length > 0 && <div className="catalog">{models.map(m => <button className={p.model === m.id ? 'selected' : ''} key={m.id} onClick={() => patch({model: m.id})}><strong>{m.id}</strong><small>{m.available ? <>Disponible</> : <>Disponibilidad sin verificar</>}</small><small>{m.context ? `${m.context} tokens · ` : ''}{m.billing}</small><small>{m.streaming === true ? 'Streaming' : 'Streaming: sin verificar'} · Herramientas: {m.tools === true ? 'Sí' : 'sin verificar'}</small></button>)}</div>}
      <div className="grid"><label>Temperatura (vacío: omitir)<input type="number" min="0" max="2" step="0.1" value={p.temperature ?? ''} onChange={e => patch({temperature: e.target.value === '' ? null : Number(e.target.value)})}/></label><label>Máximo de tokens<input type="number" min="1" max="32768" value={p.max_tokens} onChange={e => patch({max_tokens: Number(e.target.value)})}/></label><label>Timeout (segundos)<input type="number" min="3" max="300" value={p.timeout} onChange={e => patch({timeout: Number(e.target.value)})}/></label><label>Razonamiento<select value={p.reasoning} onChange={e => patch({reasoning: e.target.value})}><option value="none">Omitir parámetro</option><option value="low" disabled={p.id === 'nvidia'}>Bajo</option><option value="medium" disabled={p.id === 'nvidia'}>Medio</option><option value="high" disabled={p.id === 'nvidia'}>Alto</option></select></label></div>
      <p className="hint">Temperatura y razonamiento dependen del modelo. Si el proveedor los rechaza, omítelos. En NVIDIA se omite el parámetro de razonamiento; sus extensiones dependen del modelo. No se envían tus audios a estos proveedores.</p>
      <label>Selección de modelo<select value={draft.selection} onChange={e => setDraft({...draft, selection: e.target.value})}><option value="manual">Manual</option><option value="auto">Automática por tarea</option></select></label>
      {draft.selection === 'auto' && <div className="grid">{[['conversation','Conversación'], ['coding','Programación'], ['reasoning','Razonamiento'], ['local','Local · Ollama']].map(([key, title]) => <label key={key}>{title}<input value={draft.routes[key] || ''} placeholder="Modelo predeterminado del proveedor" onChange={e => {const routes = {...draft.routes}; if(e.target.value) routes[key] = e.target.value; else delete routes[key]; setDraft({...draft, routes})}}/></label>)}</div>}
      <p className="hint">El modo automático usa los modelos que asignes, sin cambiar de proveedor al fallar. La tarea Local usa Ollama de forma explícita. Consulta tarifas y cuotas en tu cuenta; no se garantiza gratuidad.</p>
      <div className="actions"><button className="primary" onClick={save} disabled={busy}>{busy ? 'Comprobando…' : 'Guardar configuración'}</button><span role="status">{notice}</span></div>
    </section>
    <section><fieldset disabled={!voice || voiceBusy} style={{border:0,padding:0,margin:0}}><h2>Voz local · Español y ucraniano</h2><p className="muted">Whisper multilingüe CPU int8 · Piper local. Los modelos se descargan solo con el procedimiento indicado en README.</p>
      <div className="status-grid"><span>Whisper: {voice?.stt.available ? 'Disponible' : 'Falta dependencia o modelo'}</span><span>Piper: {voice?.tts.available ? 'Disponible' : 'Falta dependencia o voz'}</span></div>
      <label className="toggle"><input type="checkbox" checked={v.tts_enabled || false} onChange={e => patchVoice({tts_enabled: e.target.checked})}/> Respuestas habladas con Piper</label>
      <label>Idioma de voz y respuesta<select value={v.language || 'es'} onChange={e => patchVoice({language: e.target.value})}><option value="es">Español</option><option value="uk">Ucraniano · Українська</option><option value="auto">Automático · español / ucraniano</option></select></label>
      <p className="hint">Controla Whisper y el idioma del modelo. BOBIK responde solo en español o ucraniano; en automático, otros idiomas reciben respuesta en español. Las órdenes generales y los menús siguen en español.</p>
      <label>Voz española<select value={v.voice || ''} disabled={!spanishVoices.length} aria-describedby="piper-voice-help" onChange={e => patchVoice({voice: e.target.value, speaker_id: null})}>
        <option value="" disabled>{spanishVoices.length ? 'Selecciona una voz española instalada' : 'No hay voces españolas instaladas'}</option>
        {v.voice && !spanishVoices.includes(v.voice) && <option value={v.voice}>{v.voice} · {installedVoices.includes(v.voice) ? 'Selección anterior' : 'Sin instalar'}</option>}
        {spanishVoices.map(id => <option key={id} value={id}>{id} · {voiceLocale(id)} · Calidad {voiceQuality(id)}</option>)}
      </select></label>
      {speakers.length > 0 && <label>Hablante español<select value={v.speaker_id ?? ''} onChange={e => patchVoice({speaker_id: e.target.value === '' ? null : Number(e.target.value)})}><option value="">Predeterminado del modelo</option>{speakers.map(s => <option key={s.id} value={s.id}>{s.name === 'F' ? 'Femenina' : s.name === 'M' ? 'Masculina' : s.name} · {s.id}</option>)}</select></label>}
      <label>Voz ucraniana<select value={ukrainianVoice} disabled={!ukrainianVoices.length} aria-describedby="piper-voice-help" onChange={e => patchVoice({ukrainian_voice: e.target.value, ukrainian_speaker_id: null})}>
        {!ukrainianVoices.includes(ukrainianVoice) && <option value={ukrainianVoice}>{ukrainianVoiceName(ukrainianVoice)} · Sin instalar</option>}
        {ukrainianVoices.map(id => <option key={id} value={id}>{ukrainianVoiceName(id)} · Calidad {voiceQuality(id)} · {id}</option>)}
      </select></label>
      <label>Hablante ucraniano<select value={ukrainianSpeaker ?? ''} disabled={!ukrainianSpeakers.length} onChange={e => patchVoice({ukrainian_voice: ukrainianVoice, ukrainian_speaker_id: e.target.value === '' ? null : Number(e.target.value)})}><option value="">Predeterminado del modelo</option>{ukrainianSpeakers.map(s => <option key={s.id} value={s.id}>{s.name} · {s.id}</option>)}</select></label>
      <p className="hint" id="piper-voice-help">{spanishVoices.length} voces españolas y {ukrainianVoices.length} ucranianas instaladas. Cada idioma conserva su voz y su hablante. En automático, BOBIK usa la voz correspondiente al idioma de la respuesta. Guarda los cambios antes de probar la voz.</p>
      <div className="actions wrap"><button className="primary" disabled={!voice || voiceBusy} aria-describedby="voice-save-status" onClick={saveVoice}>{voiceBusy ? 'Guardando voz…' : 'Guardar voz'}</button><button disabled={voiceDirty || voiceBusy} onClick={() => {previewUk.stop(); void preview.speak('Hola, soy BOBIK. Mi voz se genera en este PC.')}}>Probar español guardado</button><button disabled={voiceDirty || voiceBusy} onClick={() => {preview.stop(); void previewUk.speak('Привіт, я Бобік. Мій голос створюється на цьому комп’ютері.')}}>Probar ucraniano guardado</button><span id="voice-save-status" role={voiceError ? 'alert' : 'status'} aria-live={voiceError ? 'assertive' : 'polite'}>{voiceStatus}</span></div>
      <details><summary>Introducir un ID de voz española manualmente</summary><label>ID de voz española<input value={v.voice || ''} onChange={e => patchVoice({voice: e.target.value, speaker_id: null})} placeholder="ID exacto de una voz española instalada" spellCheck={false}/></label><p className="hint">Escribir un ID no descarga la voz. Instala sus archivos antes de probarla.</p></details>
      <div className="grid"><label>Velocidad<input type="range" min="0.5" max="2" step="0.05" value={v.speed || 1} onChange={e => patchVoice({speed: Number(e.target.value)})}/>{v.speed}×</label><label>Volumen<input type="range" min="0" max="1" step="0.05" value={v.volume ?? 0.85} onChange={e => patchVoice({volume: Number(e.target.value)})}/>{Math.round((v.volume ?? 0.85)*100)}%</label></div>
      <h3>Activación en este PC</h3><label>Modelo de activación<select value={v.wake_model || 'auto'} onChange={e => patchVoice({wake_model: e.target.value})}><option value="auto">Modelo local · piloto sintético experimental si no hay modelo propio</option><option value="user_candidate">Mi candidato entrenado · requiere grabar y entrenar antes</option></select></label><p className="hint">Entrenar no selecciona el candidato. Para probarlo, elige Mi candidato entrenado, guarda y activa openWakeWord de forma explícita. Un candidato sin archivos o sin validación real no estará listo para uso habitual.</p><label>Motor<select value={v.wake_engine || 'whisper'} onChange={e => patchVoice({wake_engine: e.target.value})}><option value="whisper">Whisper · detección de «BOBIK» cada 3 segundos</option><option value="openwakeword">openWakeWord · experimental, necesita calibración con tu voz</option></select></label>
      <p className="hint">Whisper es una alternativa de mayor consumo y latencia. El modelo personalizado openWakeWord es experimental y necesita calibración con voz real y evaluación local. El micrófono del PC se abre al pulsar Activar y se cierra al detener.</p>
      <div className="model-row"><label>Micrófono del PC<select value={v.input_device ?? ''} onChange={e => patchVoice({input_device: e.target.value === '' ? null : Number(e.target.value)})}><option value="">Dispositivo predeterminado</option>{devices.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label><button onClick={() => api('/audio/devices').then(r => {setDevices(r.devices); if(r.error) fail(r.error)}).catch(e => fail(String(e)))}>Detectar dispositivos</button></div>
      <label>Sensibilidad openWakeWord<input type="range" min="0.1" max="0.99" step="0.01" value={v.sensitivity || 0.65} onChange={e => patchVoice({sensitivity: Number(e.target.value)})}/>{v.sensitivity}</label>
      {(v.wake_engine === 'openwakeword' || voice?.wakeword.validation === 'synthetic_only_experimental') && <p role="status" className="hint">openWakeWord experimental: el modelo inicial solo usa voz sintética y puede producir falsas activaciones. Graba tus muestras más abajo y evalúa el candidato. Activar aquí es una prueba voluntaria; no confirma fiabilidad ni activa automáticamente un candidato.</p>}
      <div className="actions wrap"><button disabled={!voice || voiceBusy} aria-describedby="voice-save-status" onClick={saveVoice}>{voiceBusy ? 'Guardando voz…' : 'Guardar voz y activación'}</button><button onClick={() => api('/voice/wakeword/' + (voice?.wakeword.running ? 'stop' : 'start'), json('POST')).then(() => onVoiceRefresh()).catch(e => fail(String(e)))}>{voice?.wakeword.running ? 'Detener activación PC' : 'Activar BOBIK en PC'}</button></div>
      <p role="status">{voice?.wakeword.running ? `Escucha PC activa · ${voice.wakeword.state}` : 'Escucha PC desactivada'} {voice?.wakeword.error}</p>
      <WakeCalibration/>
    </fieldset></section><section><h2>Dispositivos y automatización</h2><p>La web de casa usa HTTPS y emparejamiento de navegador. Los ajustes privados permanecen en este PC. Home Assistant dispone de un adaptador separado; todavía no está conectado a tu instalación.</p><p className="hint">La aplicación Android conserva su conexión y sus datos. En la web, deja la pestaña abierta para voz y avisos; los avisos no suenan con la pestaña cerrada.</p></section>
  </div>
}

export default function App() {
  const [page, setPage] = useState<'chat'|'settings'>('chat')
  const [config, setConfig] = useState<Configuration | null>(null)
  const [voice, setVoice] = useState<any>(null)
  const [history, setHistory] = useState<Conversation[]>([])
  const [cid, setCid] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [recording, setRecording] = useState(false)
  const [transcribing, setTranscribing] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [task, setTask] = useState('auto')
  const [error, setError] = useState('')
  const [sidebar, setSidebar] = useState(false)
  const abort = useRef<AbortController | null>(null)
  const sttAbort = useRef<AbortController | null>(null)
  const rid = useRef<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const micStream = useRef<MediaStream | null>(null)
  const recordTimer = useRef<ReturnType<typeof setTimeout>>()
  const sendLock = useRef(false)
  const historyLock = useRef(false)
  const historyVersion = useRef(0)
  const bottom = useRef<HTMLDivElement>(null)
  const chatScroll = useRef<HTMLDivElement>(null), following = useRef(true)
  const lastScrollTop = useRef(0)
  const listVersion = useRef(0)
  const fail = (e: string) => setError(e.replace(/^Error: /, ''))
  const speech = useSpeech(Boolean(voice?.settings.tts_enabled), fail)
  const {speaking, speak} = speech
  const refreshHistory = async () => {const version = ++historyVersion.current; const rows = await api<Conversation[]>('/chat/history'); if(version === historyVersion.current) setHistory(rows)}
  const refreshConfig = () => api<Configuration>('/settings').then(setConfig)
  useEffect(() => {
    Promise.all([refreshConfig(), refreshHistory(), api('/voice/status').then(setVoice)]).catch(e => fail(String(e)))
    return () => {abort.current?.abort(); sttAbort.current?.abort(); clearTimeout(recordTimer.current); if(recorder.current?.state === 'recording') {recorder.current.onstop = null; recorder.current.stop()} micStream.current?.getTracks().forEach(t => t.stop())}
  }, [])
  useEffect(() => {
    const viewport = chatScroll.current, content = viewport?.querySelector('.messages')
    if (!viewport || !content) return
    let frame = 0
    const follow = () => {
      if (!following.current || frame) return
      frame = requestAnimationFrame(() => {frame = 0; if (following.current) viewport.scrollTo({top:viewport.scrollHeight, behavior:'instant'})})
    }
    const observer = new ResizeObserver(follow); observer.observe(content); follow()
    return () => {observer.disconnect(); cancelAnimationFrame(frame)}
  }, [page, cid, Boolean(config), messages.length])
  useEffect(() => {
    if(!voice?.wakeword.running) return
    const timer = setInterval(() => api('/voice/status').then(setVoice).then(refreshHistory).catch(e => fail(String(e))), 2500)
    return () => clearInterval(timer)
  }, [voice?.wakeword.running])
  async function select(id: string | null) {
    if(sendLock.current || recording || transcribing) return
    speech.stop()
    following.current = true; lastScrollTop.current = 0
    const version = ++listVersion.current
    setCid(id); setPage('chat'); setSidebar(false); setError(''); setMessages([])
    historyLock.current = Boolean(id); setLoadingHistory(Boolean(id))
    if(id) {try {const rows = await api<Message[]>('/chat/history?conversation_id='+encodeURIComponent(id)); if(version === listVersion.current) setMessages(rows)} catch(e) {if(version === listVersion.current) fail(String(e))} finally {if(version === listVersion.current) {historyLock.current = false; setLoadingHistory(false)}}}
  }
  async function send(retry = false) {
    if(sendLock.current || historyLock.current || recording || transcribing || (!retry && !draft.trim())) return
    sendLock.current = true; speech.stop(); following.current = true
    const version = ++listVersion.current
    const text = draft.trim(); setDraft(''); setError(''); setBusy(true); rid.current = null
    abort.current = new AbortController()
    let answer = ''; let conversationId = cid; let complete = false; let actualProvider: string | undefined
    if(!retry) setMessages(old => [...old,{id:'local-user-'+Date.now(),role:'user',content:text,status:'complete'}])
    try {
      const response = await request('/chat',{...json('POST',{conversation_id:cid,message:retry ? 'retry' : text,task,retry}),signal:abort.current.signal})
      await readSSE(response,(event: any) => {
        rid.current = event.request_id; conversationId = event.conversation_id; setCid(event.conversation_id)
        if(event.type === 'start') actualProvider = event.provider
        if(event.type === 'start') setMessages(old => [...old,{id:event.message_id,role:'assistant',content:'',status:'generating',model:event.model}])
        if(event.type === 'delta') {answer += event.text; const value = answer; setMessages(old => old.map(m => m.id === event.message_id ? {...m,content:value} : m))}
        if(event.type === 'error') fail(event.message + ' ('+event.code+')')
        if(event.type === 'done') {complete = true; if(actualProvider) setConfig(current => current ? {...current, providers: current.providers.map(provider => provider.id === actualProvider ? {...provider, status: {state: 'valid'}} : provider)} : current)}
      })
    } catch(e) {if(!(e instanceof DOMException && e.name === 'AbortError')) fail(String(e))}
    finally {
      rid.current = null
      if(conversationId) {try {const rows = await api<Message[]>('/chat/history?conversation_id='+encodeURIComponent(conversationId)); if(version === listVersion.current) setMessages(rows)} catch(e) {fail(String(e))}}
      await refreshHistory().catch(e => fail(String(e)))
      sendLock.current = false; setBusy(false)
    }
    if(complete && version === listVersion.current) void speak(answer)
  }
  async function stop() {
    if(rid.current) {try {await api('/chat/requests/'+rid.current+'/cancel',json('POST'))} catch(e) {fail(String(e)); abort.current?.abort()}}
    else abort.current?.abort()
  }
  async function microphone() {
    if(recording) {recorder.current?.stop(); return}
    if(sendLock.current || historyLock.current || transcribing || !voice?.stt.available) return
    try {
      if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('El navegador necesita acceso local seguro y permiso de micrófono')
      const stream = await navigator.mediaDevices.getUserMedia({audio:true}); micStream.current = stream
      const rec = new MediaRecorder(stream); recorder.current = rec
      const chunks: Blob[] = []; rec.ondataavailable = event => {if(event.data.size) chunks.push(event.data)}
      rec.onstop = async () => {
        clearTimeout(recordTimer.current); stream.getTracks().forEach(t => t.stop()); setRecording(false); setTranscribing(true)
        sttAbort.current = new AbortController()
        try {const result = await api('/audio/stt',{method:'POST',body:new Blob(chunks,{type:rec.mimeType}),signal:sttAbort.current.signal}); if(result.text) setDraft(old => (old+' '+result.text).trim()); else fail('No se detectó voz. Inténtalo de nuevo.')} catch(e) {if(!(e instanceof DOMException && e.name === 'AbortError')) fail(String(e))} finally {setTranscribing(false)}
      }
      rec.start(); setRecording(true); setError(''); recordTimer.current = setTimeout(() => {if(rec.state === 'recording') rec.stop()},30000)
    } catch(e) {micStream.current?.getTracks().forEach(t => t.stop()); fail(String(e))}
  }
  const selected = config?.providers.find(p => p.id === config.selected_provider)
  const mode = recording ? 'escuchar' : busy || transcribing ? 'pensar' : speaking ? 'hablar' : 'normal'
  return <div className="app">
    {sidebar && <button className="scrim" aria-label="Cerrar menú" onClick={() => setSidebar(false)}/>}
    <aside className={sidebar ? 'open' : ''}><button className="brand" onClick={() => select(null)}><Cat/><div><strong>BOBIK<span>2.0</span></strong><small>Tu espacio local</small></div></button><button className="new-chat" disabled={busy} onClick={() => select(null)}><Plus size={18}/> Nueva conversación</button><div className="sidebar-label">CONVERSACIONES</div><nav>{history.map(c => <div className={'conversation '+(cid === c.id && page === 'chat' ? 'active' : '')} key={c.id}><button disabled={busy} onClick={() => select(c.id)}><MessageSquare size={15}/><span>{c.title}</span></button><button disabled={busy} aria-label={'Renombrar '+c.title} className="mini" onClick={async () => {const title = prompt('Nombre de la conversación', c.title); if(title?.trim()) try {await api('/chat/'+c.id,json('PATCH',{title:title.trim()})); await refreshHistory()} catch(e) {fail(String(e))}}}><Pencil size={13}/></button><button disabled={busy} aria-label={'Eliminar '+c.title} className="mini" onClick={async () => {if(confirm('¿Eliminar esta conversación y sus mensajes?')) try {await api('/chat/'+c.id,{method:'DELETE'}); if(cid === c.id) await select(null); await refreshHistory()} catch(e) {fail(String(e))}}}><Trash2 size={13}/></button></div>)}</nav><div className="sidebar-bottom"><button className={page === 'settings' ? 'active' : ''} onClick={() => {setPage('settings'); setSidebar(false)}}><SettingsIcon size={18}/> Ajustes</button><div className="local-badge"><span/> SERVIDOR EN ESTE PC</div></div></aside>
    <main><header><div className="header-left"><button className="mobile-menu quiet" aria-label="Abrir menú" onClick={() => setSidebar(true)}><Menu/></button><strong>{page === 'chat' ? 'BOBIK' : 'Configuración'}</strong><span className="provider-pill">{selected ? names[selected.id] : 'Conectando…'}</span></div><span className="connection">{selected ? states[selected.status?.state || 'pending'] || 'Pendiente de comprobar' : 'Conectando'}</span></header>
    {error && <div className="error" role="alert"><span>{error}</span><button aria-label="Cerrar aviso" onClick={() => setError('')}><X size={16}/></button></div>}
    {!config ? <div className="welcome"><Cat large mode="pensar"/><h1>Conectando con tu PC…</h1><button onClick={() => {void refreshConfig().catch(e => fail(String(e))); void refreshHistory().catch(e => fail(String(e)))}}>Reconectar</button></div> : page === 'settings' ? <ConfigurationPage key={config.selected_provider} onVoiceRefresh={async () => {setVoice(await api('/voice/status'))}} config={config} voice={voice} fail={fail} onSave={async c => {const safe = {...c,providers:c.providers.map(({has_key,status,...p}) => p)}; setConfig(await api('/settings',json('PUT',safe)))}} onVoice={async v => {if(!v.tts_enabled) speech.stop(); await api('/voice/settings',json('PUT',v)); setVoice(await api('/voice/status'))}}/> : <><div className="chat-scroll" ref={chatScroll} onScroll={e => {const node = e.currentTarget, gap = node.scrollHeight - node.scrollTop - node.clientHeight; if (gap < 8) following.current = true; else if (node.scrollTop < lastScrollTop.current - 1) following.current = false; lastScrollTop.current = node.scrollTop}} key={cid || 'new'}>
      {loadingHistory ? <p role="status">Cargando conversación…</p> : messages.length === 0 ? <div className="welcome"><div className="orb"><Cat large mode={mode}/></div><div className="eyebrow">SIEMPRE CERCA. EN TU PC.</div><h1>¿Qué hacemos hoy?</h1><p>Un lugar para pensar, crear y conversar.<br/>Tu voz se procesa aquí.</p><div className="suggestions">{['Ayúdame a organizar mi día','Explícame algo que me sorprenda','Vamos a programar juntos'].map(s => <button key={s} onClick={() => setDraft(s)}>{s}<ArrowUp size={15}/></button>)}</div>{(!selected?.model || selected.id !== 'ollama' && !selected.has_key) && <button className="setup-hint" onClick={() => setPage('settings')}>Elige un modelo en Ajustes para comenzar →</button>}</div> : <div className="messages">{messages.map(m => <article className={'message '+m.role} key={m.id}>{m.role === 'assistant' && <div className="message-brand"><span className="avatar">B</span><strong>BOBIK</strong><small>{m.model}</small></div>}<div className="message-content">{m.role === 'assistant' ? <TypingMessage text={m.content} active={busy && m.status === 'generating' && m.id === messages[messages.length - 1]?.id} components={{a: props => <a {...props} target="_blank" rel="noopener noreferrer"/>, pre: ({children}) => <div className="code-block"><pre>{children}</pre></div>}}/> : m.content}</div>{m.role === 'assistant' && m.content && <div className="message-actions"><CopyButton text={m.content}/>{!busy && <button className="quiet" onClick={() => speak(m.content)} aria-label="Leer respuesta"><Volume2 size={15}/></button>}{m.status !== 'complete' && <small>{m.status === 'generating' ? 'Generando…' : 'Respuesta parcial · '+m.status}</small>}</div>}</article>)}<div ref={bottom}/></div>}
      </div><div className="composer-area">{!busy && !loadingHistory && messages.some(m => m.role === 'user') && <button className="retry quiet" onClick={() => send(true)}><RefreshCw size={14}/> Reintentar última respuesta</button>}<div className={'composer '+(recording ? 'listening' : '')}><textarea aria-label="Mensaje para BOBIK" value={draft} onChange={e => setDraft(e.target.value)} placeholder={recording ? 'Te escucho…' : transcribing ? 'Transcribiendo en este PC…' : 'Escribe a BOBIK…'} rows={2} onKeyDown={e => {if(e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {e.preventDefault(); void send()}}}/><div className="composer-controls"><div className="composer-options"><button disabled={busy || loadingHistory || transcribing || !voice?.stt.available} className={'quiet mic '+(recording?'recording':'')} onClick={microphone} aria-label={recording ? 'Detener grabación' : 'Grabar voz'}>{recording ? <Square size={17}/> : <Mic size={19}/>}</button><button disabled={!voice} className="quiet" aria-label={voice?.settings.tts_enabled ? 'Desactivar voz' : 'Activar voz'} onClick={async () => {speech.stop(); try {setVoice(await api('/voice/settings',json('PUT',{...voice.settings,tts_enabled:!voice.settings.tts_enabled})))} catch(e) {fail(String(e))}}}>{voice?.settings.tts_enabled ? <Volume2 size={19}/> : <VolumeX size={19}/>}</button><select aria-label="Tipo de tarea" value={task} onChange={e => setTask(e.target.value)} disabled={busy}><option value="auto">Detectar tarea</option><option value="conversation">Conversación</option><option value="coding">Programación</option><option value="reasoning">Razonamiento</option><option value="local">Local · Ollama</option></select></div>{transcribing ? <button onClick={() => sttAbort.current?.abort()}>Cancelar transcripción</button> : busy ? <button className="send stop" onClick={stop} aria-label="Detener generación"><Square size={18}/></button> : <button className="send" onClick={() => send()} disabled={!draft.trim() || recording || loadingHistory} aria-label="Enviar mensaje"><ArrowUp size={21}/></button>}</div></div><div className="composer-footer"><span>{recording ? '● Grabando · máximo 30 s' : transcribing ? 'Whisper local · procesando audio' : speaking ? '▂ ▅ █ ▅ ▂ Piper está hablando' : selected?.model || 'Selecciona un modelo en Ajustes'}</span><span>Enter enviar · Shift + Enter nueva línea</span></div></div></>}
    </main></div>
}
