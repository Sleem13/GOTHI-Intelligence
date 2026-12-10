import { request } from './api'

export interface CriticalCareMetricsBlock {
  active_beds: number
  inactive_beds: number
  available_bed_days: number
  admissions_by_coverage: Record<'FREE' | 'STATE_EXPENSE' | 'INSURANCE' | 'CASH', number>
  total_admissions: number
  coverage_share_pct: Record<'FREE' | 'STATE_EXPENSE' | 'INSURANCE' | 'CASH', number | null>
  discharges_alive: number
  deaths: number
  total_discharges: number
  treatment_days: number
  weighted_occupancy_pct: number | null
  mortality_rate_pct: number | null
  alos_days: number | null
  bed_turnover_rate: number | null
  value_state: string
  anomaly_flag: string | null
  flag_over_100: boolean
}

export interface CellProvenanceEntry {
  source_version_id: string
  template_family: string
  sheet_name: string
  cell_ref: string
  row_index: number
  col_index: number
  raw_text: string | null
  formula_text: string | null
  value_state: string
  numeric_value: number | null
  reconciliation: {
    issue_id: string
    status: string
    selected_source: string | null
    approved_value: number
    value_a: number | null
    value_b: number | null
    revision_no: number
  } | null
}

export interface OccupancyMatrixCell {
  care_type: 'intensive' | 'intermediate'
  specialty_code: string
  specialty_name_ar: string
  specialty_name_en: string
  occupancy_pct: number | null
  active_beds: number
  inactive_beds: number
  available_bed_days: number
  treatment_days: number
  total_admissions: number
  total_discharges: number
  deaths: number
  mortality_rate_pct: number | null
  alos_days: number | null
  bed_turnover_rate: number | null
  value_state: string
  anomaly_flag: string | null
  provenance: Record<string, CellProvenanceEntry>
}

export interface OccupancyMatrixRow {
  facility_id: string
  facility_code: string
  name_ar: string
  name_en: string
  cells: Record<string, OccupancyMatrixCell>
}

export interface OccupancyMatrixColumn {
  column_key: string
  care_type: 'intensive' | 'intermediate'
  specialty_code: string
  name_ar: string
  name_en: string
}

export interface CriticalCareFacilityComparison extends CriticalCareMetricsBlock {
  facility_id: string
  facility_code: string
  name_ar: string
  name_en: string
  reference_occupancy_pct: number | null
  reference_admissions: number | null
}

export interface CriticalCareSpecialtyComparison extends CriticalCareMetricsBlock {
  specialty_code: string
  name_ar: string
  name_en: string
}

export interface CriticalCareObservation {
  id: string
  period_key: string
  facility_id: string | null
  facility_code: string | null
  facility_name_ar: string | null
  facility_name_en: string | null
  care_type: string | null
  specialty_code: string | null
  kpi_code: string | null
  category_code: string
  category_label_ar: string
  category_label_en: string
  status_token: 'critical' | 'warning' | 'information' | 'positive'
  observed_value: number | null
  reference_value: number | null
  title_ar: string
  title_en: string
  analyst_interpretation: string
  follow_up_action: string | null
  responsible_party: string | null
  prior_occurrences: number
  review_status: string
  created_at: string
}

export interface CriticalCareSnapshotMeta {
  id: string
  period_key: string
  status: 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'SUPERSEDED'
  open_reconciliation_count?: number
  snapshot_sha256: string
  author_id: string
  reviewer_id: string | null
  approval_comment: string | null
  created_at: string
  approved_at: string | null
}

export interface CriticalCareAnalytics {
  schema_version: string
  data_classification: string
  domain_code: string
  source_mode: 'live_validated' | 'approved_snapshot' | 'draft_snapshot' | 'empty'
  empty_message_ar?: string
  empty_message_en?: string
  snapshot: CriticalCareSnapshotMeta | null
  period_key: string | null
  days_in_month: number | null
  reference_period_key: string | null
  available_periods: { period_key: string; days_in_month: number; period_start: string; period_end: string }[]
  kpi_registry_version: string
  kpi_approval_status: string
  reconciliation: {
    open_count: number
    resolved_count: number
    state_hash: string
    policy: string
  }
  clinical_context_disclaimer_ar: string
  clinical_context_disclaimer_en: string
  summary: CriticalCareMetricsBlock | null
  by_care_type: {
    intensive: CriticalCareMetricsBlock
    intermediate: CriticalCareMetricsBlock
  } | null
  comparison: {
    occupancy_delta_pp: number | null
    mortality_delta_pp: number | null
    alos_delta_days: number | null
    active_beds_delta: number
    admissions_delta: number
    admissions_change_pct: number | null
  } | null
  facility_comparison: CriticalCareFacilityComparison[]
  specialty_comparison: CriticalCareSpecialtyComparison[]
  occupancy_matrix: {
    columns: OccupancyMatrixColumn[]
    rows: OccupancyMatrixRow[]
  }
  historical_trend: {
    period_key: string
    days_in_month: number
    weighted_occupancy_pct: number | null
    intensive_occupancy_pct: number | null
    intermediate_occupancy_pct: number | null
    total_admissions: number
    active_beds: number
    mortality_rate_pct: number | null
  }[]
  anomalies: {
    facility_code: string
    name_ar: string
    name_en: string
    care_type: string
    specialty_name_ar: string
    specialty_name_en: string
    anomaly_flag: string
    occupancy_pct: number | null
    active_beds: number
    inactive_beds: number
  }[]
  observations: CriticalCareObservation[]
  snapshots: CriticalCareSnapshotMeta[]
}

export function getCriticalCareAnalytics(
  params: {
    period_key?: string
    reference_period_key?: string
    facility_id?: string
    care_type?: 'all' | 'intensive' | 'intermediate'
    specialty_code?: string
    snapshot_id?: string
  },
  signal?: AbortSignal,
) {
  const qs = new URLSearchParams()
  if (params.period_key) qs.set('period_key', params.period_key)
  if (params.reference_period_key) qs.set('reference_period_key', params.reference_period_key)
  if (params.facility_id) qs.set('facility_id', params.facility_id)
  if (params.care_type && params.care_type !== 'all') qs.set('care_type', params.care_type)
  if (params.specialty_code) qs.set('specialty_code', params.specialty_code)
  if (params.snapshot_id) qs.set('snapshot_id', params.snapshot_id)
  const query = qs.toString()
  return request<CriticalCareAnalytics>(`/v2/critical-care/analytics${query ? `?${query}` : ''}`, { signal })
}

export function createCriticalCareSnapshot(period_key: string, reference_period_key?: string) {
  return request<CriticalCareSnapshotMeta>('/v2/critical-care/snapshots', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ period_key, reference_period_key: reference_period_key || null }),
  })
}

export function createCriticalCareObservation(body: {
  period_key: string
  category_code: string
  title_ar: string
  title_en: string
  analyst_interpretation: string
  facility_id?: string
  care_type?: 'intensive' | 'intermediate' | 'all'
  specialty_code?: string
  kpi_code?: string
  observed_value?: number
}) {
  return request<CriticalCareObservation>('/v2/critical-care/observations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function criticalCareExportUrl(snapshotId: string, fmt: 'xlsx' | 'pdf' | 'pptx', language: 'ar' | 'en') {
  return `/v2/critical-care/snapshots/${encodeURIComponent(snapshotId)}/export/${fmt}?language=${language}`
}
