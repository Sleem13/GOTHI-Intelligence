import { request } from './api'

const XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

export interface InstitutionalFacility {
  id: string
  facility_code: string
  name_ar: string
  name_en: string
  facility_type: string
  parent_facility_id: string | null
  governorate: string | null
  region: string | null
  status: string
  verification_status: string
  aliases: { source_family: string; raw_alias: string; normalized_alias: string }[]
  domains: string[]
}

export interface ReportingPeriod {
  period_key: string
  year: number
  month: number
  period_start: string
  period_end: string
  days_in_month: number
  fiscal_half: string
  status: string
}

export interface PreflightSheet {
  sheet_name: string
  state: string
  role: string
  max_row: number
  max_col: number
  merged_ranges: number
  resolved_facility_id: string | null
  resolved_reporting_group_id: string | null
  alias_status: string
}

export interface PreflightResult {
  sha256: string
  size_bytes: number
  template_recognition: { family: string; confidence: number; matched_anchors: string[] }
  safety: {
    entry_count: number
    expanded_bytes: number
    sheet_count: number
    visible_sheet_count: number
    hidden_sheet_count: number
    has_formulas: boolean
  }
  warnings: string[]
  unresolved_aliases: string[]
  sheets: PreflightSheet[]
}

export interface RegisteredDocumentItem {
  source_document_id: string
  period_key: string
  template_family: string
  data_classification: string
  logical_key: string
  created_at: string
  source_version_id: string
  version_no: number
  sha256: string
  file_size_bytes: number
  template_confidence: number
  version_status: string
  uploaded_at: string
  batch_id: string | null
  batch_status: string | null
  total_cells_read: number | null
  valid_count: number | null
  warning_count: number | null
  quarantined_count: number | null
}

export interface ImportObservation {
  id: string
  raw_observation_id: string
  period_key: string
  facility_id: string | null
  care_type: string | null
  specialty_code: string | null
  coverage_code: string | null
  metric_key: string
  row_grain: string
  numeric_value: number | null
  value_state: string
  validation_status: 'valid' | 'warning' | 'quarantined'
  quality_codes: string[]
  is_authoritative: boolean
  provenance: {
    source_version_id: string
    sheet_name: string
    row_index: number
    col_index: number
    cell_ref: string
    raw_text: string | null
    formula_text: string | null
    is_subtotal: boolean
  }
}

export interface SourceCellRef {
  source_version_id?: string
  sheet_name?: string
  row_index?: number
  col_index?: number
  cell_ref?: string
  raw_text?: string | null
  formula_text?: string | null
  value_state?: string
}

export interface ReconciliationDecisionItem {
  id: number
  revision_no: number
  actor_id: string
  actor_username: string
  action: string
  selected_source: string | null
  selected_value: number | null
  reason: string
  decided_at: string
}

export interface ReconciliationIssue {
  id: string
  period_key: string
  rule_id: string
  facility_id: string | null
  domain_code: string
  care_type: string | null
  specialty_code: string | null
  coverage_code: string | null
  metric_key: string
  conflict_type: string
  source_a_ref: SourceCellRef
  source_b_ref: SourceCellRef
  value_a: number | null
  value_b: number | null
  abs_diff: number | null
  rel_diff_pct: number | null
  source_priority_policy: string
  policy_recommended_source: string
  status: string
  selected_source: string | null
  approved_value: number | null
  revision_no: number
  created_at: string
  resolved_at: string | null
  decisions?: ReconciliationDecisionItem[]
}

export function listInstitutionalFacilities(signal?: AbortSignal) {
  return request<{ items: InstitutionalFacility[] }>('/v2/facilities', { signal })
}

