import {createContext, useContext, useLayoutEffect, useState, type ReactNode} from 'react'
import LiquidGlassEffects from './LiquidGlassEffects'

type Appearance = {style: 'glass' | 'classic'; theme: 'light' | 'dark'; reducedTransparency: boolean}
const storageKey = 'bobik-appearance-v1'
const defaults: Appearance = {style: 'glass', theme: 'light', reducedTransparency: false}

function readAppearance(): Appearance {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey) || 'null')
    return {
      style: value?.style === 'classic' ? 'classic' : defaults.style,
      theme: value?.theme === 'dark' ? 'dark' : defaults.theme,
      reducedTransparency: value?.reducedTransparency === true,
    }
  } catch {return {...defaults}}
}

function applyAppearance(value: Appearance) {
  const root = document.documentElement
  root.dataset.appearance = value.style
  root.dataset.theme = value.theme
  root.dataset.transparency = value.reducedTransparency ? 'reduced' : 'full'
  root.style.colorScheme = value.theme
}

export function initializeAppearance() {applyAppearance(readAppearance())}

const AppearanceContext = createContext<{
  value: Appearance
  update: (patch: Partial<Appearance>) => void
  notice: string
} | null>(null)

export function AppearanceProvider({children}: {children: ReactNode}) {
  const [value, setValue] = useState(readAppearance)
  const [notice, setNotice] = useState('')
  useLayoutEffect(() => {applyAppearance(value)}, [value])
  useLayoutEffect(() => {
    const sync = (event: StorageEvent) => {
      if (event.storageArea === localStorage && (event.key === storageKey || event.key === null)) {
        setValue(readAppearance())
        setNotice('Apariencia actualizada desde otra pestaña.')
      }
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [])
  function update(patch: Partial<Appearance>) {
    const next = {...value, ...patch}
    setValue(next)
    try {
      localStorage.setItem(storageKey, JSON.stringify(next))
      setNotice('Apariencia guardada en este navegador.')
    } catch {setNotice('Apariencia aplicada. El navegador no permite guardarla para la próxima visita.')}
  }
  return <AppearanceContext.Provider value={{value, update, notice}}><LiquidGlassEffects enabled={value.style === 'glass'} reducedTransparency={value.reducedTransparency}/>{children}</AppearanceContext.Provider>
}

export default function AppearanceSettings() {
  const context = useContext(AppearanceContext)
  if (!context) return null
  const {value, update, notice} = context
  return <section className="appearance-settings" aria-labelledby="appearance-title">
    <div className="appearance-heading"><span className="appearance-icon" aria-hidden="true">✧</span><div><h2 id="appearance-title">Apariencia</h2><p>Un espacio a tu gusto. Los cambios se guardan al elegir.</p></div></div>
    <fieldset><legend>Estilo de la interfaz</legend><div className="appearance-options">
      {([['glass', 'Liquid Glass', 'Cristal translúcido, reflejos y profundidad.'], ['classic', 'Clásico', 'Superficies sólidas y sencillas.']] as const).map(([style, title, description]) => <label className="appearance-choice" key={style}>
        <input type="radio" name="appearance-style" value={style} checked={value.style === style} onChange={() => update({style})}/>
        <span className={'appearance-swatch swatch-' + style} aria-hidden="true"><i/><i/><i/></span><strong>{title}</strong><small>{description}</small>
      </label>)}
    </div></fieldset>
    <fieldset><legend>Color</legend><div className="appearance-colors">
      {([['light', 'Claro · Blanco', '☀'], ['dark', 'Oscuro', '☾']] as const).map(([theme, title, icon]) => <label className="appearance-color" key={theme}>
        <input type="radio" name="appearance-theme" value={theme} checked={value.theme === theme} onChange={() => update({theme})}/><span aria-hidden="true">{icon}</span> {title}
      </label>)}
    </div></fieldset>
    <label className="appearance-reduce"><input type="checkbox" checked={value.reducedTransparency} onChange={e => update({reducedTransparency: e.target.checked})}/> Reducir transparencias</label>
    <p className="appearance-help">Más contraste y menos desenfoque cuando lo necesites. Se respeta también la preferencia de accesibilidad del sistema.</p>
    <p className="appearance-notice" role="status">{notice || 'Esta preferencia es independiente en cada navegador.'}</p>
  </section>
}
