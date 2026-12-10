import { afterEach, expect, it } from 'vitest'
import { loadLayout, saveLayout, validateLayout } from './studioLayout'

afterEach(() => localStorage.clear())

it('restores all presentation settings and discards source-specific fields', () => {
  const layout = { template: 'weekly', format: 'pptx', chart: 'line', wide: false, landscape: true,
    metrics: ['occupancy', 'available'], sections: ['evidence', 'comparison'] }
  const scoped = { ...layout, report_id: 'temporary-report', facility: 'DEMO-A', start: '2026-01-01',
    evidence_sha256: 'temporary-digest', author: 'temporary-user' }
  saveLayout(scoped)
  expect(loadLayout()).toEqual(layout)
  expect(JSON.parse(localStorage.getItem('gothi.studio.layout.v1')!)).toEqual(layout)
})

it('migrates the template-only layout and normalizes invalid settings', () => {
  localStorage.setItem('gothi.studio.layout.v1', JSON.stringify({ template: 'quality', format: 'pdf' }))
  expect(loadLayout()).toMatchObject({ template: 'quality', format: 'pdf', sections: ['quality','source','evidence'] })
  expect(validateLayout({ metrics: ['occupancy','occupancy','unknown'], sections: [], template: 'constructor' }))
    .toMatchObject({ template: 'daily', metrics: ['occupancy'], sections: [] })
  localStorage.setItem('gothi.studio.layout.v1', '{')
  expect(loadLayout().metrics).toHaveLength(4)
})

it('preserves valid export language preference and rejects invalid locales', () => {
  saveLayout({ ...loadLayout(), language: 'en' })
  expect(loadLayout().language).toBe('en')
  expect(validateLayout({ language: 'fr' }).language).toBeUndefined()
})