export function createInstitutionalFacility(input: {
  facility_code: string
  name_ar: string
  name_en: string
  facility_type: string
  verification_status: 'synthetic_fixture' | 'provisional' | 'ratified'
}) {
  return request<InstitutionalFacility>('/v2/facilities', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export function registerFacilityAlias(input: {
  raw_alias: string
  source_family: string
  facility_id: string
}) {
  return request<{ id: string; normalized_alias: string }>('/v2/facility-aliases', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export function listPeriods(signal?: AbortSignal) {
  return request<{ items: ReportingPeriod[] }>('/v2/periods', { signal })
}

export function ensurePeriod(period_key: string) {
  return request<ReportingPeriod>('/v2/periods', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ period_key }),
  })
}

export async function preflightInstitutionalWorkbook(file: File): Promise<PreflightResult> {
  return request<PreflightResult>('/v2/documents/preflight', {
    method: 'POST',
    headers: { 'Content-Type': XLSX_MIME },
    body: await file.arrayBuffer(),
  })
}

export async function registerInstitutionalWorkbook(
  file: File,
  meta: {
    period_key: string
    template_family?: 'master_statistical_workbook' | 'critical_care_analysis'
    data_classification: 'synthetic_demonstration'
    logical_key?: string
  },
) {
  return request<{
    source_document_id: string
    source_version_id: string
    version_no: number
    batch_id: string
    status: string
    valid_count: number
    warning_count: number
    quarantined_count: number
  }>('/v2/documents/register', {
    method: 'POST',
    headers: {
      'Content-Type': XLSX_MIME,
      'X-Gothi-Institutional-Import': JSON.stringify(meta),
    },
    body: await file.arrayBuffer(),
  })
}

export function listRegisteredDocuments(periodKey?: string, signal?: AbortSignal) {
  const qs = periodKey ? `?period_key=${encodeURIComponent(periodKey)}&limit=50` : '?limit=50'
  return request<{ items: RegisteredDocumentItem[]; total: number }>(`/v2/documents${qs}`, { signal })
}

export function listBatchObservations(
  batchId: string,
  opts?: { validation_status?: 'valid' | 'warning' | 'quarantined'; row_grain?: string; limit?: number },
  signal?: AbortSignal,
) {
  const params = new URLSearchParams({ limit: String(opts?.limit ?? 100) })
  if (opts?.validation_status) params.set('validation_status', opts.validation_status)
  if (opts?.row_grain) params.set('row_grain', opts.row_grain)
  return request<{ items: ImportObservation[]; total: number }>(
    `/v2/imports/${encodeURIComponent(batchId)}/observations?${params.toString()}`,
    { signal },
  )
}

export function runReconciliationJob(input: {
  period_key: string
  domain_code: string
  source_a_version_id: string
  source_b_version_id: string
}) {
  return request<{
    rule_id: string
    source_priority_policy: string
    matched_count: number
    conflicts_created: number
  }>('/v2/reconciliation/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export function listReconciliationQueue(periodKey?: string, status?: string, signal?: AbortSignal) {
  const params = new URLSearchParams({ limit: '100' })
  if (periodKey) params.set('period_key', periodKey)
  if (status) params.set('status', status)
  return request<{ items: ReconciliationIssue[]; total: number }>(
    `/v2/reconciliation/issues?${params.toString()}`,
    { signal },
  )
}

export function getReconciliationIssueDetail(issueId: string, signal?: AbortSignal) {
  return request<ReconciliationIssue>(`/v2/reconciliation/issues/${encodeURIComponent(issueId)}`, { signal })
}

export function submitReconciliationDecision(
  issueId: string,
  input: {
    action: 'select_a' | 'select_b' | 'manual_override' | 'clarify' | 'escalate' | 'approve'
    reason: string
    manual_value?: number
  },
) {
  return request<ReconciliationIssue>(`/v2/reconciliation/issues/${encodeURIComponent(issueId)}/decide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export interface SourceProviderStatus {
  provider_id: string
  provider_type: 'local_upload' | 'google_drive'
  mode: string
  connection_status: 'not_configured' | 'connected' | 'mock_connected' | 'access_unavailable' | 'auth_expired'
  live_authenticated: boolean
  read_only: boolean
  scheduled_sync_enabled: boolean
  allowlisted_folder_count: number
  label_ar: string
  label_en: string
  notice_ar: string
  notice_en: string
}

export interface DriveFolderItem {
  folder_id: string
  name_ar: string
  name_en: string
  domain_code: string
  allowlisted: boolean
  read_only: boolean
}

export interface DriveFileItem {
  file_id: string
  folder_id: string
  name: string
  mime_type: string
  source_kind: 'excel_workbook' | 'google_sheet'
  template_hint: string
  period_key: string
  logical_key: string
  modified_time: string
  version_token: string
  size_bytes: number
  checksum_sha256: string
  conversion_note_ar: string | null
  conversion_note_en: string | null
  sync_state: 'new_document' | 'updated_version' | 'previously_imported' | 'awaiting_review' | 'quarantined' | 'approved'
  imported_version_no: number | null
  imported_batch_id: string | null
  imported_sha256: string | null
}

export function listSourceProviders(signal?: AbortSignal) {
  return request<{ items: SourceProviderStatus[] }>('/v2/sources/providers', { signal })
}

export function listDriveFolders(signal?: AbortSignal) {
  return request<{ provider: SourceProviderStatus; items: DriveFolderItem[] }>('/v2/sources/drive/folders', { signal })
}

export function listDriveFiles(opts?: { folder_id?: string; period_key?: string }, signal?: AbortSignal) {
  const params = new URLSearchParams()
  if (opts?.folder_id) params.set('folder_id', opts.folder_id)
  if (opts?.period_key) params.set('period_key', opts.period_key)
  const qs = params.toString()
  return request<{ provider: SourceProviderStatus; items: DriveFileItem[] }>(
    `/v2/sources/drive/files${qs ? `?${qs}` : ''}`,
    { signal },
  )
}

export function previewDriveFile(fileId: string, periodKey?: string) {
  return request<{ provider_id: string; file: DriveFileItem; preview: PreflightResult }>('/v2/sources/drive/preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_id: fileId, period_key: periodKey || null }),
  })
}

export function importDriveFile(fileId: string, periodKey?: string) {
  return request<{
    batch_id: string
    source_document_id: string
    source_version_id: string
    version_no: number
    status: string
    valid_count: number
    warning_count: number
    quarantined_count: number
  }>('/v2/sources/drive/import', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_id: fileId, period_key: periodKey || null }),
  })
}
