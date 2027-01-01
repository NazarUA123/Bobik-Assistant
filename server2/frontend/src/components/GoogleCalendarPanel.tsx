import {useEffect, useRef, useState} from 'react'
import {api, json} from '../services/api'
import './calendar.css'

export type CalendarEvent = {id: string; title: string; start: string; end: string; all_day: boolean; location: string; html_link: string}
export type CalendarState = {configured: boolean; connected: boolean; authorizing: boolean; last_sync: number | null; error: string | null; event_count: number; events?: CalendarEvent[]}
export const calendarTime = (event: CalendarEvent) => event.all_day
  ? new Date(event.start + 'T12:00:00').toLocaleDateString('es-ES', {weekday:'long', day:'numeric', month:'long'}) + ' · Todo el día'
  : new Date(event.start).toLocaleString('es-ES', {weekday:'long', day:'numeric', month:'long', hour:'2-digit', minute:'2-digit'})
const safeEventLink = (link: string) => {try {const url = new URL(link); return url.protocol === 'https:' && ['calendar.google.com', 'www.google.com'].includes(url.hostname) ? url.href : null} catch {return null}}

export default function GoogleCalendarPanel({admin = false}: {admin?: boolean}) {
  const [state, setState] = useState<CalendarState | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('')
  const [clientJson, setClientJson] = useState(''), [authorization, setAuthorization] = useState('')
  const generation = useRef(0)
  async function load(keepError = false) {
    const version = ++generation.current
    try {const value = await api<CalendarState>('/calendar/google/' + (admin ? 'status' : 'events')); if (version === generation.current) {setState(value); if (!keepError) setError(''); if (!value.authorizing) setAuthorization('')}}
    catch(e) {if (version === generation.current) setError(String(e).replace(/^Error: /, ''))}
  }
  useEffect(() => {void load(); return () => {generation.current++}}, [])
  useEffect(() => {if (!state?.authorizing || busy) return; const timer = setInterval(() => void load(), 2000); return () => clearInterval(timer)}, [state?.authorizing, busy])
  useEffect(() => {if (!state?.connected || state.authorizing || busy) return; const timer = setInterval(() => void load(), 5 * 60 * 1000); return () => clearInterval(timer)}, [state?.connected, state?.authorizing, busy])
  async function action(path: string, body: unknown = {}, method = 'POST') {
    setBusy(true); setError(''); setNotice(''); generation.current++
    try {
      const result = await api<any>('/calendar/google/' + path, json(method, body))
      if (path === 'connect') {
        const url = new URL(result.authorization_url)
        if (url.protocol !== 'https:' || url.hostname !== 'accounts.google.com') throw Error('Google devolvió un enlace de autorización inválido.')
        setAuthorization(url.href); setState(previous => previous ? {...previous, authorizing:true} : previous)
        setNotice('Abre el enlace de Google y concede el permiso de lectura. La conexión se comprobará aquí.')
      } else {setState(result); setAuthorization(''); if (path === 'config') {setClientJson(''); setNotice('JSON de escritorio guardado. Ahora conecta tu cuenta de Google.')} else if (path === 'disconnect') setNotice('Cuenta desconectada de BOBIK. Tus avisos locales se conservan.'); else setNotice('Calendario sincronizado con Google.')}
    } catch(e) {setError(String(e).replace(/^Error: /, '')); await load(true)}
    finally {setBusy(false)}
  }
  const events = state?.events || []
  return <section className="google-calendar" aria-label="Google Calendar">
    <div className="calendar-heading"><div><span className="calendar-eyebrow">GOOGLE CALENDAR · SOLO LECTURA</span><h2>Tu calendario de Google</h2></div><button disabled={busy} onClick={() => void load()}>Comprobar estado</button></div>
    <p role="status">{!state ? 'Comprobando conexión con Google…' : state.authorizing ? 'Esperando tu autorización en Google. Todavía no se ha confirmado una conexión nueva.' : state.connected ? 'Cuenta autorizada con Google.' : state.configured ? 'Cliente OAuth preparado. Falta conectar tu cuenta de Google.' : 'Google Calendar aún no está configurado.'}</p>
    {error && <p className="calendar-error" role="alert">{error}</p>}
    {state?.error && state.error !== error && <p className="calendar-error" role="alert">{state.error}</p>}
    {notice && <p role="status">{notice}</p>}
    {state?.last_sync && <p className="calendar-muted">Última sincronización: {new Date(state.last_sync * 1000).toLocaleString('es-ES')}. Si Google no responde, se conserva esta copia y puede estar desactualizada.</p>}
    {state?.connected && <button disabled={busy || state.authorizing} onClick={() => void action('sync')}>{busy ? 'Sincronizando…' : 'Sincronizar con Google'}</button>}
    {!admin && <>
      {!state?.connected && <p>Configura y autoriza Google desde el PC servidor: <strong>localhost:3000 → Ajustes → Google Calendar</strong>. Después pulsa Comprobar estado.</p>}
      {state?.connected && !state.last_sync && <p>No hay una sincronización completa todavía. Pulsa Sincronizar con Google para consultar tus eventos.</p>}
      {state?.last_sync && <p>Eventos del calendario principal para los próximos 90 días. Se muestran por separado de tus alarmas y recordatorios locales.</p>}
      <div className="calendar-events">{events.map(event => <article key={event.id}><span className="calendar-eyebrow">GOOGLE CALENDAR</span><h3>{event.title}</h3><p>{calendarTime(event)}</p>{event.location && <p>{event.location}</p>}{safeEventLink(event.html_link) && <a href={safeEventLink(event.html_link)!} target="_blank" rel="noopener noreferrer">Abrir {event.title} en Google Calendar</a>}</article>)}</div>
      {state?.last_sync && !events.length && <p>No hay eventos en el intervalo sincronizado.</p>}
    </>}
    {admin && <>
      <p>La autorización permite leer los eventos de tu calendario principal. BOBIK no crea ni modifica citas. El JSON y los tokens se protegen con Windows DPAPI en este PC.</p>
      <details><summary>Preparar Google Cloud y el cliente OAuth de escritorio</summary><ol>
        <li>Abre <a href="https://console.cloud.google.com/" target="_blank" rel="noopener noreferrer">Google Cloud Console</a> y crea o selecciona un proyecto.</li>
        <li>En APIs y servicios → Biblioteca, busca <strong>Google Calendar API</strong> y pulsa Habilitar.</li>
        <li>En Google Auth Platform configura la pantalla de consentimiento: nombre de la aplicación, correo de asistencia y datos de contacto. Elige la audiencia que corresponda; si es Externa y está en Pruebas, añade tu correo como usuario de prueba.</li>
        <li>En Acceso a datos, añade el permiso <code>https://www.googleapis.com/auth/calendar.events.readonly</code>. Si Google solicita verificación o bloquea una cuenta administrada, completa sus requisitos.</li>
        <li>En Clientes → Crear cliente, selecciona <strong>Aplicación de escritorio</strong>. Descarga el archivo JSON del cliente OAuth e impórtalo abajo. Una API key o un cliente web no sirven para este paso.</li>
        <li>Pulsa Conectar cuenta de Google y abre el enlace en el navegador de este mismo PC. Inicia sesión y concede la lectura. El retorno usa una dirección temporal de 127.0.0.1; vuelve aquí para comprobar el resultado.</li>
      </ol><p>En modo Pruebas, Google puede hacer caducar el permiso a los siete días; vuelve a conectar cuando se solicite. No compartas el JSON ni los tokens.</p></details>
      <label>Archivo JSON OAuth de escritorio<input type="file" accept=".json,application/json" disabled={busy} onChange={async e => {const file = e.target.files?.[0]; if (!file) return; if (file.size > 16000) {setError('El JSON OAuth debe ocupar menos de 16 KB.'); return} try {setClientJson(await file.text()); setError('')} catch {setError('No se pudo leer el archivo JSON.')}}}/></label>
      <details><summary>Pegar el JSON OAuth de escritorio</summary><label>Contenido del JSON OAuth<textarea rows={6} value={clientJson} autoComplete="off" spellCheck={false} onChange={e => setClientJson(e.target.value)} /></label></details>
      <div className="calendar-actions"><button disabled={busy || !clientJson.trim()} onClick={() => void action('config', {client_json:clientJson}, 'PUT')}>Guardar JSON de escritorio</button><button disabled={busy || !state?.configured || state?.authorizing} onClick={() => void action('connect')}>Conectar cuenta de Google</button><button disabled={busy || !(state?.connected || state?.authorizing)} onClick={() => void action('disconnect')}>Desconectar Google</button></div>
      {authorization && <p><a className="calendar-auth-link" href={authorization} target="_blank" rel="noopener noreferrer">Abrir Google para autorizar la lectura del calendario</a> · El enlace caduca en 10 minutos.</p>}
      <p className="calendar-muted">Desconectar elimina la autorización y la copia de eventos de BOBIK. Tus citas en Google y tus avisos locales se conservan.</p>
    </>}
  </section>
}
