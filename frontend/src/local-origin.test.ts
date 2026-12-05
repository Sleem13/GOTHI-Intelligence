// @vitest-environment node
import { fileURLToPath } from 'node:url'
import { resolveConfig } from 'vite'
import { expect, it } from 'vitest'

it('disables cross-origin reads in development and preview', async () => {
  const configFile = fileURLToPath(new URL('../vite.config.ts', import.meta.url))
  const { server, preview } = await resolveConfig({ configFile }, 'serve')
  expect(server.cors).toBe(false)
  expect(preview.cors).toBe(false)
})
