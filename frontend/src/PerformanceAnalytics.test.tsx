import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { PerformanceAnalytics } from './PerformanceAnalytics'
import { LocaleProvider } from './i18n'
import type { CommandData, Facility } from './commandContext'

const facilities: Facility[] = [
  { id: 'DEMO-A', name_ar: 'مرفق الأفق', name_en: 'Horizon exercise facility', region: 'الشمال', governorate: null, latitude: 30.85, longitude: 30.65, version: 1, source: 'synthetic-registry-v1' },
  { id: 'DEMO-B', name_ar: 'مرفق الوادي', name_en: 'Valley exercise facility', region: 'الوسط', governorate: null, latitude: 28.12, longitude: 30.8, version: 1, source: 'synthetic-registry-v1' },
]

const commandData: CommandData = {
  data_classification: 'synthetic_demonstration',
  source: { kind: 'run', id: 'run-1', version: null, start: '2026-02-01', end: '2026-02-02', run_created_at: '2026-02-02T10:00:00Z', sha256: 'abc' },
  metrics: {
    expected_unit_days: 4, valid_unit_days: 3, completeness_pct: 75,
    period: { bed_days: 210, occupied_bed_days: 160, occupancy_pct: 76.19 },
    latest_day: { beds: 100, occupied: 80, occupancy_pct: 80, reporting_units: 1 },
  },
  source_lines: [2, 3, 4],
  facilities: [],
  trend: [
    { day: '2026-02-01', metrics: { expected_unit_days: 2, valid_unit_days: 2, completeness_pct: 100, period: { bed_days: 110, occupied_bed_days: 80, occupancy_pct: 72.73 }, latest_day: { beds: 110, occupied: 80, occupancy_pct: 72.73, reporting_units: 2 } }, source_lines: [2, 3] },
    { day: '2026-02-02', metrics: { expected_unit_days: 2, valid_unit_days: 1, completeness_pct: 50, period: { bed_days: 100, occupied_bed_days: 80, occupancy_pct: 80 }, latest_day: { beds: 100, occupied: 80, occupancy_pct: 80, reporting_units: 1 } }, source_lines: [4] },
  ],
  issues_available: true,
  issues: [{ line: 5, code: 'occupied_exceeds_capacity', field: 'occupied' }],
  gaps: [{ unit: 'DEMO-B', day: '2026-02-02', status: 'invalid' }],
  alerts: [],
  briefing: { previous: null, highest: ['DEMO-A'], lowest: ['DEMO-A'], follow_up: 'راجع الأدلة', limitation: 'بيانات اصطناعية' },
  performance: {
    occupancy_threshold: 80,
    change_threshold: null,
    scorecards: [
      { id: 'DEMO-A', rank: 1, occupancy_pct: 75, completeness_pct: 100, bed_days: 200, occupied_bed_days: 150, free_bed_days: 50, peak_day: '2026-02-02', peak_occupancy_pct: 80, trough_day: '2026-02-01', trough_occupancy_pct: 70, volatility_pp: 5, threshold_breach_days: 1, gap_days: 0, source_lines: [2, 4] },
      { id: 'DEMO-B', rank: null, occupancy_pct: 100, completeness_pct: 50, bed_days: 10, occupied_bed_days: 10, free_bed_days: 0, peak_day: '2026-02-01', peak_occupancy_pct: 100, trough_day: '2026-02-01', trough_occupancy_pct: 100, volatility_pp: null, threshold_breach_days: 1, gap_days: 1, source_lines: [3] },
    ],
    matrix: {
      days: ['2026-02-01', '2026-02-02'],
      rows: [
        { id: 'DEMO-A', cells: [{ day: '2026-02-01', occupancy_pct: 70, occupied: 70, beds: 100, status: 'valid', line: 2 }, { day: '2026-02-02', occupancy_pct: 80, occupied: 80, beds: 100, status: 'valid', line: 4 }] },
        { id: 'DEMO-B', cells: [{ day: '2026-02-01', occupancy_pct: 100, occupied: 10, beds: 10, status: 'valid', line: 3 }, { day: '2026-02-02', occupancy_pct: null, occupied: null, beds: null, status: 'invalid', line: null }] },
      ],
    },
    weekday_profile: [
      { weekday: 6, label_ar: 'الأحد', label_en: 'Sun', valid_unit_days: 2, bed_days: 110, occupied_bed_days: 80, occupancy_pct: 72.73 },
      { weekday: 0, label_ar: 'الاثنين', label_en: 'Mon', valid_unit_days: 1, bed_days: 100, occupied_bed_days: 80, occupancy_pct: 80 },
    ],
    findings: [
      { id: 'threshold-DEMO-B', severity: 'warning', code: 'occupancy_threshold_exceeded', title_ar: 'تجاوز حد الإشغال في DEMO-B', title_en: 'Occupancy threshold exceeded at DEMO-B', detail_ar: 'تجاوز الحد 80%', detail_en: 'Exceeded 80% threshold', metric_value: 100, threshold: 80, facility_id: 'DEMO-B', source_lines: [3] },
    ],
  },
}

describe('PerformanceAnalytics component', () => {
  it('renders interactive bilingual charts, table toggle, matrix, and evidence inspection callbacks', async () => {
    const onOpen = vi.fn()
    const onFilter = vi.fn()
    const onInspect = vi.fn()
    const user = userEvent.setup()

    render(
      <LocaleProvider initial="en">
        <PerformanceAnalytics
          data={commandData}
          facilities={facilities}
          onOpenFacility={onOpen}
          onFilterDay={onFilter}
          onInspectLines={onInspect}
        />
      </LocaleProvider>,
    )

    expect(screen.getByText('Decision-Support Findings')).toBeVisible()
    expect(screen.getByText('Occupancy threshold exceeded at DEMO-B')).toBeVisible()
    expect(screen.getByText('Configured policy threshold: 80%')).toBeVisible()

    // Inspect evidence from finding card
    await user.click(screen.getByRole('button', { name: /Inspect evidence/i }))
    expect(onInspect).toHaveBeenCalledWith([3])

    // Toggle accessible data table view
    await user.click(screen.getByRole('button', { name: 'Show data table' }))
    expect(screen.getByRole('table', { name: 'Multi-facility daily trend table' })).toBeVisible()

    // Invalid matrix cell triggers day filter (not imputed zero)
    const invalidCell = screen.getByRole('button', { name: /DEMO-B · 2026-02-02 · invalid/ })
    expect(invalidCell).toHaveTextContent('!')
    await user.click(invalidCell)
    expect(onFilter).toHaveBeenCalledWith('2026-02-02')
  })
})
