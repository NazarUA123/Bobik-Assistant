import {useEffect, useRef} from 'react'

const surfaces = '.composer, .web-dock, .settings-page section, .web-settings section, .appearance-settings'
const switches = '.settings-page input[type="checkbox"], .web-settings input[type="checkbox"], .appearance-reduce input'
const controls = '.app button:not(.scrim), .bobik-web button, .appearance-color, .appearance-choice, .settings-page input[type="range"], .web-settings input[type="range"]'
const ns = 'http://www.w3.org/2000/svg'

// A neutral center and a curved displacement field at the rim form a lens.
// Only backdrop pixels pass through it: labels, carets and text stay sharp.
function lensMap(width: number, height: number, radius: number) {
  const ratio = Math.min(1, 256 / Math.max(width, height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(2, Math.round(width * ratio))
  canvas.height = Math.max(2, Math.round(height * ratio))
  const ctx = canvas.getContext('2d')
  if (!ctx) return null
  const pixels = ctx.createImageData(canvas.width, canvas.height)
  const r = Math.min(radius, width / 2, height / 2)
  const band = Math.min(20, height * .45)
  for (let y = 0; y < canvas.height; y++) for (let x = 0; x < canvas.width; x++) {
    const px = (x + .5) / canvas.width * width - width / 2
    const py = (y + .5) / canvas.height * height - height / 2
    const qx = Math.abs(px) - (width / 2 - r)
    const qy = Math.abs(py) - (height / 2 - r)
    const ox = Math.max(qx, 0), oy = Math.max(qy, 0)
    const length = Math.hypot(ox, oy)
    const depth = -(length + Math.min(Math.max(qx, qy), 0) - r)
    const bend = depth > 0 && depth < band ? Math.sin(Math.PI * depth / band) ** .8 : 0
    const nx = length ? ox / length : qx > qy ? 1 : 0
    const ny = length ? oy / length : qx > qy ? 0 : 1
    const i = (y * canvas.width + x) * 4
    pixels.data[i] = 128 + Math.sign(px) * nx * bend * 112
    pixels.data[i + 1] = 128 + Math.sign(py) * ny * bend * 112
    pixels.data[i + 2] = 128
    pixels.data[i + 3] = 255
  }
  ctx.putImageData(pixels, 0, 0)
  return canvas.toDataURL()
}

type Spring = {position: number; velocity: number; target: number}
type GlassNode = {
  node: HTMLElement; lens?: SVGFilterElement; image?: SVGFEImageElement
  sx: Spring; sy: Spring; lightX: Spring; lightY: Spring; width: number; height: number; typingTimer?: number
}
const spring = (position: number): Spring => ({position, velocity: 0, target: position})
function step(s: Spring, dt: number) {
  s.velocity += ((s.target - s.position) * 240 - s.velocity * 9) * dt
  s.position += s.velocity * dt
  if (Math.abs(s.target - s.position) < .0001 && Math.abs(s.velocity) < .0001) {
    s.position = s.target; s.velocity = 0
  }
  return s.position !== s.target || s.velocity !== 0
}

export default function LiquidGlassEffects({enabled, reducedTransparency}: {enabled: boolean; reducedTransparency: boolean}) {
  const reduced = useRef(reducedTransparency)
  reduced.current = reducedTransparency
  const refresh = useRef<(() => void) | null>(null)
  useEffect(() => {
    if (!enabled) return
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    const contrast = matchMedia('(prefers-contrast: more)')
    const transparency = matchMedia('(prefers-reduced-transparency: reduce)')
    const svg = document.createElementNS(ns, 'svg')
    svg.classList.add('liquid-filter-library')
    svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('focusable', 'false')
    const defs = document.createElementNS(ns, 'defs'); svg.append(defs); document.body.append(svg)
    const nodes = new Map<HTMLElement, GlassNode>()
    const visibleBubbles = new WeakSet<HTMLElement>()
    let counter = 0, frame = 0, reconcileFrame = 0, previous = 0
    let pressed: GlassNode | undefined, hovered: GlassNode | undefined
    const active = new Set<GlassNode>()
    const noTransparency = () => reduced.current || transparency.matches || contrast.matches
    function draw(now: number) {
      frame = 0
      const dt = Math.min((now - previous) / 1000 || 1 / 60, .064); previous = now
      const slices = Math.max(1, Math.ceil(dt * 120))
      for (const state of active) {
        let moving = false
        for (const s of [state.sx, state.sy, state.lightX, state.lightY]) {
          let settling = false
          for (let i = 0; i < slices; i++) settling = step(s, dt / slices)
          moving = settling || moving
        }
        state.node.style.setProperty('--lg-scale-x', String(state.sx.position))
        state.node.style.setProperty('--lg-scale-y', String(state.sy.position))
        state.node.style.setProperty('--lg-light-x', `${state.lightX.position}%`)
        state.node.style.setProperty('--lg-light-y', `${state.lightY.position}%`)
        if (!moving) active.delete(state)
      }
      if (active.size) frame = requestAnimationFrame(draw)
    }
    function wake(state: GlassNode) {
      if (motion.matches) return
      active.add(state)
      if (!frame) {previous = performance.now(); frame = requestAnimationFrame(draw)}
    }
    function makeLens(state: GlassNode) {
      if (noTransparency()) return
      const bubble = state.node.classList.contains('lg-bubble')
      if (!state.node.classList.contains('lg-surface') && !bubble) return
      if (bubble && !visibleBubbles.has(state.node)) return
      const width = state.node.offsetWidth, height = state.node.offsetHeight
      if (!width || !height || (width === state.width && height === state.height)) return
      state.width = width; state.height = height
      const radius = parseFloat(getComputedStyle(state.node).borderTopLeftRadius) || 24
      const map = lensMap(width, height, radius)
      if (!map) return
      if (!state.lens) {
        const filter = document.createElementNS(ns, 'filter')
        filter.id = `bobik-liquid-lens-${++counter}`
        filter.setAttribute('x', '0'); filter.setAttribute('y', '0')
        filter.setAttribute('width', '100%'); filter.setAttribute('height', '100%')
        filter.setAttribute('color-interpolation-filters', 'sRGB')
        const image = document.createElementNS(ns, 'feImage')
        image.setAttribute('width', '100%'); image.setAttribute('height', '100%')
        image.setAttribute('preserveAspectRatio', 'none'); image.setAttribute('result', 'lens')
        const displacement = document.createElementNS(ns, 'feDisplacementMap')
        displacement.setAttribute('in', 'SourceGraphic'); displacement.setAttribute('in2', 'lens')
        displacement.setAttribute('scale', bubble ? '8' : state.node.matches('input') ? '10' : '22')
        displacement.setAttribute('xChannelSelector', 'R'); displacement.setAttribute('yChannelSelector', 'G')
        filter.append(image, displacement); defs.append(filter)
        state.lens = filter; state.image = image
        // Absolute fragment URLs also work when CSS is served from /assets/.
        const url = new URL(location.href); url.hash = filter.id
        state.node.style.setProperty('--lg-refraction', `url("${url.href}")`)
      }
      state.image?.setAttribute('href', map)
    }
    const resize = new ResizeObserver(entries => {
      for (const entry of entries) {const state = nodes.get(entry.target as HTMLElement); if (state) makeLens(state)}
    })
    // Long conversation lists need lenses only for the buttons near the viewport.
    const visibility = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const node = entry.target as HTMLElement, state = nodes.get(node)
        if (!state) continue
        if (entry.isIntersecting) {visibleBubbles.add(node); makeLens(state)}
        else {
          visibleBubbles.delete(node); state.lens?.remove()
          state.lens = undefined; state.image = undefined; state.width = state.height = 0
          node.style.removeProperty('--lg-refraction')
        }
      }
    }, {rootMargin:'100px'})
    function forget(state: GlassNode) {
      resize.unobserve(state.node); visibility.unobserve(state.node); state.lens?.remove(); active.delete(state)
      state.node.classList.remove('lg-surface', 'lg-control', 'lg-switch', 'lg-bubble')
      delete state.node.dataset.lgHeld
      delete state.node.dataset.lgTyping; clearTimeout(state.typingTimer)
      for (const property of ['--lg-refraction', '--lg-scale-x', '--lg-scale-y', '--lg-light-x', '--lg-light-y']) state.node.style.removeProperty(property)
      nodes.delete(state.node)
      if (hovered === state) hovered = undefined
      if (pressed === state) pressed = undefined
    }
    function reconcile() {
      reconcileFrame = 0
      for (const state of nodes.values()) if (!state.node.isConnected) forget(state)
      for (const node of document.querySelectorAll<HTMLElement>(`${surfaces}, ${switches}, ${controls}`)) {
        const surface = node.matches(`${surfaces}, ${switches}`)
        const className = surface ? 'lg-surface' : 'lg-control'
        if (!node.classList.contains(className)) node.classList.add(className)
        if (node.matches(switches) && !node.classList.contains('lg-switch')) node.classList.add('lg-switch')
        const bubble = node.matches('button')
        if (bubble && !node.classList.contains('lg-bubble')) node.classList.add('lg-bubble')
        if (nodes.has(node)) continue
        const state: GlassNode = {node, sx:spring(1), sy:spring(1), lightX:spring(50), lightY:spring(15), width:0, height:0}
        nodes.set(node, state)
        if (surface || bubble) resize.observe(node)
        if (bubble) visibility.observe(node)
      }
    }
    const observer = new MutationObserver(() => {if (!reconcileFrame) reconcileFrame = requestAnimationFrame(reconcile)})
    observer.observe(document.getElementById('root')!, {childList:true, subtree:true, attributes:true, attributeFilter:['class']})
    reconcile()
    const closest = (target: EventTarget | null) => {
      if (!(target instanceof Element)) return undefined
      const label = target.closest('label')
      if (label?.control instanceof HTMLInputElement && label.control.type === 'checkbox') {
        const state = nodes.get(label.control)
        if (state) return state
      }
      return nodes.get(target.closest<HTMLElement>('.lg-surface, .lg-control')!)
    }
    function hoverScale(state: GlassNode) {
      if (state.node.matches(surfaces)) return [1, 1]
      return state.node.matches('input[type="range"]') ? [1.015, 1.1] : [1.055, 1.09]
    }
    function release() {
      if (!pressed) return
      delete pressed.node.dataset.lgHeld
      const [sx, sy] = pressed === hovered ? hoverScale(pressed) : [1, 1]
      pressed.sx.target = sx; pressed.sy.target = sy
      // An impulse makes even a very quick tap visibly squash and rebound.
      const panel = pressed.node.matches('.settings-page section, .web-settings section, .appearance-settings')
      pressed.sx.velocity = panel ? -.08 : -.7
      pressed.sy.velocity = panel ? .12 : 1.1
      wake(pressed); pressed = undefined
    }
    function cancelPress() {
      if (!pressed) return
      delete pressed.node.dataset.lgHeld
      pressed.sx.target = pressed.sy.target = 1
      wake(pressed); pressed = undefined
    }
    function press(state: GlassNode | undefined) {
      release()
      if (!state || state.node.matches(':disabled') || state.node.closest('fieldset:disabled')) return
      pressed = state; state.node.dataset.lgHeld = 'true'
      const panel = state.node.matches('.settings-page section, .web-settings section, .appearance-settings')
      const bar = state.node.matches('.composer, .web-dock')
      const slider = state.node.matches('input[type="range"]')
      state.sx.target = panel ? .99 : bar ? .975 : slider ? .985 : .88
      state.sy.target = panel ? .975 : bar ? 1.065 : slider ? 1.22 : 1.16
      wake(state)
    }
    function pointerDown(event: PointerEvent) {if (event.isPrimary && event.button === 0) press(closest(event.target))}
    function pointerMove(event: PointerEvent) {
      if (event.pointerType === 'touch' || motion.matches) return
      const candidate = closest(event.target)
      const state = candidate && !candidate.node.matches(':disabled') && !candidate.node.closest('fieldset:disabled') ? candidate : undefined
      if (state !== hovered && hovered) {
        hovered.lightX.target = 50; hovered.lightY.target = 15
        if (hovered !== pressed) hovered.sx.target = hovered.sy.target = 1
        wake(hovered)
      }
      if (state !== hovered && state && state !== pressed) {
        const [sx, sy] = hoverScale(state)
        state.sx.target = sx; state.sy.target = sy
      }
      hovered = state
      if (!state) return
      const box = state.node.getBoundingClientRect()
      if (!box.width || !box.height) return
      state.lightX.target = Math.max(0, Math.min(100, (event.clientX - box.left) / box.width * 100))
      state.lightY.target = Math.max(0, Math.min(100, (event.clientY - box.top) / box.height * 100))
      wake(state)
    }
    function pointerLeave() {
      if (!hovered) return
      hovered.lightX.target = 50; hovered.lightY.target = 15
      if (hovered !== pressed) hovered.sx.target = hovered.sy.target = 1
      wake(hovered); hovered = undefined
    }
    function focusIn(event: FocusEvent) {
      const state = closest(event.target)
      if (!state || motion.matches || state === pressed) return
      const panel = state.node.matches('.settings-page section, .web-settings section, .appearance-settings')
      state.sx.velocity = panel ? .2 : .65
      state.sy.velocity = panel ? -.3 : -1
      wake(state)
    }
    function keyDown(event: KeyboardEvent) {
      if (event.repeat || ![' ', 'Enter'].includes(event.key)) return
      const target = event.target
      if (target instanceof Element && target.matches('button, input[type="checkbox"], input[type="radio"]')) press(closest(target))
    }
    function keyUp(event: KeyboardEvent) {if ([' ', 'Enter'].includes(event.key)) release()}
    function typing(event: Event) {
      const target = event.target
      if (motion.matches || !(target instanceof Element) || !target.matches('.composer textarea, #web-message') || (event as InputEvent).isComposing) return
      const state = nodes.get(target.closest<HTMLElement>('.composer, .web-dock')!)
      if (!state) return
      state.sx.velocity = Math.min(.18, state.sx.velocity + .06)
      state.sy.velocity = Math.max(-.45, state.sy.velocity - .18)
      state.node.dataset.lgTyping = 'true'; clearTimeout(state.typingTimer)
      state.typingTimer = window.setTimeout(() => {delete state.node.dataset.lgTyping}, 280)
      wake(state)
    }
    function resetMotion() {
      cancelPress(); cancelAnimationFrame(frame); frame = 0; active.clear(); hovered = undefined
      for (const state of nodes.values()) {
        state.sx = spring(1); state.sy = spring(1)
        state.lightX = spring(50); state.lightY = spring(15)
        clearTimeout(state.typingTimer); delete state.node.dataset.lgTyping
        for (const property of ['--lg-scale-x', '--lg-scale-y', '--lg-light-x', '--lg-light-y']) state.node.style.removeProperty(property)
      }
    }
    function refreshLenses() {
      for (const state of nodes.values()) {state.width = state.height = 0; makeLens(state)}
    }
    function visibilityChanged() {if (document.hidden) resetMotion()}
    refresh.current = refreshLenses
    document.addEventListener('pointerdown', pointerDown, {passive:true})
    document.addEventListener('pointermove', pointerMove, {passive:true})
    document.addEventListener('pointerleave', pointerLeave)
    window.addEventListener('pointerup', release); window.addEventListener('pointercancel', cancelPress)
    window.addEventListener('blur', resetMotion)
    document.addEventListener('focusin', focusIn)
    document.addEventListener('keydown', keyDown); document.addEventListener('keyup', keyUp)
    document.addEventListener('input', typing, {passive:true}); document.addEventListener('visibilitychange', visibilityChanged)
    motion.addEventListener('change', resetMotion)
    transparency.addEventListener('change', refreshLenses); contrast.addEventListener('change', refreshLenses)
    return () => {
      observer.disconnect(); resize.disconnect(); visibility.disconnect()
      cancelAnimationFrame(reconcileFrame); cancelAnimationFrame(frame)
      document.removeEventListener('pointerdown', pointerDown); document.removeEventListener('pointermove', pointerMove)
      document.removeEventListener('pointerleave', pointerLeave)
      window.removeEventListener('pointerup', release); window.removeEventListener('pointercancel', cancelPress)
      window.removeEventListener('blur', resetMotion); document.removeEventListener('focusin', focusIn)
      document.removeEventListener('keydown', keyDown); document.removeEventListener('keyup', keyUp)
      document.removeEventListener('input', typing); document.removeEventListener('visibilitychange', visibilityChanged)
      motion.removeEventListener('change', resetMotion)
      transparency.removeEventListener('change', refreshLenses); contrast.removeEventListener('change', refreshLenses)
      for (const state of nodes.values()) forget(state)
      refresh.current = null
      svg.remove()
    }
  }, [enabled])
  useEffect(() => {refresh.current?.()}, [reducedTransparency])
  return null
}
