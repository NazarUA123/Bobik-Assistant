import {api, json, request} from './api'

export function wav(samples: Float32Array): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2), v = new DataView(buffer)
  const tag = (at: number, s: string) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)))
  tag(0, 'RIFF'); v.setUint32(4, buffer.byteLength - 8, true); tag(8, 'WAVE'); tag(12, 'fmt ')
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
  v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true)
  tag(36, 'data'); v.setUint32(40, samples.length * 2, true)
  samples.forEach((x, i) => v.setInt16(44 + i * 2, Math.round(Math.max(-1, Math.min(1, x)) * 32767), true))
  return new Blob([buffer], {type: 'audio/wav'})
}

type Mode = 'off' | 'wake' | 'command' | 'follow' | 'busy'
/** Original, rounded UI chirp; shared timbre with Android, no recorded system sound. */
export function listeningCue(sampleRate: number): Float32Array {
  const samples = new Float32Array(Math.round(sampleRate * .18))
  for (let i = 0; i < samples.length; i++) {
    const t = i / sampleRate, sweep = Math.min(t, .13)
    const phase = 2 * Math.PI * (660 * t + 110 / .13 * sweep * sweep + 220 * Math.max(0, t - .13))
    const attack = Math.sin(Math.min(1, t / .008) * Math.PI / 2) ** 2
    const release = Math.max(0, Math.min(1, (.18 - t) / .04)) ** 2
    samples[i] = (.42 * Math.sin(phase) + .08 * Math.sin(2 * phase)) * attack * Math.exp(-t / .065) * release
  }
  samples[samples.length - 1] = 0
  return samples
}
/** A single browser microphone, server STT/wake/TTS, bounded PCM snapshots. */
export class BrowserVoice {
  context?: AudioContext
  private stream?: MediaStream
  private processor?: ScriptProcessorNode
  private input?: MediaStreamAudioSourceNode
  private mute?: GainNode
  private opening = false
  private source?: AudioBufferSourceNode
  private finishPlayback?: () => void
  private gain?: GainNode
  private cueSource?: AudioBufferSourceNode
  private cueGain?: GainNode
  private mode: Mode = 'off'
  private ring: number[] = []
  private command: number[] = []
  private samples = 0
  private started = 0
  private lastSpeech = 0
  private hasSpeech = false
  private cueUntil = 0
  private detecting = false
  private lastDetect = 0
  private generation = 0
  private playbackEpoch = 0
  private reference?: AudioBuffer
  private playbackAt = 0
  private network = new Set<AbortController>()
  live: 'follow_up' | 'auto' | 'off' = 'follow_up'
  volume = .95
  active = false
  pushToTalk = false
  speaking = false
  get recording() {return this.mode === 'command' || this.mode === 'follow'}
  constructor(private state: (s: string) => void, private text: (s: string) => Promise<void>, private fail: (s: string) => void, private interrupt: () => void) {}

