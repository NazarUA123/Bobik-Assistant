import {useEffect, useRef, useState} from 'react'
import {api, json} from '../services/api'

type Calibration = {
  positive: number
  negative: number
  minimum_per_class: number
  training: {state: 'idle' | 'running' | 'complete' | 'error'; detail?: string}
  candidate_ready: boolean
}
type Kind = 'positive' | 'negative'
type Capture = {stream: MediaStream; context: AudioContext; source: MediaStreamAudioSourceNode; processor: ScriptProcessorNode; mute: GainNode; chunks: Float32Array[]; timer?: ReturnType<typeof setTimeout>; kind: Kind}

// Average each input interval when reducing the browser's sample rate to 16 kHz.
function wav(chunks: Float32Array[], rate: number): Blob {
  const length = chunks.reduce((sum, chunk) => sum + chunk.length, 0)
  const samples = new Float32Array(length)
  let offset = 0
  for(const chunk of chunks) {samples.set(chunk, offset); offset += chunk.length}
  const count = Math.min(64000, Math.floor(length * 16000 / rate))
  if(count < 1600) throw new Error('La grabación es demasiado corta. Graba al menos un segundo.')
  const buffer = new ArrayBuffer(44 + count * 2)
  const view = new DataView(buffer)
  const text = (at: number, value: string) => {for(let i = 0; i < value.length; i++) view.setUint8(at + i, value.charCodeAt(i))}
  text(0, 'RIFF'); view.setUint32(4, 36 + count * 2, true); text(8, 'WAVE'); text(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
  view.setUint32(24, 16000, true); view.setUint32(28, 32000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true)
  text(36, 'data'); view.setUint32(40, count * 2, true)
  for(let i = 0; i < count; i++) {
    const start = i * rate / 16000, end = Math.min(length, (i + 1) * rate / 16000)
    let sum = 0
    for(let j = Math.floor(start); j < Math.ceil(end); j++) sum += samples[j] * (Math.min(j + 1, end) - Math.max(j, start))
    const value = Math.max(-1, Math.min(1, sum / (end - start)))
    view.setInt16(44 + i * 2, Math.round(value * (value < 0 ? 32768 : 32767)), true)
  }
  return new Blob([buffer], {type: 'audio/wav'})
}

function closeCapture(capture: Capture) {
  clearTimeout(capture.timer)
  capture.processor.onaudioprocess = null
  capture.source.disconnect(); capture.processor.disconnect(); capture.mute.disconnect()
  capture.stream.getTracks().forEach(track => track.stop())
  void capture.context.close().catch(() => {})
}

export default function WakeCalibration() {
  const [status, setStatus] = useState<Calibration | null>(null)
  const [phase, setPhase] = useState<'idle' | 'opening' | 'recording' | 'uploading' | 'starting'>('idle')
  const [kind, setKind] = useState<Kind>('positive')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const capture = useRef<Capture | null>(null)
  const generation = useRef(0)
  const mounted = useRef(false)
  const pending = useRef<AbortController | null>(null)

  useEffect(() => {
    mounted.current = true
    const controller = new AbortController()
    api<Calibration>('/voice/wakeword/calibration', {signal: controller.signal}).then(result => {if(mounted.current) setStatus(result)}).catch(e => {if(!controller.signal.aborted) setError(String(e))})
    return () => {mounted.current = false; generation.current++; controller.abort(); pending.current?.abort(); if(capture.current) {closeCapture(capture.current); capture.current = null}}
  }, [])

  useEffect(() => {
    if(status?.training.state !== 'running') return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout>
    const controller = new AbortController()
    const poll = async () => {
      try {const result = await api<Calibration>('/voice/wakeword/calibration', {signal: controller.signal}); if(!cancelled) {setStatus(result); setError('')}}
      catch(e) {if(!cancelled) setError('No se pudo consultar el entrenamiento: ' + String(e))}
      if(!cancelled) timer = setTimeout(poll, 2500)
    }
    timer = setTimeout(poll, 2500)
    return () => {cancelled = true; clearTimeout(timer); controller.abort()}
  }, [status?.training.state])

  function cancel() {
    generation.current++
    pending.current?.abort()
    if(capture.current) {closeCapture(capture.current); capture.current = null}
    setPhase('idle'); setNotice('Grabación cancelada; no se ha guardado esta muestra.')
  }

  async function finish() {
    const current = capture.current
    if(!current) return
    capture.current = null
    closeCapture(current)
    setPhase('uploading')
    const version = generation.current
    const controller = new AbortController(); pending.current = controller
    try {
      const body = wav(current.chunks, current.context.sampleRate)
      const result = await api<Calibration>('/voice/wakeword/samples?kind=' + current.kind, {method: 'POST', body, signal: controller.signal})
      if(mounted.current && version === generation.current) {setStatus(result); setNotice('Muestra guardada en este PC. Puedes grabar la siguiente.')}
    } catch(e) {if(mounted.current && version === generation.current && !controller.signal.aborted) setError(String(e))}
    finally {if(mounted.current && version === generation.current) setPhase('idle')}
  }

  async function record(nextKind: Kind) {
    if(phase !== 'idle') return
    const version = ++generation.current
    setKind(nextKind); setPhase('opening'); setError(''); setNotice('Esperando permiso del micrófono…')
    let stream: MediaStream | undefined
    let context: AudioContext | undefined
    try {
      if(!navigator.mediaDevices?.getUserMedia || !window.AudioContext) throw new Error('El navegador necesita un contexto seguro (localhost o HTTPS) y acceso al micrófono.')
      stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false}})
      if(!mounted.current || version !== generation.current) {stream.getTracks().forEach(track => track.stop()); return}
      context = new AudioContext()
      await context.resume()
      if(!mounted.current || version !== generation.current) {stream.getTracks().forEach(track => track.stop()); await context.close(); return}
      const source = context.createMediaStreamSource(stream)
      const processor = context.createScriptProcessor(4096, 1, 1)
      const mute = context.createGain(); mute.gain.value = 0
      const current: Capture = {stream, context, source, processor, mute, chunks: [], kind: nextKind}
      processor.onaudioprocess = event => {if(capture.current === current) current.chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)))}
      capture.current = current
      source.connect(processor); processor.connect(mute); mute.connect(context.destination)
      current.timer = setTimeout(() => {void finish()}, 4000)
      setPhase('recording'); setNotice('Grabando ahora · máximo 4 segundos. ' + (nextKind === 'positive' ? 'Di BOBIK una vez.' : 'Habla sin decir BOBIK.'))
    } catch(e) {
      stream?.getTracks().forEach(track => track.stop()); if(context) void context.close().catch(() => {})
      if(mounted.current && version === generation.current) {
        setPhase('idle'); setNotice('')
        setError(e instanceof DOMException && ['NotAllowedError', 'SecurityError'].includes(e.name) ? 'Permiso de micrófono denegado. Permite el micrófono en este navegador y vuelve a pulsar Grabar.' : e instanceof DOMException && e.name === 'NotFoundError' ? 'No se encontró un micrófono. Conéctalo y vuelve a intentarlo.' : String(e))
      }
    }
  }

  async function train() {
    setPhase('starting'); setError(''); setNotice('Iniciando entrenamiento local…')
    const controller = new AbortController(); pending.current = controller
    try {const result = await api<Calibration>('/voice/wakeword/train', {...json('POST'), signal: controller.signal}); if(mounted.current) {setStatus(result); setNotice('')}}
    catch(e) {if(mounted.current && !controller.signal.aborted) setError(String(e))}
    finally {if(mounted.current) setPhase('idle')}
  }

  const minimum = status?.minimum_per_class ?? 20
  const training = status?.training.state === 'running'
  const busy = phase !== 'idle' || training
  return <div aria-labelledby="wake-calibration-title">
    <h3 id="wake-calibration-title">Preparar openWakeWord con tu voz</h3>
    <p className="hint">El modelo inicial usa solo voz sintética: necesita muestras de tu voz real. Este entrenamiento es experimental y no garantiza una detección fiable. Las grabaciones y el entrenamiento se guardan y procesan en este PC.</p>
    <ol>
      <li>Graba al menos {minimum} muestras diciendo <strong>BOBIK</strong> una vez por muestra. Varía la distancia al micrófono y la intensidad de voz.</li>
      <li>Graba al menos {minimum} muestras de conversación habitual y palabras parecidas, <strong>sin decir BOBIK</strong>.</li>
      <li>Entrena el candidato y pruébalo antes de usarlo. No se activa automáticamente.</li>
    </ol>
    <p className="hint">Se usa el micrófono predeterminado del navegador, que puede ser distinto al del PC seleccionado arriba. Solo se abre al pulsar Grabar y se cierra al detener, cancelar o salir. Cada muestra dura como máximo 4 segundos.</p>
    <p aria-live="polite">Con BOBIK: {status ? status.positive : '…'} / {minimum} · Sin BOBIK: {status ? status.negative : '…'} / {minimum}</p>
    <div className="actions wrap">
      <button disabled={!status || busy} onClick={() => void record('positive')}>Grabar muestra con BOBIK</button>
      <button disabled={!status || busy} onClick={() => void record('negative')}>Grabar muestra sin BOBIK</button>
      {phase === 'recording' && <button onClick={() => void finish()}>Detener y guardar {kind === 'positive' ? 'BOBIK' : 'sin BOBIK'}</button>}
      {(phase === 'opening' || phase === 'recording') && <button onClick={cancel}>Cancelar grabación</button>}
      <button disabled={!status || busy || status.positive < minimum || status.negative < minimum} onClick={() => void train()}>{phase === 'starting' || training ? 'Entrenando…' : 'Entrenar candidato local'}</button>
    </div>
    {notice && <p role="status">{notice}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {status?.training.detail && <p role="status">{status.training.detail}</p>}
    {status?.training.state === 'error' && <p role="alert">El entrenamiento no se ha completado. Revisa el detalle antes de volver a intentarlo.</p>}
    {status?.candidate_ready && <p role="status">Hay un candidato disponible para evaluación local. La activación automática sigue deshabilitada; un candidato no demuestra fiabilidad.</p>}
  </div>
}
