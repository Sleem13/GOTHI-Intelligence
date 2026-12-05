import '@fontsource-variable/noto-sans-arabic'
import './styles.css'
import './governance.css'
import './copilot.css'
import './executive.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'

createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>)
