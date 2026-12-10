import { execSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const port = Number(process.env.GOTHI_API_PORT ?? 8000)
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Invalid GOTHI_API_PORT')
const host = '127.0.0.1'
const proxy = {
  '/v1': { target: `http://${host}:${port}`, changeOrigin: true },
  '/v2': { target: `http://${host}:${port}`, changeOrigin: true },
}

function readGit(cmd: string): string {
  try {
    const out = execSync(cmd, { encoding: 'utf-8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 2000 }).trim()
    return out || 'unavailable'
  } catch {
    return 'unavailable'
  }
}

const gitBranch = process.env.GOTHI_GIT_BRANCH || readGit('git rev-parse --abbrev-ref HEAD')
const gitCommit = process.env.GOTHI_GIT_COMMIT || readGit('git rev-parse HEAD')
const gitCommitShort = gitCommit !== 'unavailable' && gitCommit.length >= 7 ? gitCommit.slice(0, 7) : 'unavailable'
const buildTimestamp = process.env.GOTHI_BUILD_TIMESTAMP || new Date().toISOString()
const frontendBuildId = `gothi-fe-${gitCommitShort === 'unavailable' ? 'nogit' : gitCommitShort}-${randomBytes(3).toString('hex')}`

export default defineConfig({
  plugins: [react()],
  define: {
    __GOTHI_APP_VERSION__: JSON.stringify('2.0.0-phase-c1'),
    __GOTHI_API_CONTRACT__: JSON.stringify('v1+v2'),
    __GOTHI_GIT_BRANCH__: JSON.stringify(gitBranch),
    __GOTHI_GIT_COMMIT__: JSON.stringify(gitCommit),
    __GOTHI_GIT_COMMIT_SHORT__: JSON.stringify(gitCommitShort),
    __GOTHI_BUILD_TIMESTAMP__: JSON.stringify(buildTimestamp),
    __GOTHI_FRONTEND_BUILD_ID__: JSON.stringify(frontendBuildId),
  },
  server: { host, port: 5173, strictPort: true, cors: false, proxy },
  preview: { host, port: 4173, strictPort: true, cors: false, proxy },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'] },
})
