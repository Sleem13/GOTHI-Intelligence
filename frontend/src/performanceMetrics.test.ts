import { describe, expect, it } from 'vitest'
import { buildPolylineSegments, heatmapTone, sortScorecards } from './performanceMetrics'

describe('performanceMetrics helpers', () => {
  it('splits polyline segments around missing observations without interpolating across gaps', () => {
    const segments = buildPolylineSegments([50, 75, null, 90, 100])
    expect(segments).toEqual([
      [{ index: 0, value: 50 }, { index: 1, value: 75 }],
      [{ index: 3, value: 90 }, { index: 4, value: 100 }],
    ])
  })

  it('classifies matrix cells while keeping missing, invalid and zero capacity distinct', () => {
    expect(heatmapTone({ status: 'missing', occupancy_pct: null })).toBe('missing')
    expect(heatmapTone({ status: 'invalid', occupancy_pct: null })).toBe('invalid')
    expect(heatmapTone({ status: 'zero_capacity', occupancy_pct: null })).toBe('zero')
    expect(heatmapTone({ status: 'valid', occupancy_pct: 91 })).toBe('high')
    expect(heatmapTone({ status: 'valid', occupancy_pct: 74 })).toBe('mid')
    expect(heatmapTone({ status: 'valid', occupancy_pct: 55 })).toBe('low')
    expect(heatmapTone({ status: 'valid', occupancy_pct: 30 })).toBe('very-low')
  })

  it('orders ranked facilities before unranked incomplete facilities', () => {
    const base = {
      completeness_pct: 100, bed_days: 100, occupied_bed_days: 50, free_bed_days: 50,
      peak_day: null, peak_occupancy_pct: null, trough_day: null, trough_occupancy_pct: null,
      volatility_pp: null, threshold_breach_days: null, gap_days: 0, source_lines: [],
    }
    const ordered = sortScorecards([
      { ...base, id: 'DEMO-C', rank: null, occupancy_pct: 95 },
      { ...base, id: 'DEMO-A', rank: 2, occupancy_pct: 75 },
      { ...base, id: 'DEMO-B', rank: 1, occupancy_pct: 82.5 },
    ])
    expect(ordered.map(c => c.id)).toEqual(['DEMO-B', 'DEMO-A', 'DEMO-C'])
  })
})
