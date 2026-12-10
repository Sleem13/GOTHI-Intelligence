import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { Dashboard } from './Dashboard'
import { Geography } from './Geography'
import { LocaleProvider } from './i18n'
import type { Run } from './api'

const sampleRun: Run = {
  schema_version: '1.0', synthetic_only: true, id: 'run-loc-1',
  created_at: '2026-01-02T10:00:00Z', status: 'analyzed', report_status: 'draft_requires_human_review',
  scope: { start: '2026-01-01', end: '2026-01-02', expected_units: ['DEMO-A'] },
  source: { kind: 'demo', sha256: null, generator_version: 'seed-v1', columns: null },
  quality: { input_rows: 2, valid_rows: 2, quarantined_rows: 0, issue_count: 0 },
  metrics: {
    expected_unit_days: 2, valid_unit_days: 2, completeness_pct: 100,
    period: { bed_days: 200, occupied_bed_days: 150, occupancy_pct: 75 },
    latest_day: { beds: 100, occupied: 80, occupancy_pct: 80, reporting_units: 1 },
  },
  audit: [],
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  document.documentElement.lang = 'ar'
  document.documentElement.dir = 'rtl'
})

describe('Bilingual Arabic/English localization and RTL/LTR switching', () => {
  it('defaults to Arabic RTL and toggles cleanly to English LTR and back on login screen', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 401 })))
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible()
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')

    await user.click(screen.getByRole('button', { name: 'English' }))
    expect(screen.getByRole('heading', { name: 'Sign In' })).toBeVisible()
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')
    expect(localStorage.getItem('gothi.ui.locale.v1')).toBe('en')

    await user.click(screen.getByRole('button', { name: 'العربية' }))
    expect(screen.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible()
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
  })

  it('renders secondary Dashboard and Geography views cleanly in English LTR', () => {
    render(
      <LocaleProvider initial="en">
        <Dashboard run={sampleRun} openQuality={() => undefined} />
        <Geography
          facilities={[{ id: 'DEMO-A', name_ar: 'مرفق الأفق', name_en: 'Horizon Facility', latitude: 30.85, longitude: 30.65, governorate: null, region: 'North', occupancy: 75 }]}
          selected="DEMO-A"
          onSelect={() => undefined}
          onOpen={() => undefined}
        />
      </LocaleProvider>,
    )
    expect(screen.getByText('Weighted Occupancy')).toBeVisible()
    expect(screen.getByText('Period Summary')).toBeVisible()
    expect(screen.getByText('Facility Map')).toBeVisible()
    expect(screen.getAllByText('Horizon Facility').length).toBeGreaterThanOrEqual(1)
  })
})
