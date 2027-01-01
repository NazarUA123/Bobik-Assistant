import {useEffect, useRef, useState} from 'react'
import TypingMessage from './components/TypingMessage'
import {api, json, request} from './services/api'
import {readSSE} from './services/stream.mjs'
import {BrowserVoice} from './services/browserVoice'
import GoogleCalendarPanel, {calendarTime, type CalendarState} from './components/GoogleCalendarPanel'
import './web.css'
import AppearanceSettings from './components/AppearanceSettings'

type Page = 'home' | 'chat' | 'weather' | 'recipes' | 'agenda' | 'shopping' | 'settings' | 'help' | 'search' | 'menu'
type Recipe = {id: string; title: string; servings: number; ingredients: string[]; steps: string[]}
type Entry = {id: string; name: string; completed: boolean}
type Alarm = {id: string; title: string; due_at_ms: number; kind: string; dismissed: boolean}
type Data = {shopping: Entry[]; recipes: Recipe[]; agenda: Alarm[]}
const titles: Record<Page, string> = {home:'Tu compañero de cada día', chat:'Conversación', weather:'El tiempo en Móstoles', recipes:'Tu cocina', agenda:'Tus avisos', shopping:'Lista de la compra', settings:'Ajustes', help:'Teclado y voz', search:'Búsqueda en internet', menu:'¿Qué hacemos?'}
const sections: Page[] = ['home', 'chat', 'weather', 'recipes', 'agenda', 'shopping', 'settings']
const labels: Record<string, string> = {home:'Inicio', chat:'Conversar', weather:'Tiempo', recipes:'Recetas', agenda:'Agenda', shopping:'Compra', settings:'Ajustes'}
const empty: Data = {shopping: [], recipes: [], agenda: []}
const fold = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const stamp = (n: number) => new Date(n).toLocaleString('es-ES', {day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'})

function Drum({value}: {value: string}) {
  const [display, setDisplay] = useState('0'.repeat(value.length))
  useEffect(() => {const timer = setTimeout(() => setDisplay(value), 70); return () => clearTimeout(timer)}, [value])
  return <span className="drum" aria-label={value}>{[...value].map((c, i) => /\d/.test(c) ? <span className="drum-window" aria-hidden="true" key={i}><span className="drum-strip" style={{transform:`translateY(-${Number(display[i]) * 10 || 0}%)`}}>{[...Array(10)].map((_, d) => <span key={d}>{d}</span>)}</span></span> : <span key={i} aria-hidden="true">{c}</span>)}</span>
}

export default function WebApp() {
  const [paired, setPaired] = useState<boolean | null>(null), [code, setCode] = useState('')
  const [page, setPage] = useState<Page>('home'), [data, setData] = useState<Data>(empty)
  const [status, setStatus] = useState('Micrófono desactivado'), [error, setError] = useState(''), [draft, setDraft] = useState('')
  const [messages, setMessages] = useState<{role: string; content: string}[]>([]), [busy, setBusy] = useState(false)
  const [weather, setWeather] = useState<any>(null), [hour, setHour] = useState(-1), [search, setSearch] = useState<any>(null)
  const [recipe, setRecipe] = useState<Recipe | null>(null), [step, setStep] = useState(-1)
  const [live, setLive] = useState<'follow_up'|'auto'|'off'>('follow_up'), [volume, setVolume] = useState(.95), [spoken, setSpoken] = useState(true)
  const [active, setActive] = useState(false), [now, setNow] = useState(Date.now()), [notices, setNotices] = useState<Alarm[]>([])
  const [dnd, setDnd] = useState(localStorage.getItem('bobik-web-dnd') === 'true')
  const [histories, setHistories] = useState<{id: string; title: string}[]>([])
  const cid = useRef<string | null>(localStorage.getItem('bobik-web-cid')), epoch = useRef(0), locked = useRef(false)
  const historyPending = useRef(false), historyVersion = useRef(0)
  const controller = useRef<AbortController | null>(null), rid = useRef<string | null>(null), lastReply = useRef('')
  const heading = useRef<HTMLHeadingElement>(null), input = useRef<HTMLInputElement>(null), cat = useRef<HTMLIFrameElement>(null)
  const apiRef = useRef<any>({}), wakeLock = useRef<any>(null), alarmIds = useRef(new Set<string>())
  const alarmPanel = useRef<HTMLDivElement>(null)
  const voice = useRef<BrowserVoice | null>(null)
  if (!voice.current) voice.current = new BrowserVoice(status => {setStatus(status); setActive(voice.current?.active ?? false)}, text => apiRef.current.send(text), setError, () => apiRef.current.cancel())
  const engine = voice.current
  const failure = (e: unknown) => {const text = String(e).replace(/^Error: /, ''); setError(text); if (/browser_pairing_required/.test(text)) {engine.stop(); setActive(false); setPaired(false)}}
  function remember(id: string | null) {cid.current = id; if (id) localStorage.setItem('bobik-web-cid', id); else localStorage.removeItem('bobik-web-cid')}
  function go(target: Page) {
    if (historyPending.current) {historyVersion.current++; historyPending.current = false}
    setPage(target); setError('')
  }
  function cancel() {
    epoch.current++; locked.current = false; setBusy(false); controller.current?.abort()
    historyVersion.current++; historyPending.current = false
    if (rid.current) void api('/chat/requests/' + rid.current + '/cancel', json('POST')).catch(() => {})
    rid.current = null
  }
  function stop(home = false) {cancel(); engine.stop(); setActive(false); if (home) go('home')}
  async function enable(command = false) {if (dnd || !paired) return; try {setError(''); await engine.enable(command); setActive(engine.active)} catch(e) {failure(e)}}
  function toggleDnd() {
    const value = !dnd; stop(true); setDnd(value); localStorage.setItem('bobik-web-dnd', String(value))
    setStatus(value ? 'No molestar · micrófono apagado' : 'Micrófono desactivado · pulsa F2 o F4 para activarlo')
  }
  async function refresh() {const state = await api<Data>('/web/state'); setData(state); return state}
  async function mutation(action: any) {const result = await api('/web/action', json('POST', action)); setData(result.state); return result}
  async function history() {setHistories(await api('/chat/history'))}
  async function openHistory(id: string) {
    if (locked.current) return
    const version = ++historyVersion.current; historyPending.current = true; engine.stopSpeech()
    try {
      const rows = await api('/chat/history?conversation_id=' + encodeURIComponent(id))
      if (version !== historyVersion.current) return
      historyPending.current = false; remember(id); setMessages(rows); go('chat')
    } catch(e) {if (version === historyVersion.current) failure(e)}
    finally {if (version === historyVersion.current) historyPending.current = false}
  }
  async function speak(text: string) {lastReply.current = text; if (spoken) await engine.say(text); else setStatus('Respuesta lista')}

  async function execute(a: any, reply: string): Promise<string> {
    switch (a.type) {
      case 'navigate': {
        const destinations: Record<string, Page> = {home:'home', back:'home', menu:'menu', chat:'chat', recipes:'recipes', agenda:'agenda', settings:'settings', voice_settings:'settings', live_settings:'settings', system_settings:'settings', button_settings:'help'}
        if (a.destination === 'hands_free_on') {await enable(); return 'Manos libres activado. Di BOBIK.'}
        if (a.destination === 'hands_free_off') {engine.stop(); setActive(false); return 'Manos libres desactivado.'}
        if (a.destination === 'screen_awake_on') {await keepAwake(); return 'Pantalla activa mientras el navegador lo permita.'}
        if (a.destination === 'screen_awake_off') {await wakeLock.current?.release(); return 'Bloqueo de suspensión liberado.'}
        go(destinations[a.destination] || 'home'); return a.destination === 'back' || a.destination === 'home' ? 'Ya estás en el inicio.' : 'Abriendo ' + titles[destinations[a.destination] || 'home'] + '.'
      }
      case 'close_panel': go('home'); return 'Panel cerrado.'
      case 'help': go('help'); return 'F2 para hablar, F8 para detener, Escape para cerrar y Alt Inicio para volver al gato. También puedes decir abre ajustes, recetas, agenda o lista de la compra.'
      case 'new_conversation': remember(null); setMessages([]); go('chat'); return 'Empezamos una nueva conversación.'
      case 'repeat_response': return lastReply.current || 'Todavía no hay una respuesta para repetir.'
      case 'weather': setWeather(a); setHour(-1); go('weather'); return reply
      case 'search_results': setSearch(a); go('search'); return reply
      case 'volume': {
        const value = Math.max(0, Math.min(1, engine.volume + (a.direction === 'up' ? .1 : -.1)))
        engine.setVolume(value); setVolume(value); return `Volumen de BOBIK al ${Math.round(value * 100)} por ciento. El volumen de Windows se controla con sus teclas.`
      }
      case 'live': setLive(a.mode); engine.live = a.mode; return a.mode === 'off' ? 'Live desactivado.' : a.mode === 'auto' ? 'Live automático activado.' : 'Live de seguimiento activado, con ocho segundos para continuar.'
      case 'schedule': {const r = await mutation(a); go('agenda'); return r.reply}
      case 'google_calendar': {
        go('agenda')
        const calendar = await api<CalendarState>('/calendar/google/events')
        if (!calendar.connected) return 'Google Calendar aún no está conectado. Configúralo y autoriza tu cuenta desde Ajustes en localhost:3000, en el PC servidor. Tus avisos locales siguen disponibles.'
        if (!calendar.last_sync) return calendar.error || 'Google está autorizado, pero todavía no hay una sincronización completa de eventos.'
        const events = calendar.events || []
        const copy = 'Última sincronización: ' + new Date(calendar.last_sync * 1000).toLocaleString('es-ES') + '. '
        return (calendar.error ? calendar.error + ' Se muestra la última copia completa. ' : '') + copy + (events.length ? events.length + ' eventos en el calendario sincronizado. ' + events.slice(0, 5).map(event => event.title + ', ' + calendarTime(event)).join('. ') : 'No hay eventos en los próximos 90 días.')
      }
      case 'agenda': go('agenda'); return data.agenda.filter(x => !x.dismissed).length + ' avisos en la agenda web. Los avisos del móvil permanecen en el móvil.'
      case 'shopping_list': {
        const current = await refresh(); go('shopping')
        const start = Math.max(0, ((a.page || 1) - 1) * 10), rows = current.shopping.slice(start, start + 10)
        return current.shopping.length ? `Página ${a.page || 1}. ` + (rows.map(x => x.name + (x.completed ? ', comprado' : ', pendiente')).join('. ') || 'No hay productos en esta página.') : 'La lista está vacía.'
      }
      case 'shopping_add': case 'shopping_remove': case 'shopping_check': case 'shopping_clear': {const r = await mutation(a); go('shopping'); return r.reply}
      case 'recipe': {const r = await mutation(a); setRecipe(r.state.recipes[0]); setStep(-1); go('recipes'); return r.reply + ' Ingredientes: ' + a.recipe.ingredients.join('. ')}
      case 'recipes': go('recipes'); setRecipe(null); return data.recipes.length ? data.recipes.map((r, i) => `${i + 1}. ${r.title}`).join('. ') : 'No hay recetas web guardadas. Pídeme crear una receta.'
      case 'recipe_open': {
        const r = a.index ? data.recipes[a.index - 1] : data.recipes.find(x => fold(x.title).includes(fold(a.name || '')))
        if (!r) return 'No encuentro esa receta guardada en la web.'
        setRecipe(r); setStep(-1); go('recipes'); return r.title + '. Ingredientes: ' + r.ingredients.join('. ')
      }
      case 'recipe_step': {
        if (!recipe) return 'Abre primero una receta guardada.'
        const index = a.direction === 'ingredients' ? -1 : a.index ? a.index - 1 : a.direction === 'start' ? 0 : a.direction === 'next' ? Math.min(recipe.steps.length - 1, step + 1) : a.direction === 'previous' ? Math.max(0, step - 1) : step
        if (index >= recipe.steps.length) return 'Esta receta no tiene ese paso.'
        setStep(index); go('recipes'); return index < 0 ? 'Ingredientes: ' + recipe.ingredients.join('. ') : `Paso ${index + 1}. ${recipe.steps[index]}`
      }
      default: return 'Esta acción todavía necesita la aplicación Android.'
    }
  }

  async function send(text = draft) {
    if (dnd || historyPending.current || locked.current || !text.trim()) return
    locked.current = true; setBusy(true); setError(''); setDraft(''); engine.stopSpeech()
    const turn = ++epoch.current; controller.current = new AbortController()
    let answer = '', answered = false
    try {
      // Same deterministic commands as Android, then actual web execution/context.
      const normalized = fold(text).trim().replace(/[.!?¿¡]+$/g, '')
      let command
      if (/^(?:(?:abre|abrir|muestra|mostrar|ver|consulta|consultar)\s+)?(?:(?:mi|el|la)\s+)?(?:calendario(?: de google| google)?|google calendar|agenda de google)(?:\s+por favor)?$/.test(normalized)) {
        command = {handled:true, reply:'', action:{type:'google_calendar'}}
      } else if (/^(deten|detener|para|parar|cancela|cancelar|apaga|apagar) (?:el |la |los |las )?(?:aviso|avisos|alarma|alarmas|temporizador|temporizadores)(?: que suena| sonando)?$/.test(normalized)) {
        const sounding = data.agenda.filter(x => !x.dismissed && x.due_at_ms <= Date.now())
        const pending = data.agenda.filter(x => !x.dismissed)
        const targets = sounding.length ? sounding : pending.length === 1 ? pending : []
        for (const item of targets) await mutation({type:'schedule_dismiss',id:item.id})
        command = {handled:true,reply: targets.length ? 'Aviso detenido.' : 'Di el nombre del aviso o selecciónalo en la agenda para evitar cancelar otro.'}
        if (!targets.length) go('agenda')
      } else command = await api('/assistant/command', {...json('POST', {text, conversation_id: cid.current}), signal: controller.current.signal})
      if (turn !== epoch.current) return
      if (command.handled) {
        answer = command.action ? await execute(command.action, command.reply) : command.reply
        if (turn !== epoch.current) return
        const context = await api('/assistant/context', {...json('POST', {conversation_id: cid.current, text, reply: answer}), signal: controller.current.signal})
        remember(context.conversation_id); setMessages(old => [...old, {role:'user', content:text}, {role:'assistant', content:answer}]); answered = true
      } else {
        go('chat'); setMessages(old => [...old, {role:'user', content:text}, {role:'assistant', content:''}])
        const response = await request('/chat', {...json('POST', {conversation_id:cid.current, message:text, task:'auto'}), signal:controller.current.signal})
        await readSSE(response, (event: any) => {
          if (turn !== epoch.current) return
          if (event.conversation_id) remember(event.conversation_id)
          if (event.request_id) rid.current = event.request_id
          if (event.type === 'delta') {answer += event.text; const content = answer; setMessages(old => [...old.slice(0, -1), {role:'assistant', content}])}
          if (event.type === 'error') throw Error(event.message || event.code)
          if (event.type === 'done') answered = true
        })
      }
      if (turn === epoch.current) await history()
    } catch(e) {if (turn === epoch.current) failure(e)}
    finally {if (turn === epoch.current) {rid.current = null; locked.current = false; setBusy(false)}}
    if (answered && turn === epoch.current) await speak(answer)
  }
  async function dismissNotices() {
    try {for (const item of notices) await mutation({type:'schedule_dismiss',id:item.id}); heading.current?.focus()} catch(e) {failure(e)}
  }
  apiRef.current = {send, cancel, go, stop, enable, page, dnd, toggleDnd, notices, dismissNotices, paired}

  async function keepAwake() {
    if (!('wakeLock' in navigator)) throw Error('Este navegador no permite mantener la pantalla despierta. Revisa Energía de Windows.')
    wakeLock.current = await (navigator as any).wakeLock.request('screen')
  }
  useEffect(() => {
    api('/web/session').then(session => {engine.pushToTalk = Boolean(session.push_to_talk); setPaired(true)}).catch(() => setPaired(false))
    return () => {cancel(); engine.dispose(); void wakeLock.current?.release()}
  }, [])
  useEffect(() => {
    if (!paired) return
    refresh().catch(failure); history().catch(failure)
    if (cid.current) void openHistory(cid.current)
    const timer = setInterval(() => refresh().catch(failure), 5000)
    return () => clearInterval(timer)
  }, [paired])
  useEffect(() => {heading.current?.focus()}, [page])
  useEffect(() => {if (!dnd && notices.length) alarmPanel.current?.querySelector<HTMLButtonElement>('button')?.focus()}, [notices[0]?.id, dnd])
  useEffect(() => {const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer)}, [])
  useEffect(() => {
    const due = data.agenda.filter(x => !x.dismissed && x.due_at_ms <= now)
    setNotices(due)
    if (dnd) return
    if (due.some(x => !alarmIds.current.has(x.id))) {
      due.forEach(x => alarmIds.current.add(x.id)); engine.alarm()
      if ('Notification' in window && Notification.permission === 'granted') new Notification('BOBIK · Aviso', {body:due.map(x => x.title).join('. ')})
    }
    if (due.length && Math.floor(now / 1000) % 5 === 0) engine.alarm()
  }, [data.agenda, now, dnd])
  useEffect(() => {
    const mode = dnd ? 'no_molestar' : status.includes('escucho') ? 'escuchar' : engine.speaking ? 'hablar' : 'normal'
    try {(cat.current?.contentWindow as any)?.setModo?.(mode)} catch { /* loading */ }
  }, [status, dnd])
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.repeat) return
      if (e.key === 'F9') {e.preventDefault(); apiRef.current.toggleDnd(); return}
      if (apiRef.current.dnd || !apiRef.current.paired) return
      if (apiRef.current.notices.length && e.key === 'Tab') {
        const buttons = [...(alarmPanel.current?.querySelectorAll<HTMLButtonElement>('button') || [])]
        if (buttons.length && (e.shiftKey && document.activeElement === buttons[0] || !e.shiftKey && document.activeElement === buttons[buttons.length - 1] || !alarmPanel.current?.contains(document.activeElement))) {
          e.preventDefault(); buttons[e.shiftKey ? buttons.length - 1 : 0]?.focus()
        }
        return
      }
      if (e.key === 'Escape') {e.preventDefault(); apiRef.current.stop(true); if (apiRef.current.notices.length) void apiRef.current.dismissNotices()}
      else if (e.key === 'F1') {e.preventDefault(); apiRef.current.go('help')}
      else if (e.key === 'F2') {e.preventDefault(); if (engine.recording) engine.finish(); else void apiRef.current.enable(true)}
      else if (e.key === 'F3') {e.preventDefault(); input.current?.focus()}
      else if (e.key === 'F4') {e.preventDefault(); if (engine.active) apiRef.current.stop(); else void apiRef.current.enable()}
      else if (e.key === 'F8') {e.preventDefault(); apiRef.current.stop()}
      else if (e.altKey && e.key === 'Home') {e.preventDefault(); apiRef.current.stop(true)}
      else if (e.altKey && /^[1-7]$/.test(e.key)) {e.preventDefault(); apiRef.current.go(sections[Number(e.key) - 1])}
    }
    window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key)
  }, [])
  async function pair(e: React.FormEvent) {
    e.preventDefault(); setError('')
    try {await engine.unlock(); await api('/web/pair', json('POST', {code})); setCode(''); setPaired(true)} catch(e) {failure(e)}
  }
  const currentWeather = hour < 0 ? weather?.current : weather?.hourly?.[hour]
  const run = (text: string) => {void engine.unlock().then(() => send(text)).catch(failure)}
  const mutate = (a: any) => {void engine.unlock().then(() => mutation(a)).catch(failure)}
  return <div className="bobik-web">
    {paired === true && dnd && <div className="web-dnd"><iframe src="/bobik-original.html" title="BOBIK dormido en No molestar" tabIndex={-1} onLoad={e => {try {(e.currentTarget.contentWindow as any)?.setModo?.('no_molestar')} catch {}}}/><h1>No molestar</h1><p>Micrófono apagado · BOBIK está durmiendo</p><button autoFocus onClick={toggleDnd}>Despertar · F9</button></div>}
    {paired === true && dnd ? null : paired !== true ? <main className="pair-card"><div className="web-brand">BOBIK<span>EN CASA</span></div><h1>Hola. Ya estoy aquí.</h1><p>Empareja este ordenador para conversar conmigo.</p><form onSubmit={pair}><label>Código de ocho cifras<input autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{8}" maxLength={8} required value={code} onChange={e => setCode(e.target.value)} /></label><button className="web-primary" disabled={paired === null}>Conectar con BOBIK</button></form><p className="web-muted">En el PC servidor: localhost:3000 → Ajustes → Emparejar navegador. El código caduca a los 10 minutos y sirve una vez.</p><p>El micrófono necesita confiar en el certificado HTTPS del PC servidor.</p>{error && <p role="alert">{error}</p>}</main> : <>
    <header className="web-header"><a href="#main" className="skip">Saltar al contenido</a><button className="web-brand" onClick={() => go('home')}>BOBIK<span>EN CASA</span></button><div className="connection"><i/> PC conectado · {new Date(now).toLocaleTimeString('es-ES', {hour:'2-digit', minute:'2-digit'})}</div><button onClick={() => go('help')}>Ayuda · F1</button></header>
    <div className="web-layout"><nav aria-label="Principal">{sections.map((p, i) => <button key={p} aria-current={page === p ? 'page' : undefined} onClick={() => p === 'weather' ? run('qué tiempo hace en Móstoles') : go(p)}><span>{labels[p]}</span><kbd>Alt {i + 1}</kbd></button>)}<div className="nav-foot"><span className="web-muted">Hecho para escucharte.</span><button onClick={() => stop(true)}>Volver al inicio</button></div></nav>
    <main id="main" className={'web-main view-' + page}><div className="web-page-heading"><div><span className="web-eyebrow">TU ASISTENTE PERSONAL</span><h1 tabIndex={-1} ref={heading}>{titles[page]}</h1></div>{page !== 'home' && <button onClick={() => go('home')}>Cerrar · Esc</button>}</div>
      {page === 'settings' && <AppearanceSettings/>}
      {error && <div className="web-error" role="alert">{error}<button onClick={() => setError('')}>Cerrar aviso</button></div>}
      {(page === 'home' || page === 'menu') && <><div className="web-hero"><div className="cat-orbit"><iframe ref={cat} src="/bobik-original.html" title="Gato original de BOBIK" tabIndex={-1}/></div><div className="hero-copy"><span className="web-eyebrow">UN POCO DE COMPAÑÍA. MUCHAS POSIBILIDADES.</span><h2>¿Qué hacemos hoy?</h2><p>Una receta, la previsión del tiempo o simplemente un rato de conversación.</p><button className="web-primary" onClick={() => void enable(true)}>Hablar con BOBIK <kbd>F2</kbd></button><p className="web-muted">O activa manos libres y di «BOBIK».</p></div></div><div className="web-tiles">{[['Tiempo en Móstoles','La previsión, hora a hora.','qué tiempo hace en Móstoles'],['Vamos a cocinar','Algo rico con lo que tienes.','abre mis recetas'],['Tu próxima tarea','Temporizadores y recordatorios.','abre mi agenda'],['Que no se te olvide','Tu lista, siempre a mano.','lista de la compra']].map(([name, desc, command]) => <button key={name} onClick={() => run(command)}><strong>{name}</strong><span>{desc}</span><span aria-hidden="true">↗</span></button>)}</div></>}
      {page === 'chat' && <><div className="chat-tools"><button onClick={() => run('nueva conversación')}>Nueva conversación</button><button onClick={() => void speak(lastReply.current)}>Repetir respuesta</button><details><summary>Conversaciones guardadas</summary>{histories.map(h => <button key={h.id} onClick={() => void openHistory(h.id)}>{h.title}</button>)}</details></div><div className="web-messages" aria-live="polite" aria-busy={busy}>{messages.length ? messages.map((m, i) => <article key={i} className={m.role}><small>{m.role === 'user' ? 'TÚ' : 'BOBIK'}</small><TypingMessage text={m.content} active={busy && m.role === 'assistant' && i === messages.length - 1}/></article>) : <p>Estoy aquí. Escribe o pulsa F2 para hablar.</p>}</div></>}
      {page === 'weather' && (!weather ? <button onClick={() => run('qué tiempo hace en Móstoles')}>Consultar el tiempo real</button> : weather.unavailable ? <><p role="status">{weather.message || 'El tiempo no está disponible temporalmente.'}</p><button onClick={() => run('qué tiempo hace en Móstoles')}>Reintentar consulta del tiempo</button></> : <><div className="weather-card"><div><p>MÓSTOLES · {hour < 0 ? 'AHORA' : new Date(currentWeather.time).toLocaleTimeString('es-ES', {hour:'2-digit',minute:'2-digit'})}</p><Drum value={String(Math.round(currentWeather.temperature)) + '°'}/><h2>{currentWeather.condition}</h2><p>{currentWeather.feels_like !== undefined && `Sensación ${Math.round(currentWeather.feels_like)}° · `}Humedad {currentWeather.humidity ?? '—'}% · Viento {currentWeather.wind_speed ?? '—'} km/h</p></div><span className="weather-sun" aria-hidden="true">☀</span></div><div className="hour-strip" aria-label="Previsión por horas"><button aria-pressed={hour === -1} onClick={() => setHour(-1)}>Ahora</button>{weather.hourly.map((h: any, i: number) => <button aria-pressed={hour === i} key={h.time} onClick={() => setHour(i)}>{new Date(h.time).toLocaleString('es-ES', {weekday:'short',hour:'2-digit'})}<strong>{Math.round(h.temperature)}°</strong><small>{h.precipitation_probability ?? '—'}% lluvia</small></button>)}</div><p className="web-muted">Open-Meteo · Datos de {stamp(new Date(weather.current.time).getTime())} · <button onClick={() => run('qué tiempo hace en Móstoles')}>Actualizar</button></p></>)}
      {page === 'recipes' && <>{recipe ? <><button onClick={() => {setRecipe(null); setStep(-1)}}>Todas mis recetas</button><div className="recipe-head"><span className="web-eyebrow">GUARDADA EN TU SERVIDOR</span><h2>{recipe.title}</h2><p>Para {recipe.servings} personas</p></div><div className="recipe-buttons"><button aria-pressed={step === -1} onClick={() => {setStep(-1); void speak(recipe.ingredients.join('. '))}}>Ingredientes</button><button disabled={step <= 0} onClick={() => run('paso ' + step)}>Anterior</button><button disabled={step >= recipe.steps.length - 1} onClick={() => run('paso ' + (step + 2))}>Siguiente paso</button><button onClick={() => run('repite el paso')}>Leer en voz alta</button></div>{step < 0 ? <div className="ingredients">{recipe.ingredients.map((x, i) => <div key={i}><span>{String(i + 1).padStart(2, '0')}</span>{x}</div>)}</div> : <article className="recipe-step"><span>PASO {step + 1} DE {recipe.steps.length}</span><h2>{recipe.steps[step]}</h2></article>}<div className="step-index">{recipe.steps.map((_, i) => <button key={i} aria-pressed={step === i} onClick={() => {setStep(i); void speak(recipe.steps[i])}}>Paso {i + 1}</button>)}</div></> : <><p>Pide «crea una receta de lentejas» para generar y guardar una receta.</p><div className="web-tiles">{data.recipes.map(r => <article className="saved-recipe" key={r.id}><button onClick={() => {setRecipe(r); setStep(-1)}}><strong>{r.title}</strong><span>{r.servings} personas · {r.steps.length} pasos</span></button><button onClick={() => mutate({type:'recipe_delete',id:r.id})}>Eliminar receta</button></article>)}</div></>}</>}
      {page === 'shopping' && <><p>Di «añade leche y pan a la lista de la compra», «marca leche como comprada» o «quita pan de la lista de la compra».</p><form className="inline-form" onSubmit={e => {e.preventDefault(); if (draft.trim()) {mutate({type:'shopping_add',items:[draft.trim()]}); setDraft('')}}}><label>Producto<input value={draft} maxLength={120} onChange={e => setDraft(e.target.value)} /></label><button type="submit">Añadir producto</button></form><ul className="shopping-rows">{data.shopping.map(x => <li key={x.id}><label><input type="checkbox" checked={x.completed} onChange={() => mutate({type:'shopping_check',items:[x.name],completed:!x.completed})}/><span className={x.completed ? 'done' : ''}>{x.name}</span></label><button onClick={() => mutate({type:'shopping_remove',items:[x.name]})}>Quitar {x.name}</button></li>)}</ul>{!data.shopping.length && <p className="web-muted">Tu lista está vacía.</p>}<button disabled={!data.shopping.length} onClick={() => mutate({type:'shopping_clear'})}>Vaciar lista</button></>}
      {page === 'agenda' && <><GoogleCalendarPanel/><p>Di «pon un temporizador de cinco minutos», «alarma mañana a las 08:00» o «recuérdame beber agua en diez minutos».</p><p className="web-note">Los avisos se guardan en el servidor. Para oírlos, deja esta web abierta y el equipo despierto. Al volver se muestran los vencidos. No hay avisos con la pestaña cerrada.</p><button onClick={() => void engine.unlock().then(keepAwake).catch(failure)}>Mantener pantalla activa</button><button onClick={() => {if ('Notification' in window) void Notification.requestPermission(); else setError('Este navegador no ofrece notificaciones.')}}>Permitir notificaciones</button><div className="agenda-rows">{data.agenda.map(x => <article key={x.id}><div><span className="web-eyebrow">{x.kind === 'timer' ? 'TEMPORIZADOR' : x.kind === 'alarm' ? 'ALARMA' : 'RECORDATORIO'}</span><h2>{x.title}</h2><p>{stamp(x.due_at_ms)} · {x.dismissed ? 'Finalizado' : x.due_at_ms > now ? 'Dentro de ' + Math.ceil((x.due_at_ms - now) / 60000) + ' min' : 'Vencido'}</p></div><button onClick={() => mutate({type:'schedule_delete',id:x.id})}>Eliminar aviso</button></article>)}</div>{!data.agenda.length && <p>No tienes avisos en la web.</p>}</>}
      {page === 'search' && <>{search ? <><p>Resultados para «{search.query}»</p><div className="search-results">{search.results.map((r: any) => <article key={r.url}><small>{r.source || new URL(r.url).hostname}</small><h2><a href={/^https?:\/\//.test(r.url) ? r.url : '#'} target="_blank" rel="noopener noreferrer">{r.title}</a></h2><p>{r.snippet}</p></article>)}</div><p className="web-muted">Las fuentes externas se abren en otra pestaña. Alt+F4 cierra esa ventana; Ctrl+W cierra su pestaña.</p></> : <p>Di «busca en internet…» o escribe tu búsqueda abajo.</p>}</>}
      {page === 'settings' && <div className="web-settings"><section><h2>Tu voz, cerca</h2><label>Modo Live<select value={live} onChange={e => {const value = e.target.value as typeof live; setLive(value); engine.live = value}}><option value="follow_up">Seguimiento · 8 segundos (predeterminado)</option><option value="auto">Automático · continúa escuchando</option><option value="off">Desactivado · requiere BOBIK</option></select></label><label><input type="checkbox" checked={spoken} onChange={e => {setSpoken(e.target.checked); if (!e.target.checked) engine.stopSpeech()}}/> Leer respuestas en voz alta</label><label>Volumen de BOBIK · {Math.round(volume * 100)}%<input type="range" min="0" max="1" step=".05" value={volume} onChange={e => {setVolume(Number(e.target.value)); engine.setVolume(Number(e.target.value))}}/></label><p>El navegador cambia el volumen de BOBIK. Para el volumen de Windows usa las teclas multimedia del teclado.</p><button onClick={() => void engine.unlock().then(() => speak('Hola, soy BOBIK. Estoy aquí contigo.')).catch(failure)}>Probar altavoz</button><button onClick={() => void enable(true)}>Probar micrófono</button></section><section><h2>Conexión de casa</h2><p>Tu micrófono y altavoz son los de este navegador. La activación, transcripción y voz se procesan en el PC servidor. El modelo de conversación recibe texto.</p><p>Recetas, compra y avisos se comparten entre navegadores emparejados. Android mantiene sus propios datos.</p><p>Las credenciales y los modelos se configuran en el PC servidor, en localhost:3000. La detección BOBIK usa el modelo personal existente; necesita prueba con voz humana.</p><button onClick={() => void keepAwake().catch(failure)}>Mantener pantalla activa</button><button onClick={async () => {try {stop(); await api('/web/logout', json('POST')); setPaired(false)} catch(e) {failure(e)}}}>Desemparejar este navegador</button></section></div>}
      {page === 'help' && <><p>Todo se puede recorrer con Tab, Mayús+Tab, Enter y Espacio. Los campos de selección usan las flechas.</p><dl className="shortcut-list">{[['F2','Escuchar una orden · volver a pulsar para enviar'],['F3','Ir al campo de mensaje'],['F4','Activar o desactivar manos libres «BOBIK»'],['F8','Detener micrófono, voz y respuesta'],['Esc / Alt+Inicio','Detener y volver al inicio desde cualquier pantalla'],['Alt+1 … Alt+7','Inicio, conversar, tiempo, recetas, agenda, compra, ajustes'],['F9','No molestar: micrófono apagado y gato morado; F9 para despertar'],['F1','Abrir esta ayuda']].map(([k,v]) => <div key={k}><dt><kbd>{k}</kbd></dt><dd>{v}</dd></div>)}</dl><p>Por voz: «abre ajustes de voz», «inicio», «cierra la búsqueda», «mis recetas», «siguiente paso», «lista de la compra», «activa Live seguimiento».</p><p>Activa manos libres con F4. Tras una respuesta, Live escucha durante 8 segundos; después vuelve a pedir «BOBIK». Puedes decir «BOBIK» para interrumpir su voz; usa F2 o F8 si el entorno tiene eco.</p></>}
    </main></div>
    <footer className="web-dock"><div className="voice-status" role="status"><i className={active ? 'active' : ''}/>{busy ? 'BOBIK está pensando…' : status}</div><form onSubmit={e => {e.preventDefault(); run(draft)}}><label className="sr-only" htmlFor="web-message">Mensaje para BOBIK</label><input id="web-message" ref={input} value={draft} maxLength={6000} onChange={e => setDraft(e.target.value)} placeholder="Escribe una orden o una pregunta…"/><button className="web-primary" disabled={busy || !draft.trim()}>Enviar</button></form><div className="dock-buttons"><button onClick={() => void enable(true)}>Hablar · F2</button><button aria-pressed={active} onClick={() => active ? stop() : void enable()}>Manos libres · F4</button><button onClick={() => stop()}>Detener · F8</button><button onClick={toggleDnd}>No molestar · F9</button></div></footer>
    {!dnd && notices.length > 0 && <div ref={alarmPanel} className="web-alarm" role="alertdialog" aria-modal="true" aria-label="Avisos vencidos"><h2>Es la hora</h2>{notices.map(x => <div key={x.id}><strong>{x.title}</strong><span>{stamp(x.due_at_ms)}</span><button onClick={() => mutate({type:'schedule_dismiss',id:x.id})}>Detener aviso</button></div>)}<p>Escape detiene estos avisos y vuelve al inicio.</p></div>}
    </>}
  </div>
}
