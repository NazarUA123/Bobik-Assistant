import {useEffect, useLayoutEffect, useMemo, useRef, useState} from 'react'
import Markdown, {type Components} from 'react-markdown'
import remarkGfm from 'remark-gfm'
import './typing-message.css'

const segmenter = new Intl.Segmenter(undefined, {granularity:'grapheme'})

export default function TypingMessage({text, active, components}: {text: string; active: boolean; components?: Components}) {
  const [reduced, setReduced] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [visible, setVisible] = useState(text)
  const ends = useMemo(() => Array.from(segmenter.segment(text), part => part.index + part.segment.length), [text])
  const state = useRef({source:text, shown:text.length, ends, frame:0, last:0})
  // Completed, cancelled and historical messages always show the whole available text.
  // The animation never owns or modifies the stored response.
  useLayoutEffect(() => {
    const s = state.current, replaced = !text.startsWith(s.source)
    s.source = text; s.ends = ends
    if (!active || reduced || replaced || document.hidden) {
      cancelAnimationFrame(s.frame); s.frame = 0; s.shown = text.length; setVisible(text)
      return
    }
    function tick(now: number) {
      s.frame = 0
      const elapsed = Math.min(80, now - s.last)
      // Render at most 25 times/second; adapt to bursts instead of building a long queue.
      if (elapsed >= 40) {
        s.last = now
        const desired = Math.min(s.source.length, s.shown + Math.max(1, Math.ceil(Math.max(85, (s.source.length - s.shown) / .22) * elapsed / 1000)))
        let lo = 0, hi = s.ends.length
        while (lo < hi) {const mid = (lo + hi) >>> 1; if (s.ends[mid] < desired) lo = mid + 1; else hi = mid}
        s.shown = s.ends[lo] ?? s.source.length
        setVisible(s.source.slice(0, s.shown))
      }
      if (s.shown < s.source.length) s.frame = requestAnimationFrame(tick)
    }
    if (!s.frame && s.shown < s.source.length) {s.last = performance.now(); s.frame = requestAnimationFrame(tick)}
  }, [text, ends, active, reduced])
  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)')
    const change = () => setReduced(media.matches)
    const flushHidden = () => {
      if (!document.hidden) return
      const s = state.current; cancelAnimationFrame(s.frame); s.frame = 0
      s.shown = s.source.length; setVisible(s.source)
    }
    media.addEventListener('change', change); document.addEventListener('visibilitychange', flushHidden)
    return () => {
      media.removeEventListener('change', change); document.removeEventListener('visibilitychange', flushHidden)
      cancelAnimationFrame(state.current.frame); state.current.frame = 0
    }
  }, [])
  const content = !active || reduced || !text.startsWith(visible) ? text : visible
  return <div className={'typing-message' + (active ? ' is-writing' : '')} aria-busy={active}>
    <div className="typing-markdown"><Markdown remarkPlugins={[remarkGfm]} components={components}>{content}</Markdown>{active && text && <span className="typing-caret" aria-hidden="true"/>}</div>
    {active && <div className="typing-indicator" role="status"><span className="typing-dots" aria-hidden="true"><i/><i/><i/></span><span>{text ? 'BOBIK está escribiendo…' : 'BOBIK está pensando…'}</span></div>}
  </div>
}
