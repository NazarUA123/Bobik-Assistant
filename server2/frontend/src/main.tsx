import React from 'react'
import {createRoot} from 'react-dom/client'
import App from './App'
import WebApp from './WebApp'
import './styles.css'
import {AppearanceProvider, initializeAppearance} from './components/AppearanceSettings'
import './appearance.css'
import './liquid-glass.css'
initializeAppearance()
const Component = location.port === '9443' || location.pathname === '/app' ? WebApp : App
createRoot(document.getElementById('root')!).render(<React.StrictMode><AppearanceProvider><Component/></AppearanceProvider></React.StrictMode>)
