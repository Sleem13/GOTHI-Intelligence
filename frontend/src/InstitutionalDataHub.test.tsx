import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LocaleProvider } from './i18n'
import { InstitutionalDataHub } from './InstitutionalDataHub'

const originalFetch = globalThis.fetch

function jsonResp(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('InstitutionalDataHub', () => {
  const fetchMock = vi.fn()

  beforeEach(() => {
    fetchMock.mockReset()
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      if (url.startsWith('/v2/periods') && method === 'GET') {
        return Promise.resolve(jsonResp({
          items: [{ period_key: '2026-10', year: 2026, month: 10, period_start: '2026-10-01', period_end: '2026-10-31', days_in_month: 31, fiscal_half: 'H2', status: 'open' }],
        }))
      }
      if (url.startsWith('/v2/facilities') && method === 'GET') {
        return Promise.resolve(jsonResp({
          items: [{
            id: 'SYN-HOSP-NORTH', facility_code: 'SYN-HOSP-NORTH',
            name_ar: 'مستشفى الشمال التجريبي', name_en: 'Synthetic North',
            facility_type: 'teaching_hospital', parent_facility_id: null,
            governorate: null, region: null, status: 'active', verification_status: 'synthetic_fixture',
            aliases: [{ source_family: 'any', raw_alias: 'الشمال التجريبي', normalized_alias: 'الشمال التجريبي' }],
            domains: ['critical_care'],
          }],
        }))
      }
      if (url.startsWith('/v2/documents') && method === 'GET') {
        return Promise.resolve(jsonResp({
          total: 1,
          items: [{
            source_document_id: 'doc-1', period_key: '2026-10', template_family: 'master_statistical_workbook',
            data_classification: 'synthetic_demonstration', logical_key: '2026-10:master',
            created_at: '2026-12-10T00:00:00Z', source_version_id: 'ver-1', version_no: 1,
            sha256: 'a'.repeat(64), file_size_bytes: 12000, template_confidence: 0.95,
            version_status: 'extracted', uploaded_at: '2026-12-10T00:00:00Z',
            batch_id: 'batch-1', batch_status: 'quarantined', total_cells_read: 40,
            valid_count: 35, warning_count: 3, quarantined_count: 2,
          }],
        }))
      }
      if (url.startsWith('/v2/imports/batch-1/observations')) {
        return Promise.resolve(jsonResp({
          total: 1,
          items: [{
            id: 'obs-1', raw_observation_id: 'raw-1', period_key: '2026-10', facility_id: 'SYN-HOSP-NORTH',
            care_type: 'intensive', specialty_code: 'ICU_GENERAL', coverage_code: null,
            metric_key: 'treatment_days_total', row_grain: 'specialty_detail', numeric_value: 248,
            value_state: 'observed', validation_status: 'valid', quality_codes: [], is_authoritative: true,
            provenance: {
              source_version_id: 'ver-1', sheet_name: 'الشمال التجريبي', row_index: 466, col_index: 45,
              cell_ref: 'AS466', raw_text: '248', formula_text: '=SUM(AO466:AR466)', is_subtotal: false,
            },
          }],
        }))
      }
      if (url === '/v2/reconciliation/issues/iss-1' && method === 'GET') {
        return Promise.resolve(jsonResp({
          id: 'iss-1', period_key: '2026-10', rule_id: 'REC-CC-01', facility_id: 'SYN-HOSP-NORTH',
          domain_code: 'critical_care', care_type: 'intensive', specialty_code: 'ICU_GENERAL',
          coverage_code: null, metric_key: 'treatment_days_total', conflict_type: 'value_conflict',
          source_a_ref: { sheet_name: 'الشمال التجريبي', cell_ref: 'AS466' },
          source_b_ref: { sheet_name: 'قاعدة البيانات', cell_ref: 'P2' },
          value_a: 248, value_b: 240, abs_diff: -8, rel_diff_pct: -3.23,
          source_priority_policy: 'master_authoritative_critical_care', policy_recommended_source: 'source_a',
          status: 'PROPOSED_BY_POLICY', selected_source: null, approved_value: null,
          revision_no: 1, created_at: '2026-12-10T00:00:00Z', resolved_at: null,
          decisions: [{ id: 1, revision_no: 1, actor_id: 'u1', actor_username: 'admin', action: 'propose', selected_source: 'source_a', selected_value: 248, reason: 'REC-CC-01', decided_at: '2026-12-10T00:00:00Z' }],
        }))
      }
      if (url === '/v2/reconciliation/issues/iss-1/decide' && method === 'POST') {
        return Promise.resolve(jsonResp({
          id: 'iss-1', period_key: '2026-10', rule_id: 'REC-CC-01', facility_id: 'SYN-HOSP-NORTH',
          domain_code: 'critical_care', care_type: 'intensive', specialty_code: 'ICU_GENERAL',
          coverage_code: null, metric_key: 'treatment_days_total', conflict_type: 'value_conflict',
          source_a_ref: { sheet_name: 'الشمال التجريبي', cell_ref: 'AS466' },
          source_b_ref: { sheet_name: 'قاعدة البيانات', cell_ref: 'P2' },
          value_a: 248, value_b: 240, abs_diff: -8, rel_diff_pct: -3.23,
          source_priority_policy: 'master_authoritative_critical_care', policy_recommended_source: 'source_a',
          status: 'RESOLVED', selected_source: 'source_a', approved_value: 248,
          revision_no: 2, created_at: '2026-12-10T00:00:00Z', resolved_at: '2026-12-10T00:01:00Z',
          decisions: [
            { id: 1, revision_no: 1, actor_id: 'u1', actor_username: 'admin', action: 'propose', selected_source: 'source_a', selected_value: 248, reason: 'REC-CC-01', decided_at: '2026-12-10T00:00:00Z' },
            { id: 2, revision_no: 2, actor_id: 'u1', actor_username: 'admin', action: 'approve', selected_source: 'source_a', selected_value: 248, reason: 'Confirmed per Master', decided_at: '2026-12-10T00:01:00Z' },
          ],
        }))
      }
      if (url.startsWith('/v2/reconciliation/issues') && method === 'GET') {
        return Promise.resolve(jsonResp({
          total: 1,
          items: [{
            id: 'iss-1', period_key: '2026-10', rule_id: 'REC-CC-01', facility_id: 'SYN-HOSP-NORTH',
            domain_code: 'critical_care', care_type: 'intensive', specialty_code: 'ICU_GENERAL',
            coverage_code: null, metric_key: 'treatment_days_total', conflict_type: 'value_conflict',
            source_a_ref: { sheet_name: 'الشمال التجريبي', cell_ref: 'AS466' },
            source_b_ref: { sheet_name: 'قاعدة البيانات', cell_ref: 'P2' },
            value_a: 248, value_b: 240, abs_diff: -8, rel_diff_pct: -3.23,
            source_priority_policy: 'master_authoritative_critical_care', policy_recommended_source: 'source_a',
            status: 'PROPOSED_BY_POLICY', selected_source: null, approved_value: null,
            revision_no: 1, created_at: '2026-12-10T00:00:00Z', resolved_at: null,
          }],
        }))
      }
      if (url.startsWith('/v2/sources/providers')) {
        return Promise.resolve(jsonResp({
          items: [
            {
              provider_id: 'google_drive_mock', provider_type: 'google_drive', mode: 'mock_synthetic',
              connection_status: 'mock_connected', live_authenticated: false, read_only: true,
              scheduled_sync_enabled: false, allowlisted_folder_count: 5,
              label_ar: 'Google Drive (محاكاة اصطناعية)', label_en: 'Google Drive (Synthetic Mock)',
              notice_ar: 'عينات اصطناعية فقط بدون اتصال حي.', notice_en: 'Synthetic fixtures only.',
            },
            {
              provider_id: 'google_drive_live', provider_type: 'google_drive', mode: 'live_api_v3',
              connection_status: 'not_configured', live_authenticated: false, read_only: true,
              scheduled_sync_enabled: false, allowlisted_folder_count: 0,
              label_ar: 'Google Drive المؤسسي (API v3)', label_en: 'Institutional Google Drive (API v3)',
              notice_ar: 'غير مهيأ حالياً.', notice_en: 'Not configured.',
            },
          ],
        }))
      }
      if (url.startsWith('/v2/sources/drive/folders')) {
        return Promise.resolve(jsonResp({
          items: [{ folder_id: 'syn-folder-master', name_ar: 'الإحصاء الشهري للوحدات', name_en: 'Monthly Unit Statistics', domain_code: 'critical_care', allowlisted: true, read_only: true }],
        }))
      }
      if (url.startsWith('/v2/sources/drive/files')) {
        return Promise.resolve(jsonResp({
          items: [{
            file_id: 'syn-gdrive-master-2026-10-v1', folder_id: 'syn-folder-master',
            name: 'SYNTHETIC_Master_Stats_2026_10_v1.xlsx',
            mime_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            source_kind: 'excel_workbook', template_hint: 'DOC-01', period_key: '2026-10',
            logical_key: '2026-10:gdrive:master', modified_time: '2026-10-31T09:15:00Z',
            version_token: 'rev-1', size_bytes: 12000, checksum_sha256: 'b'.repeat(64),
            conversion_note_ar: null, conversion_note_en: null, sync_state: 'new_document',
            imported_version_no: null, imported_batch_id: null, imported_sha256: null,
          }],
        }))
      }
      if (url === '/v2/sources/drive/preview' && method === 'POST') {
        return Promise.resolve(jsonResp({
          provider_id: 'google_drive_mock',
          file: { file_id: 'syn-gdrive-master-2026-10-v1', name: 'SYNTHETIC_Master_Stats_2026_10_v1.xlsx' },
          preview: {
            sha256: 'b'.repeat(64), size_bytes: 12000,
            template_recognition: { family: 'master_statistical_workbook', confidence: 0.96, matched_signals: [] },
            safety: { visible_sheet_count: 3, hidden_sheet_count: 0, sheet_count: 3, has_formulas: false },
            warnings: [], unresolved_aliases: [], sheets: [],
          },
        }))
      }
      return Promise.resolve(jsonResp({ items: [] }))
    })
    globalThis.fetch = fetchMock as typeof fetch
  })

  afterEach(() => {
    globalThis.fetch = originalFetch
  })

  it('renders intake, inspects cell provenance, and records a REC-CC-01 reconciliation decision', async () => {
    render(
      <LocaleProvider>
        <InstitutionalDataHub role="admin" />
      </LocaleProvider>,
    )

    expect(await screen.findByText('2026-10:master')).toBeInTheDocument()

    // Switch to Validation & Cell Provenance tab
    fireEvent.click(screen.getByRole('tab', { name: /التحقق والعزل وتتبع الخلايا/i }))
    expect((await screen.findAllByText(/AS466/)).length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText(/=SUM\(AO466:AR466\)/)).toBeInTheDocument()

    // Switch to Reconciliation Queue tab and submit a decision
    fireEvent.click(screen.getByRole('tab', { name: /طابور المطابقة/i }))
    const inspectBtn = await screen.findByRole('button', { name: /فحص واتخاذ قرار/i })
    fireEvent.click(inspectBtn)

    const reasonInput = await screen.findByPlaceholderText(/وثّق سبب اختيار القيمة/i)
    fireEvent.change(reasonInput, { target: { value: 'Confirmed per Master' } })
    fireEvent.click(screen.getByRole('button', { name: /تسجيل القرار/i }))

    await waitFor(() => {
      expect(screen.getByText(/Confirmed per Master/)).toBeInTheDocument()
    })
  })

  it('supports switching to Google Drive source browser, honest unconfigured live status, and template preview', async () => {
    render(
      <LocaleProvider>
        <InstitutionalDataHub role="admin" />
      </LocaleProvider>,
    )

    fireEvent.click(await screen.findByRole('tab', { name: 'استيراد من Google Drive' }))
    expect(await screen.findByText('SYNTHETIC_Master_Stats_2026_10_v1.xlsx')).toBeInTheDocument()
    expect(screen.getByText('غير مهيأ')).toBeInTheDocument()
    expect(screen.getByText('مستند جديد')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'معاينة القالب' }))
    expect(await screen.findByText(/master_statistical_workbook/)).toBeInTheDocument()
  })
})