  private async audio() {
    this.context ||= new AudioContext()
    await this.context.resume()
  }
  async unlock() {await this.audio()}
  private syncVolume() {
    if (!this.context) return
    // A reminder can coincide with speech: leave headroom for the louder cue.
    this.gain?.gain.setValueAtTime(this.volume * (this.cueSource ? .5 : 1), this.context.currentTime)
    this.cueGain?.gain.setValueAtTime(this.volume, this.context.currentTime)
  }
  private stopCue() {
    if (this.cueSource) {
      this.cueSource.onended = null
      try {this.cueSource.stop()} catch { /* already ended */ }
      this.cueSource.disconnect(); this.cueSource = undefined
    }
    this.cueGain?.disconnect(); this.cueGain = undefined
    this.syncVolume()
  }
  private cue() {
    this.stopCue()
    if (!this.context) return
    this.cueUntil = performance.now() + 300
    const samples = listeningCue(this.context.sampleRate), buffer = this.context.createBuffer(1, samples.length, this.context.sampleRate)
    buffer.getChannelData(0).set(samples)
    const source = this.context.createBufferSource(), gain = this.context.createGain()
    source.buffer = buffer; source.connect(gain).connect(this.context.destination)
    this.cueSource = source; this.cueGain = gain; this.syncVolume()
    source.onended = () => {if (this.cueSource === source) this.stopCue()}
    source.start()
  }
  async enable(command = false) {
    if (this.opening) return
    this.opening = true
    const epoch = this.generation
    try {
      await this.audio()
      if (epoch !== this.generation) return
      if (!navigator.mediaDevices?.getUserMedia) throw Error('El micrófono necesita HTTPS y confiar en el certificado de BOBIK.')
      if (!this.stream) {
      const stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true}})
      if (epoch !== this.generation) {stream.getTracks().forEach(t => t.stop()); return}
      this.stream = stream
      const input = this.context!.createMediaStreamSource(stream)
      // Supported in older all-in-one Chromium browsers as well as current ones.
      const processor = this.context!.createScriptProcessor(4096, 1, 1), mute = this.context!.createGain()
      this.input = input; this.mute = mute
      mute.gain.value = 0; input.connect(processor); processor.connect(mute).connect(this.context!.destination)
      processor.onaudioprocess = e => {
        const raw = e.inputBuffer.getChannelData(0), ratio = e.inputBuffer.sampleRate / 16000
        const data = new Float32Array(Math.floor(raw.length / ratio))
        for (let i = 0; i < data.length; i++) {
          const start = Math.floor(i * ratio), end = Math.min(raw.length, Math.max(start + 1, Math.floor((i + 1) * ratio)))
          let sum = 0; for (let j = start; j < end; j++) sum += raw[j]
          data[i] = sum / (end - start)
        }
        this.accept(data)
      }
      this.processor = processor
      }
      this.active = true
      if (command) this.listen()
      else this.wake()
    } catch (error) {
      if (epoch === this.generation) this.stop()
      throw error
    } finally {this.opening = false}
  }
  private wake() {if (this.pushToTalk) {this.stop(); return}; this.mode = this.active ? 'wake' : 'off'; this.ring = []; this.state(this.active ? 'Mic activo · di BOBIK' : 'Micrófono desactivado')}
  listen() {
    this.stopSpeech(); this.interrupt(); this.mode = 'command'; this.command = []; this.ring = []
    this.started = performance.now(); this.lastSpeech = this.started; this.hasSpeech = false
    this.state('Te escucho…'); this.cue()
  }
  finish() {if (this.mode === 'command' || this.mode === 'follow') void this.transcribe()}
  stopSpeech() {
    this.stopCue()
    this.playbackEpoch++; this.speaking = false
    try {this.source?.stop()} catch { /* already ended */ }
    this.source?.disconnect(); this.source = undefined; this.reference = undefined
    this.gain?.disconnect(); this.gain = undefined
    this.finishPlayback?.(); this.finishPlayback = undefined
  }
  stop() {
    this.generation++; this.active = false; this.stopSpeech()
    this.network.forEach(c => c.abort()); this.network.clear()
    this.stream?.getTracks().forEach(t => t.stop()); this.stream = undefined
    if (this.processor) {this.processor.onaudioprocess = null; this.processor.disconnect(); this.processor = undefined}
    this.input?.disconnect(); this.input = undefined; this.mute?.disconnect(); this.mute = undefined
    this.command = []; this.ring = []; this.mode = 'off'; this.state('Micrófono desactivado')
  }
  dispose() {this.stop(); void this.context?.close(); this.context = undefined}

  private accept(data: Float32Array) {
    if (!this.active) return
    this.samples += data.length
    this.ring.push(...data); if (this.ring.length > 64000) this.ring.splice(0, this.ring.length - 64000)
    const now = performance.now()
    if (this.mode === 'command' || this.mode === 'follow') {
      this.command.push(...data)
      let energy = 0; for (const x of data) energy += x * x
      if (now >= this.cueUntil && Math.sqrt(energy / data.length) > .012) {this.hasSpeech = true; this.lastSpeech = now}
      // Keep only a short pre-roll while waiting, including indefinite Auto.
      if (!this.hasSpeech && this.command.length > 16000) this.command.splice(0, this.command.length - 16000)
      if (this.hasSpeech && now - this.lastSpeech > 950 || this.command.length >= 240000) void this.transcribe()
      else if (!this.hasSpeech && !(this.mode === 'follow' && this.live === 'auto') && now - this.started > 8000) this.wake()
    } else if (!this.pushToTalk && (this.mode === 'wake' || this.speaking) && this.ring.length >= 16000 && now - this.lastDetect > 650 && !this.detecting) {
      this.lastDetect = now; void this.detect()
    }
  }
  /** Browser acoustic echo cancellation plus a bounded known-playback reference. */
  private clean(samples: Float32Array) {
    if (!this.reference || !this.context || !this.speaking) return samples
    const ref = this.reference.getChannelData(0), rate = this.reference.sampleRate
    const at = (this.context.currentTime - this.playbackAt - samples.length / 16000) * rate
    let best = 0, shift = 0
    const scoreAt = (lag: number, stride: number) => {
      let dot = 0, a = 0, b = 0
      for (let i = 0; i < samples.length; i += stride) {
        const r = ref[Math.round(at + (i + lag) * rate / 16000)] || 0, x = samples[i]
        dot += x * r; a += x * x; b += r * r
      }
      return dot / Math.sqrt(a * b || 1)
    }
    for (let lag = -14400; lag <= 3200; lag += 32) {
      const score = scoreAt(lag, 8)
      if (score > best) {best = score; shift = lag}
    }
    // Refine the acoustic delay below one coarse step. Otherwise a near copy
    // between grid points can retain the assistant's own wake word.
    const coarse = shift
    for (let lag = coarse - 32; lag <= coarse + 32; lag += 2) {
      const score = scoreAt(lag, 8)
      if (score > best) {best = score; shift = lag}
    }
    const fine = shift
    for (let lag = fine - 2; lag <= fine + 2; lag++) {
      const score = scoreAt(lag, 4)
      if (score > best) {best = score; shift = lag}
    }
    if (best < .20) return samples
    let dot = 0, energy = 0
    for (let i = 0; i < samples.length; i++) {const r = ref[Math.round(at + (i + shift) * rate / 16000)] || 0; dot += samples[i] * r; energy += r * r}
    const gain = Math.max(0, Math.min(8, dot / (energy || 1)))
    return samples.map((x, i) => x - gain * (ref[Math.round(at + (i + shift) * rate / 16000)] || 0))
  }
  private async detect() {
    const generation = this.generation, playbackEpoch = this.playbackEpoch, end = this.samples, raw = new Float32Array(this.ring), c = new AbortController()
    this.detecting = true; this.network.add(c)
    const timeout = setTimeout(() => c.abort(), 5000)
    try {
      const result = await api('/voice/wakeword/detect', {method: 'POST', body: wav(this.clean(raw)), headers: {'Content-Type': 'audio/wav'}, signal: c.signal})
      if (!result.detected || generation !== this.generation || playbackEpoch !== this.playbackEpoch || !this.active || !(this.mode === 'wake' || this.speaking)) return
      // Preserve words spoken while the inference request was in flight.
      const tail = Math.min(this.samples - end, this.ring.length), boundary = Math.max(0, Math.min(raw.length, Math.round(result.wake_end_ms * 16)))
      if (!Number.isFinite(boundary)) return
      const captured = this.clean(new Float32Array([...raw, ...(tail ? this.ring.slice(-tail) : [])]))
      const preRoll = [...captured.slice(boundary)]
      this.listen(); this.command = preRoll
      this.hasSpeech = preRoll.some(x => Math.abs(x) > .035)
    } catch (e) {
      if (generation === this.generation && !c.signal.aborted) {this.fail('Activación BOBIK: ' + String(e)); this.stop()}
    } finally {clearTimeout(timeout); this.network.delete(c); this.detecting = false}
  }
  private async transcribe() {
    const samples = new Float32Array(this.command), hasSpeech = this.hasSpeech, generation = this.generation
    this.command = []; this.mode = 'busy'
    if (!hasSpeech || samples.length < 3200) {this.wake(); return}
    this.state('Transcribiendo en el PC…')
    const c = new AbortController(); this.network.add(c)
    try {
      const result = await api('/audio/stt', {method: 'POST', body: wav(samples), headers: {'Content-Type': 'audio/wav'}, signal: c.signal})
      if (generation !== this.generation) return
      if (result.text?.trim()) await this.text(result.text)
    } catch (e) {if (!c.signal.aborted) this.fail(String(e))}
    finally {this.network.delete(c); if (generation === this.generation && !this.speaking && this.mode === 'busy') this.wake()}
  }
  async say(text: string) {
    this.stopSpeech()
    const epoch = this.playbackEpoch, c = new AbortController(); this.network.add(c)
    this.state('Preparando voz en el PC…')
    try {
      await this.audio()
      const response = await request('/audio/tts', {...json('POST', {text: text.slice(0, 5000)}), signal: c.signal})
      const buffer = await this.context!.decodeAudioData(await response.arrayBuffer())
      if (epoch !== this.playbackEpoch || c.signal.aborted) return
      const source = this.context!.createBufferSource(), gain = this.context!.createGain()
      this.source = source; this.gain = gain; this.reference = buffer; this.playbackAt = this.context!.currentTime
      source.buffer = buffer; gain.gain.value = this.volume * (this.cueSource ? .5 : 1); source.connect(gain).connect(this.context!.destination)
      this.speaking = true; this.mode = 'busy'; this.state(this.active ? 'BOBIK está hablando · puedes decir BOBIK' : 'BOBIK está hablando · F2 para interrumpir')
      await new Promise<void>(resolve => {this.finishPlayback = resolve; source.onended = () => {gain.disconnect(); source.disconnect(); resolve()}; source.start()})
      if (epoch === this.playbackEpoch) {
        this.speaking = false; this.source = undefined; this.reference = undefined; this.finishPlayback = undefined
        if (this.active && this.live !== 'off' && !this.pushToTalk) {
          this.mode = 'follow'; this.command = []; this.hasSpeech = false; this.started = performance.now(); this.lastSpeech = this.started
          this.state(this.live === 'auto' ? 'Live automático · te escucho' : 'Te escucho durante 8 segundos…'); this.cue()
        } else this.wake()
      }
    } catch (e) {if (!c.signal.aborted && epoch === this.playbackEpoch) {this.stopSpeech(); this.fail('Voz: ' + String(e)); this.wake()}}
    finally {this.network.delete(c)}
  }
  setVolume(value: number) {this.volume = Math.max(0, Math.min(1, value)); this.syncVolume()}
  alarm() {this.cue()}
}
