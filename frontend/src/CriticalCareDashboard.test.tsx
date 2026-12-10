import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CriticalCareDashboard } from './CriticalCareDashboard'
import type { CriticalCareAnalytics, CriticalCareMetricsBlock } from './criticalCareApi'
import { LocaleProvider } from './i18n'

const EMPTY_COV = { FREE: 0, STATE_EXPENSE: 0, INSURANCE: 0, CASH: 0 }
const EMPTY_SHARE = { FREE: null, STATE_EXPENSE: null, INSURANCE: null, CASH: null }

function block(overrides: Partial<CriticalCareMetricsBlock>): CriticalCareMetricsBlock {
  return {
    active_beds: 0,
    inactive_beds: 0,
    available_bed_days: 0,
    admissions_by_coverage: EMPTY_COV,
    total_admissions: 0,
    coverage_share_pct: EMPTY_SHARE,
    discharges_alive: 0,
    deaths: 0,
    total_discharges: 0,
    treatment_days: 0,
    weighted_occupancy_pct: null,
    mortality_rate_pct: null,
    alos_days: null,
    bed_turnover_rate: null,
    value_state: 'observed',
    anomaly_flag: null,
    flag_over_100: false,
    ...overrides,
  }
}

const GOLDEN_ANALYTICS: CriticalCareAnalytics = {
  schema_version: 'v6',
  data_classification: 'SYNTHETIC',
  domain_code: 'critical_care',
  source_mode: 'approved_snapshot',
  period_key: '2026-10',
  reference_period_key: '2026-09',
  days_in_month: 31,
  kpi_registry_version: '1.0',
  kpi_approval_status: 'provisional',
  clinical_context_disclaimer_ar:
    'ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة الحالات والمزيج المرضي ومراجعة طبية متخصصة.',
  clinical_context_disclaimer_en:
    'Clinical context guardrail: Critical care mortality counts and rates are descriptive operational indicators requiring case-mix and clinical review.',
  available_periods: [
    { period_key: '2026-10', period_start: '2026-10-01', period_end: '2026-10-31', days_in_month: 31 },
    { period_key: '2026-09', period_start: '2026-09-01', period_end: '2026-09-30', days_in_month: 30 },
  ],
  reconciliation: {
    open_count: 0,
    resolved_count: 1,
    state_hash: 'deadbeef01234567',
    policy: 'DOC-01_MASTER_AUTHORITATIVE_CC',
  },
  snapshot: {
    id: 'snap-2026-10-golden',
    period_key: '2026-10',
    status: 'APPROVED',
    snapshot_sha256: 'abc12345def67890fedcba9876543210',
    author_id: 'analyst-1',
    reviewer_id: 'reviewer-1',
    approval_comment: 'Approved synthetic test snapshot',
    created_at: '2026-10-31T10:00:00Z',
    approved_at: '2026-10-31T12:00:00Z',
    open_reconciliation_count: 0,
  },
  snapshots: [],
  summary: block({
    active_beds: 32,
    inactive_beds: 7,
    available_bed_days: 992,
    admissions_by_coverage: { FREE: 32, STATE_EXPENSE: 62, INSURANCE: 14, CASH: 4 },
    coverage_share_pct: { FREE: 28.57, STATE_EXPENSE: 55.36, INSURANCE: 12.5, CASH: 3.57 },
    total_admissions: 112,
    discharges_alive: 96,
    deaths: 9,
    total_discharges: 105,
    treatment_days: 754,
    weighted_occupancy_pct: 76.01,
    mortality_rate_pct: 8.57,
    alos_days: 7.18,
    bed_turnover_rate: 3.28,
  }),
  by_care_type: {
    intensive: block({
      active_beds: 24,
      inactive_beds: 2,
      available_bed_days: 744,
      admissions_by_coverage: { FREE: 26, STATE_EXPENSE: 51, INSURANCE: 11, CASH: 4 },
      coverage_share_pct: { FREE: 28.26, STATE_EXPENSE: 55.43, INSURANCE: 11.96, CASH: 4.35 },
      total_admissions: 92,
      discharges_alive: 78,
      deaths: 7,
      total_discharges: 85,
      treatment_days: 568,
      weighted_occupancy_pct: 76.34,
      mortality_rate_pct: 8.24,
      alos_days: 6.68,
      bed_turnover_rate: 3.54,
    }),
    intermediate: block({
      active_beds: 8,
      inactive_beds: 5,
      available_bed_days: 248,
      admissions_by_coverage: { FREE: 6, STATE_EXPENSE: 11, INSURANCE: 3, CASH: 0 },
      coverage_share_pct: { FREE: 30, STATE_EXPENSE: 55, INSURANCE: 15, CASH: 0 },
      total_admissions: 20,
      discharges_alive: 18,
      deaths: 2,
      total_discharges: 20,
      treatment_days: 186,
      weighted_occupancy_pct: 75,
      mortality_rate_pct: 10,
      alos_days: 9.3,
      bed_turnover_rate: 2.5,
    }),
  },
  comparison: {
    occupancy_delta_pp: 1.5,
    mortality_delta_pp: -0.4,
    alos_delta_days: 0.2,
    admissions_delta: 6,
    admissions_change_pct: 5.5,
    active_beds_delta: 0,
  },
  facility_comparison: [
    {
      ...block({
        active_beds: 22,
        inactive_beds: 2,
        available_bed_days: 682,
        total_admissions: 67,
        discharges_alive: 60,
        deaths: 5,
        total_discharges: 65,
        treatment_days: 474,
        weighted_occupancy_pct: 69.5,
        mortality_rate_pct: 7.69,
        alos_days: 7.29,
        bed_turnover_rate: 2.95,
      }),
      facility_id: 'f1',
      facility_code: 'SYN-FAC-01',
      name_ar: 'مستشفى النموذج التعليمي الأول',
      name_en: 'Synthetic Teaching Hospital Alpha',
      reference_occupancy_pct: 68.1,
      reference_admissions: 64,
    },
    {
      ...block({
        active_beds: 10,
        inactive_beds: 5,
        available_bed_days: 310,
        total_admissions: 45,
        discharges_alive: 36,
        deaths: 4,
        total_discharges: 40,
        treatment_days: 280,
        weighted_occupancy_pct: 90.32,
        mortality_rate_pct: 10,
        alos_days: 7,
        bed_turnover_rate: 4,
      }),
      facility_id: 'f2',
      facility_code: 'SYN-FAC-02',
      name_ar: 'معهد النموذج التخصصي للقلب',
      name_en: 'Synthetic Specialized Heart Institute',
      reference_occupancy_pct: 86.2,
      reference_admissions: 42,
    },
  ],
  specialty_comparison: [
    {
      ...block({
        active_beds: 6,
        inactive_beds: 0,
        available_bed_days: 186,
        total_admissions: 31,
        deaths: 3,
        total_discharges: 28,
        treatment_days: 192,
        weighted_occupancy_pct: 103.23,
        mortality_rate_pct: 10.71,
        alos_days: 6.86,
        anomaly_flag: 'occupancy_exceeds_100_pct',
        flag_over_100: true,
      }),
      specialty_code: 'ICU_CARDIAC_CATH',
      name_ar: 'رعاية قسطرة القلب',
      name_en: 'Cardiac Cath ICU',
    },
  ],
  occupancy_matrix: {
    columns: [
      {
        column_key: 'intensive:ICU_CARDIAC_CATH',
        specialty_code: 'ICU_CARDIAC_CATH',
        care_type: 'intensive',
        name_ar: 'رعاية قسطرة القلب',
        name_en: 'Cardiac Cath ICU',
      },
      {
        column_key: 'intermediate:IMCU_CARDIOLOGY',
        specialty_code: 'IMCU_CARDIOLOGY',
        care_type: 'intermediate',
        name_ar: 'رعاية قلب متوسطة',
        name_en: 'Cardiology Intermediate Care',
      },
      {
        column_key: 'intensive:ICU_BURNS',
        specialty_code: 'ICU_BURNS',
        care_type: 'intensive',
        name_ar: 'رعاية الحروق',
        name_en: 'Burns ICU',
      },
    ],
    rows: [
      {
        facility_id: 'f2',
        facility_code: 'SYN-FAC-02',
        name_ar: 'معهد النموذج التخصصي للقلب',
        name_en: 'Synthetic Specialized Heart Institute',
        cells: {
          'intensive:ICU_CARDIAC_CATH': {
            care_type: 'intensive',
            specialty_code: 'ICU_CARDIAC_CATH',
            specialty_name_ar: 'رعاية قسطرة القلب',
            specialty_name_en: 'Cardiac Cath ICU',
            active_beds: 6,
            inactive_beds: 0,
            available_bed_days: 186,
            treatment_days: 192,
            total_admissions: 31,
            deaths: 3,
            total_discharges: 28,
            occupancy_pct: 103.23,
            mortality_rate_pct: 10.71,
            alos_days: 6.86,
            bed_turnover_rate: 4.67,
            anomaly_flag: 'occupancy_exceeds_100_pct',
            value_state: 'observed',
            provenance: {
              treatment_days: {
                source_version_id: 'sv-1',
                template_family: 'DOC-01',
                sheet_name: 'معهد القلب',
                cell_ref: 'Q14',
                row_index: 14,
                col_index: 17,
                raw_text: '192',
                formula_text: null,
                value_state: 'observed',
                numeric_value: 192,
                reconciliation: {
                  issue_id: 'rec-1',
                  status: 'RESOLVED',
                  selected_source: 'DOC-01',
                  approved_value: 192,
                  value_a: 192,
                  value_b: 190,
                  revision_no: 1,
                },
              },
            },
          },
          'intermediate:IMCU_CARDIOLOGY': {
            care_type: 'intermediate',
            specialty_code: 'IMCU_CARDIOLOGY',
            specialty_name_ar: 'رعاية قلب متوسطة',
            specialty_name_en: 'Cardiology Intermediate Care',
            active_beds: 0,
            inactive_beds: 5,
            available_bed_days: 0,
            treatment_days: 0,
            total_admissions: 0,
            deaths: 0,
            total_discharges: 0,
            occupancy_pct: null,
            mortality_rate_pct: null,
            alos_days: null,
            bed_turnover_rate: null,
            anomaly_flag: null,
            value_state: 'inactive_capacity',
            provenance: {},
          },
          'intensive:ICU_BURNS': {
            care_type: 'intensive',
            specialty_code: 'ICU_BURNS',
            specialty_name_ar: 'رعاية الحروق',
            specialty_name_en: 'Burns ICU',
            active_beds: 2,
            inactive_beds: 0,
            available_bed_days: 62,
            treatment_days: 0,
            total_admissions: 0,
            deaths: 0,
            total_discharges: 0,
            occupancy_pct: 0,
            mortality_rate_pct: null,
            alos_days: null,
            bed_turnover_rate: 0,
            anomaly_flag: null,
            value_state: 'reported_zero',
            provenance: {},
          },
        },
      },
    ],
  },
  historical_trend: [
    {
      period_key: '2026-09',
      days_in_month: 30,
      weighted_occupancy_pct: 74.48,
      intensive_occupancy_pct: 75.1,
      intermediate_occupancy_pct: 72.5,
      mortality_rate_pct: 9,
      total_admissions: 106,
      active_beds: 32,
    },
    {
      period_key: '2026-10',
      days_in_month: 31,
      weighted_occupancy_pct: 76.01,
      intensive_occupancy_pct: 76.34,
      intermediate_occupancy_pct: 75,
      mortality_rate_pct: 8.57,
      total_admissions: 112,
      active_beds: 32,
    },
  ],
  anomalies: [
    {
      facility_code: 'SYN-FAC-02',
      name_ar: 'معهد النموذج التخصصي للقلب',
      name_en: 'Synthetic Specialized Heart Institute',
      care_type: 'intensive',
      specialty_name_ar: 'رعاية قسطرة القلب',
      specialty_name_en: 'Cardiac Cath ICU',
      anomaly_flag: 'occupancy_exceeds_100_pct',
      occupancy_pct: 103.23,
      active_beds: 6,
      inactive_beds: 0,
    },
  ],
  observations: [
    {
      id: 'obs-card-1',
      period_key: '2026-10',
      facility_id: 'f2',
      facility_code: 'SYN-FAC-02',
      facility_name_ar: 'معهد النموذج التخصصي للقلب',
      facility_name_en: 'Synthetic Specialized Heart Institute',
      care_type: 'intensive',
      specialty_code: 'ICU_CARDIAC_CATH',
      category_code: 'important_urgent_observation',
      category_label_ar: 'الملاحظات الهامة والعاجلة',
      category_label_en: 'Important & Urgent Observations',
      status_token: 'critical',
      kpi_code: 'CC_OCCUPANCY_PCT',
      observed_value: 103.23,
      reference_value: 100,
      title_ar: 'تجاوز الإشغال ١٠٠٪ في رعاية قسطرة القلب',
      title_en: 'Occupancy exceeded 100% in Cardiac Cath ICU',
      analyst_interpretation: 'يستلزم مراجعة توثيق أيام العلاج مقارنة بالأسرة المفعلة.',
      follow_up_action: 'مراجعة سجل الأيام العلاجية بالمستشفى',
      responsible_party: 'المكتب الفني',
      prior_occurrences: 0,
      review_status: 'APPROVED',
      created_at: '2026-10-31T10:30:00Z',
    },
  ],
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

describe('CriticalCareDashboard (Phase C1)', () => {
  it('renders deterministic KPIs, heatmap edge cases, cell-level provenance modal, and official terminology', async () => {
    HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
      this.setAttribute('open', '')
    })
    HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
      this.removeAttribute('open')
    })

    const fetchMock = vi.fn<(input: RequestInfo | URL) => Promise<Response>>(async () =>
      Response.json(GOLDEN_ANALYTICS),
    )
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    render(
      <LocaleProvider>
        <CriticalCareDashboard role="analyst" onNavigate={vi.fn()} />
      </LocaleProvider>,
    )

    expect(await screen.findByText('ضابط سياق إكلينيكي', { exact: false })).toBeVisible()
    expect(screen.getByText('مصفوفة الإشغال (المنشأة × التخصص)')).toBeVisible()
    expect(screen.getByText('يتجاوز ١٠٠٪')).toBeVisible()
    expect(screen.getByText('غير مفعل (٥)')).toBeVisible()

    // Official 4-category terminology — zero deprecated terms
    expect(screen.getByText('الملاحظات الهامة والعاجلة')).toBeVisible()
    expect(document.body.textContent).not.toContain('السلبيات')
    expect(document.body.textContent).not.toContain('Negative Findings')

    // Click the >100% heatmap cell to inspect Cell-Level Provenance Modal
    const cellBtn = screen.getByRole('button', { name: /SYN-FAC-02.*Cardiac Cath ICU/ })
    await user.click(cellBtn)
    expect(await screen.findByText('إحداثيات خلايا المصدر والمطابقة REC-CC-01')).toBeVisible()
    expect(screen.getByText('Q14')).toBeVisible()
    expect(screen.getByText(/RESOLVED \(DOC-01\)/)).toBeVisible()

    await user.click(screen.getByRole('button', { name: 'إغلاق' }))

    // Interactive facility cross-filter triggers refetched query with facility_id
    await user.selectOptions(screen.getByLabelText('المنشأة (تصفية تفاعلية)'), 'f2')
    await waitFor(() => {
      const urls = fetchMock.mock.calls.map(c => String(c[0]))
      expect(urls.some(u => u.includes('facility_id=f2'))).toBe(true)
    })
  })
})
