import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const port = Number(process.env.GOTHI_API_PORT ?? 8000)
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Invalid GOTHI_API_PORT')
const host = '127.0.0.1'
const proxy = {
  '/v1': { target: `http://${host}:${port}`, changeOrigin: true },
  '/v2': { target: `http://${host}:${port}`, changeOrigin: true },
}

export default defineConfig({
  plugins: [react()],
  server: { host, port: 5173, strictPort: true, cors: false, proxy },
  preview: { host, port: 4173, strictPort: true, cors: false, proxy },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'] },
})
