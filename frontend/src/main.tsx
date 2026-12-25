import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { applyTheme } from './lib/settings'
import { startTracking } from './lib/track'
import { noteVisit } from './lib/visit'

applyTheme()
startTracking()
noteVisit()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
