import {useCallback, useEffect, useRef, useState} from 'react'
import {json, request} from '../services/api'

/** One local Piper request/player at a time. Stopping also cancels pending synthesis. */
export function useSpeech(fail: (message: string) => void) {
  const [speaking, setSpeaking] = useState(false)
  const current = useRef<{controller?: AbortController; player?: HTMLAudioElement; url?: string}>({})
  const version = useRef(0)
  const report = useRef(fail)
  report.current = fail
  const stop = useCallback(() => {
    ++version.current
    current.current.controller?.abort()
    const {player, url} = current.current
    if (player) {player.onended = null; player.onerror = null; player.pause(); player.removeAttribute('src'); player.load()}
    if (url) URL.revokeObjectURL(url)
    current.current = {}
    setSpeaking(false)
  }, [])
  useEffect(() => stop, [stop])
  const play = useCallback(async (text: string) => {
    stop()
    const attempt = version.current
    const controller = new AbortController()
    current.current = {controller}
    try {
      const response = await request('/audio/tts', {...json('POST', {text: text.slice(0, 5000)}), signal: controller.signal})
      const blob = await response.blob()
      if (attempt !== version.current) return
      const url = URL.createObjectURL(blob)
      const player = new Audio(url)
      current.current = {controller, player, url}
      player.onended = () => {if (attempt === version.current) stop()}
      player.onerror = () => {
        if (attempt === version.current) {stop(); report.current('No se pudo reproducir la voz local. Inténtalo de nuevo.')}
      }
      await player.play()
      if (attempt === version.current) setSpeaking(true)
    } catch (error) {
      if (attempt !== version.current) return
      stop()
      if (!(error instanceof DOMException && error.name === 'AbortError')) report.current(String(error))
    }
  }, [stop])
  return {speaking, play, stop}
}
