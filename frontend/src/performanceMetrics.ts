import type { FacilityScorecard, MatrixCell } from './commandContext'

export interface SeriesSegmentPoint {
  index: number
  value: number
}

export function buildPolylineSegments(values: (number | null)[]): SeriesSegmentPoint[][] {
  const segments: SeriesSegmentPoint[][] = []
  let current: SeriesSegmentPoint[] = []
  values.forEach((value, index) => {
    if (value === null || !Number.isFinite(value)) {
      if (current.length) {
        segments.push(current)
        current = []
      }
      return
    }
    current.push({ index, value: Math.max(0, Math.min(100, value)) })
  })
  if (current.length) segments.push(current)
  return segments
}

export function heatmapTone(cell: Pick<MatrixCell, 'status' | 'occupancy_pct'>): string {
  if (cell.status === 'invalid') return 'invalid'
  if (cell.status === 'missing') return 'missing'
  if (cell.status === 'zero_capacity' || cell.occupancy_pct === null) return 'zero'
  if (cell.occupancy_pct >= 85) return 'high'
  if (cell.occupancy_pct >= 70) return 'mid'
  if (cell.occupancy_pct >= 50) return 'low'
  return 'very-low'
}

export function sortScorecards(cards: FacilityScorecard[]): FacilityScorecard[] {
  return [...cards].sort((a, b) => {
    const ar = a.rank ?? Number.MAX_SAFE_INTEGER
    const br = b.rank ?? Number.MAX_SAFE_INTEGER
    if (ar !== br) return ar - br
    const ao = a.occupancy_pct ?? -1
    const bo = b.occupancy_pct ?? -1
    if (ao !== bo) return bo - ao
    return a.id.localeCompare(b.id)
  })
}
