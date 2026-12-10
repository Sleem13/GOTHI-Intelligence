import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError } from './api'
import type { Role } from './governanceApi'
import {
  createCriticalCareObservation,
  createCriticalCareSnapshot,
  criticalCareExportUrl,
  getCriticalCareAnalytics,
} from './criticalCareApi'
import type {
  CriticalCareAnalytics,
  OccupancyMatrixCell,
  OccupancyMatrixRow,
} from './criticalCareApi'
import { useLocale } from './i18n'
import {
  CapacityDonutSummary,
  ClinicalContextBanner,
  DataStatusStrip,
  DomainUnavailablePanel,
  ExecutiveKpiCard,
  GroupedComparisonChart,
  HorizontalComparisonBars,
  SectionHeader,
} from './InstitutionalPrimitives'
import type { PrimarySection } from './ExecutiveOverview'
import { INSTITUTIONAL_IDENTITY, OBSERVATION_CATEGORIES } from './terminology'
import { Failure, Icon, Status, Table } from './ui'

interface SelectedCellInfo {
  row: OccupancyMatrixRow
  cell: OccupancyMatrixCell
}

function ProvenanceModal({
  selected,
  onClose,
}: {
  selected: SelectedCellInfo
  onClose: () => void
}) {
  const { locale, t, num, pct } = useLocale()
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const el = dialogRef.current
    if (el && !el.open) el.showModal()
    return () => {
      if (el?.open) el.close()
    }
  }, [])

  const { row, cell } = selected
  const entries = Object.entries(cell.provenance)
  const formatTemplateFamily = (tf: string) => {
    if (tf === 'master_statistical_workbook' || tf === 'DOC-01') {
      return t('الإحصاء الأم (DOC-01)', 'Master Statistical Workbook (DOC-01)')
    }
    if (tf === 'critical_care_analysis' || tf === 'DOC-05') {
      return t('تحليل الرعايات (DOC-05)', 'Critical Care Analysis (DOC-05)')
    }
    return tf
  }

  return (
    <dialog
      ref={dialogRef}
      className="cc-provenance-dialog"
      aria-label={t('مرجع خلية الرعايات والأدلة', 'Critical Care Cell Provenance')}
      onCancel={onClose}
    >
      <header className="cc-dialog-head">
        <div>
          <span className="inst-eyebrow">{t('تتبع الخلية والأدلة', 'Cell-Level Provenance')}</span>
          <h2>
            {locale === 'en' ? row.name_en : row.name_ar} ·{' '}
            {locale === 'en' ? cell.specialty_name_en : cell.specialty_name_ar}
          </h2>
          <p className="muted">
            <bdi>{row.facility_code}</bdi> ·{' '}
            {cell.care_type === 'intensive' ? t('العناية المركزة', 'Intensive Care') : t('الرعاية المتوسطة', 'Intermediate Care')}
          </p>
        </div>
        <button type="button" className="button secondary" onClick={onClose}>
          {t('إغلاق', 'Close')}
        </button>
      </header>

      <div className="cc-dialog-body">
        <dl className="cc-prov-metrics">
          <div>
            <dt>{t('نسبة الإشغال المرجّح', 'Weighted Occupancy')}</dt>
            <dd>{pct(cell.occupancy_pct)}</dd>
          </div>
          <div>
            <dt>{t('البسط (أيام العلاج)', 'Numerator (Treatment Days)')}</dt>
            <dd>{num(cell.treatment_days)}</dd>
          </div>
          <div>
            <dt>{t('المقام (أيام الأسرة المتاحة)', 'Denominator (Available Bed-Days)')}</dt>
            <dd>{num(cell.available_bed_days)}</dd>
          </div>
          <div>
            <dt>{t('الأسرة المفعلة / غير المفعلة', 'Active / Inactive Beds')}</dt>
            <dd>
              {num(cell.active_beds)} / {num(cell.inactive_beds)}
            </dd>
          </div>
          <div>
            <dt>{t('نسبة الوفيات (بسياق إكلينيكي)', 'Mortality Rate (Clinical Context)')}</dt>
            <dd>
              {pct(cell.mortality_rate_pct)} ({num(cell.deaths)} / {num(cell.total_discharges)})
            </dd>
          </div>
          <div>
            <dt>{t('متوسط الإقامة / الدوران', 'ALOS / Bed Turnover')}</dt>
            <dd>
              {cell.alos_days === null ? '—' : num(cell.alos_days)} /{' '}
              {cell.bed_turnover_rate === null ? '—' : num(cell.bed_turnover_rate)}
            </dd>
          </div>
        </dl>

        {cell.anomaly_flag && (
          <div className="inst-guardrail" role="note">
            <Icon name="warning" />
            <span>
              {t(
                'تنبيه تدقيق: تجاوزت نسبة الإشغال المحسوبة ١٠٠٪ وتم الإبقاء على القيمة الدقيقة دون تقريبها لمراجعة المستشفى والمكتب الفني.',
                'Audit flag: Computed occupancy exceeds 100%; exact value is preserved without capping for Technical Office and facility review.',
              )}
            </span>
          </div>
        )}

        <h3>{t('إحداثيات خلايا المصدر والمطابقة REC-CC-01', 'Source Workbook Cell Coordinates & REC-CC-01 Lineage')}</h3>
        {entries.length === 0 ? (
          <p className="muted">{t('لا تتوفر إحداثيات خلايا إضافية لهذه القيمة.', 'No granular cell coordinates attached.')}</p>
        ) : (
          <Table
            label={t('إحداثيات خلايا المصدر', 'Source cell coordinates')}
            headers={
              locale === 'en'
                ? ['Metric', 'Workbook Family', 'Sheet', 'Cell', 'Raw Value', 'REC-CC-01']
                : ['المؤشر', 'قالب المصدر', 'الورقة', 'الخلية', 'القيمة الأصلية', 'حالة المطابقة']
            }
          >
            {entries.map(([mKey, p]) => (
              <tr key={mKey}>
                <td><bdi>{mKey}</bdi></td>
                <td>{formatTemplateFamily(p.template_family)}</td>
                <td>{p.sheet_name}</td>
                <td><bdi>{p.cell_ref}</bdi></td>
                <td><bdi>{p.raw_text ?? String(p.numeric_value ?? '—')}</bdi></td>
                <td>
                  {p.reconciliation
                    ? `${p.reconciliation.status} (${p.reconciliation.selected_source === 'source_a' ? 'DOC-01' : (p.reconciliation.selected_source ?? 'manual')})`
                    : t('مصدر مرجعي مباشر', 'Direct authoritative')}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </div>
    </dialog>
  )
}

export function CriticalCareDashboard({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection, subTab?: string) => void
}) {
  const { locale, t, num, pct } = useLocale()
  const isStaff = role !== 'executive'

  const [periodKey, setPeriodKey] = useState('')
  const [referencePeriodKey, setReferencePeriodKey] = useState('')
  const [facilityId, setFacilityId] = useState('')
  const [careType, setCareType] = useState<'all' | 'intensive' | 'intermediate'>('all')
  const [specialtyCode, setSpecialtyCode] = useState('')
  const [snapshotId, setSnapshotId] = useState('')
  const [refreshTick, setRefreshTick] = useState(0)

  const [data, setData] = useState<CriticalCareAnalytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string>()
  const [selectedCell, setSelectedCell] = useState<SelectedCellInfo | null>(null)
  const [showTrendTable, setShowTrendTable] = useState(false)

  // Staff actions: seal snapshot & author draft observation
  const [sealing, setSealing] = useState(false)
  const [actionMsg, setActionMsg] = useState<string>()
  const [actionErr, setActionErr] = useState<string>()
  const [obsFormOpen, setObsFormOpen] = useState(false)
  const [obsCategory, setObsCategory] = useState('important_urgent_observation')
  const [obsTitleAr, setObsTitleAr] = useState('')
  const [obsTitleEn, setObsTitleEn] = useState('')
  const [obsInterpretation, setObsInterpretation] = useState('')

  const reload = useCallback(() => setRefreshTick(x => x + 1), [])

  useEffect(() => {
    const controller = new AbortController()
    Promise.resolve().then(() => {
      if (!controller.signal.aborted) {
        setLoading(true)
        setError(undefined)
      }
    })
    getCriticalCareAnalytics(
      {
        period_key: periodKey || undefined,
        reference_period_key: referencePeriodKey || undefined,
        facility_id: facilityId || undefined,
        care_type: careType,
        specialty_code: specialtyCode || undefined,
        snapshot_id: snapshotId || undefined,
      },
      controller.signal,
    )
      .then(res => {
        if (!controller.signal.aborted) {
          setData(res)
          setLoading(false)
        }
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setError(explainError(err))
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [periodKey, referencePeriodKey, facilityId, careType, specialtyCode, snapshotId, refreshTick])

  async function handleSealSnapshot() {
    if (!data?.period_key) return
    setSealing(true)
    setActionErr(undefined)
    setActionMsg(undefined)
    try {
      const created = await createCriticalCareSnapshot(data.period_key, data.reference_period_key ?? undefined)
      setSnapshotId(created.id)
      setActionMsg(
        t(
          `تم تجميد لقطة الرعايات بنجاح (${created.id.slice(0, 8)}) — جاهزة للمراجعة والتصدير.`,
          `Critical Care snapshot sealed (${created.id.slice(0, 8)}) — ready for review and export.`,
        ),
      )
      reload()
    } catch (err) {
      setActionErr(explainError(err))
    } finally {
      setSealing(false)
    }
  }

  async function handleAddObservation(e: FormEvent) {
    e.preventDefault()
    if (!data?.period_key) return
    setActionErr(undefined)
    setActionMsg(undefined)
    try {
      await createCriticalCareObservation({
        period_key: data.period_key,
        category_code: obsCategory,
        title_ar: obsTitleAr,
        title_en: obsTitleEn || obsTitleAr,
        analyst_interpretation: obsInterpretation,
        facility_id: facilityId || undefined,
        care_type: careType,
        specialty_code: specialtyCode || undefined,
      })
      setObsTitleAr('')
      setObsTitleEn('')
      setObsInterpretation('')
      setObsFormOpen(false)
      setActionMsg(t('تم حفظ الملاحظة كمسودة للمراجعة.', 'Observation saved as draft for review.'))
      reload()
    } catch (err) {
      setActionErr(explainError(err))
    }
  }

  const summary = data?.summary ?? null
  const byCare = data?.by_care_type ?? null
  const activeSnapshot = data?.snapshot ?? data?.snapshots?.[0] ?? null
  const activePeriodLabel = data?.period_key
    ? `${data.period_key} (${num(data.days_in_month ?? 30)} ${t('يوماً', 'days')})`
    : t('لا توجد فترة نشطة', 'No active period')

  const fmtDeltaPp = (v: number | null | undefined) => {
    if (v === null || v === undefined) return undefined
    const sign = v > 0 ? '+' : ''
    return `${sign}${num(v)} ${t('ن.م مقارنة بالمرجع', 'pp vs ref')}`
  }

  const heatmapTone = (cell: OccupancyMatrixCell | undefined) => {
    if (!cell) return 'na'
    if (cell.anomaly_flag === 'occupancy_exceeds_100_pct') return 'over'
    if (cell.value_state === 'inactive_capacity') return 'inactive'
    if (cell.occupancy_pct === null) return 'null'
    if (cell.occupancy_pct >= 80) return 'high'
    if (cell.occupancy_pct >= 50) return 'mid'
    return 'low'
  }

  return (
    <div className="form-stack">
      <ClinicalContextBanner
        text={
          locale === 'en'
            ? (data?.clinical_context_disclaimer_en ??
              'Clinical context guardrail: Critical care mortality counts and rates are descriptive operational indicators requiring case-mix, severity assessment, and clinical review; they must never be interpreted in isolation as quality-of-care conclusions.')
            : (data?.clinical_context_disclaimer_ar ??
              'ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة الحالات والمزيج المرضي ومراجعة طبية متخصصة، ولا يجوز تفسيرها بمفردها كحكم على جودة الرعاية.')
        }
      />

      {/* Governance & Calculation Status Strip */}
      <DataStatusStrip
        items={[
          { label: t('شهر التقرير النشط', 'Active Reporting Month'), value: activePeriodLabel },
          {
            label: t('حالة تعريفات المؤشرات', 'KPI Registry Status'),
            value: t('مؤقتة لحين اعتماد المالك (v1.0)', 'Provisional pending owner approval (v1.0)'),
          },
          {
            label: t('مطابقة المصادر REC-CC-01', 'REC-CC-01 Reconciliation'),
            value: data?.reconciliation
              ? data.reconciliation.open_count > 0
                ? `${num(data.reconciliation.open_count)} ${t('تعارضات مفتوحة', 'open conflicts')}`
                : `${t('مكتملة', 'Reconciled')} (${num(data.reconciliation.resolved_count)})`
              : '—',
          },
          {
            label: t('مصدر الحساب واللقطة', 'Calculation Source'),
            value:
              data?.source_mode === 'approved_snapshot'
                ? `${t('لقطة معتمدة', 'Approved snapshot')} · ${data.snapshot?.snapshot_sha256.slice(0, 8)}`
                : data?.source_mode === 'draft_snapshot'
                  ? `${t('لقطة مسودة', 'Draft snapshot')} · ${data.snapshot?.snapshot_sha256.slice(0, 8)}`
                  : t('بيانات v2 محقّقة (الإحصاء الأم مرجعي)', 'Live v2 validated (Master authoritative)'),
          },
        ]}
      />

      {/* Functional Filter, Cross-Filter & Snapshot Export Toolbar */}
      <section className="inst-filter-bar" aria-label={t('مرشحات قطاع الرعايات', 'Critical Care Filters')}>
        <label className="field">
          {t('شهر التقرير', 'Reporting Month')}
          <select
            value={periodKey || data?.period_key || ''}
            onChange={e => {
              setSnapshotId('')
              setPeriodKey(e.target.value)
            }}
          >
            {(data?.available_periods ?? []).length === 0 && (
              <option value="">{t('لا توجد فترات مسجلة', 'No registered periods')}</option>
            )}
            {(data?.available_periods ?? []).map(p => (
              <option key={p.period_key} value={p.period_key}>
                {p.period_key} ({p.period_start} — {p.period_end})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('فترة المقارنة المرجعية', 'Historical Reference')}
          <select value={referencePeriodKey || data?.reference_period_key || ''} onChange={e => setReferencePeriodKey(e.target.value)}>
            <option value="">{t('بدون مقارنة مرجعية', 'No reference period')}</option>
            {(data?.available_periods ?? []).map(p => (
              <option key={p.period_key} value={p.period_key}>
                {p.period_key}
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('المنشأة (تصفية تفاعلية)', 'Facility (Cross-Filter)')}
          <select value={facilityId} onChange={e => setFacilityId(e.target.value)}>
            <option value="">{t('كل المنشآت المصرح بها', 'All authorized facilities')}</option>
            {(data?.facility_comparison ?? []).map(f => (
              <option key={f.facility_id} value={f.facility_id}>
                {locale === 'en' ? f.name_en : f.name_ar} ({f.facility_code})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('فئة الرعاية', 'Care Category')}
          <select
            value={careType}
            onChange={e => setCareType(e.target.value as 'all' | 'intensive' | 'intermediate')}
          >
            <option value="all">{t('الرعايات المركزة والمتوسطة', 'Intensive & Intermediate Care')}</option>
            <option value="intensive">{t('العناية المركزة فقط', 'Intensive Care Only')}</option>
            <option value="intermediate">{t('الرعاية المتوسطة فقط', 'Intermediate Care Only')}</option>
          </select>
        </label>

        <label className="field">
          {t('التخصص الدقيق', 'Specialty')}
          <select value={specialtyCode} onChange={e => setSpecialtyCode(e.target.value)}>
            <option value="">{t('كل تخصصات الرعاية', 'All Critical Care specialties')}</option>
            {(data?.specialty_comparison ?? []).map(s => (
              <option key={s.specialty_code} value={s.specialty_code}>
                {locale === 'en' ? s.name_en : s.name_ar}
              </option>
            ))}
          </select>
        </label>

        <div className="inst-section-actions" style={{ justifyContent: 'flex-end' }}>
          {(facilityId || careType !== 'all' || specialtyCode) && (
            <button
              type="button"
              className="button secondary"
              onClick={() => {
                setFacilityId('')
                setCareType('all')
                setSpecialtyCode('')
              }}
            >
              {t('إعادة ضبط المرشحات', 'Reset Filters')}
            </button>
          )}
          {isStaff && data?.period_key && (
            <button type="button" className="button primary" disabled={sealing} onClick={() => void handleSealSnapshot()}>
              <Icon name="check" /> {t('تجميد لقطة حسابية', 'Seal Snapshot')}
            </button>
          )}
        </div>
      </section>

      {/* Single-Snapshot Official White & Gold Export Strip */}
      {activeSnapshot && (
        <section className="inst-panel" aria-label={t('تصدير التقرير الرسمي للرعايات', 'Critical Care Official Exports')}>
          <div className="inst-panel-head">
            <div>
              <h2>{t('التقارير الرسمية المرتبطة باللقطة الحسابية', 'Snapshot-Bound Official Reports')}</h2>
              <p className="muted">
                <bdi>{activeSnapshot.id.slice(0, 8)}</bdi> ·{' '}
                <strong>{activeSnapshot.status}</strong> · SHA-256:{' '}
                <bdi>{activeSnapshot.snapshot_sha256.slice(0, 16)}</bdi>
              </p>
            </div>
            <div className="inst-section-actions">
              <a className="button primary" href={criticalCareExportUrl(activeSnapshot.id, 'pptx', locale)} download>
                {t('عرض تقديمي PowerPoint', 'PowerPoint Deck')}
              </a>
              <a className="button secondary" href={criticalCareExportUrl(activeSnapshot.id, 'xlsx', locale)} download>
                {t('ملف Excel تحليلي', 'Excel Workbook')}
              </a>
              <a className="button secondary" href={criticalCareExportUrl(activeSnapshot.id, 'pdf', locale)} download>
                {t('تقرير PDF رسمي', 'Official PDF')}
              </a>
            </div>
          </div>
        </section>
      )}

      {loading && <Status>{t('جارٍ حساب مؤشرات الرعايات الحتمية…', 'Computing deterministic Critical Care KPIs…')}</Status>}
      {error && <Failure retry={reload}>{error}</Failure>}
      {actionErr && <Failure>{actionErr}</Failure>}
      {actionMsg && <Status>{actionMsg}</Status>}

      {/* Honest Empty State when no observations / no approved executive snapshot */}
      {!loading && data && data.source_mode === 'empty' && (
        <DomainUnavailablePanel
          eyebrow={t('قطاع الرعايات · المرحلة C1', 'Critical Care · Phase C1')}
          title={t('لا توجد لقطة رعايات متاحة حالياً ضمن نطاقك', 'No Critical Care snapshot available in your scope yet')}
          summary={locale === 'en' ? (data.empty_message_en ?? '') : (data.empty_message_ar ?? '')}
          targetPhase={t('محرك C1 مفعّل — بانتظار استيراد أو اعتماد لقطة', 'C1 Engine Active — Awaiting import or approved snapshot')}
          requiredSources={t('الإحصاء الأم (مرجعي للرعايات) + ملف تحليل الرعايات المركزة والمتوسطة', 'Master Statistical Workbook + Critical Care analytical workbook')}
          governanceNote={t('لا تُعرض أرقام تقديرية؛ يرى القارئ التنفيذي اللقطات المعتمدة فقط', 'Zero fabricated metrics; executive users view approved snapshots only')}
          actionLabel={isStaff ? t('استيراد ملفات الرعايات من إدارة البيانات', 'Import Workbooks in Data Management') : undefined}
          onAction={isStaff ? () => onNavigate('dataManagement') : undefined}
        />
      )}

      {/* LIVE DETERMINISTIC CRITICAL CARE DASHBOARD */}
      {!loading && data && summary && byCare && (
        <>
          {/* 1. Primary Executive KPI Strip (6 deterministic KPIs with provisional badge & reference delta) */}
          <section className="inst-kpi-grid" aria-label={t('مؤشرات الرعايات الحتمية', 'Deterministic Critical Care KPIs')}>
            <ExecutiveKpiCard
              label={t('الإشغال المرجّح للرعايات', 'Weighted Bed Occupancy')}
              value={pct(summary.weighted_occupancy_pct)}
              subtitle={
                fmtDeltaPp(data.comparison?.occupancy_delta_pp) ??
                `${num(summary.treatment_days)} / ${num(summary.available_bed_days)} ${t('يوم سرير', 'bed-days')}`
              }
              tone="gold"
              statusLabel={t('مؤقت', 'Provisional')}
              statusKind="gold"
              provenance={`${t('مركزة', 'ICU')}: ${pct(byCare.intensive.weighted_occupancy_pct)} · ${t('متوسطة', 'IMCU')}: ${pct(byCare.intermediate.weighted_occupancy_pct)}`}
            />
            <ExecutiveKpiCard
              label={t('الأسرة المفعلة / غير المفعلة', 'Active / Inactive Beds')}
              value={num(summary.active_beds)}
              subtitle={`${num(summary.inactive_beds)} ${t('سرير غير مفعل (خارج مقام الإشغال)', 'inactive beds (excluded from denominator)')}`}
              tone="navy"
              statusLabel={
                data.comparison && data.comparison.active_beds_delta !== 0
                  ? `${data.comparison.active_beds_delta > 0 ? '+' : ''}${num(data.comparison.active_beds_delta)} ${t('سرير', 'beds')}`
                  : `${t('مركزة', 'ICU')} ${num(byCare.intensive.active_beds)}`
              }
              statusKind="neutral"
              provenance={`${t('متاحة', 'Available')}: ${num(summary.available_bed_days)} ${t('يوم سرير', 'bed-days')}`}
            />
            <ExecutiveKpiCard
              label={t('حالات الدخول والخروج', 'Admissions & Discharges')}
              value={num(summary.total_admissions)}
              subtitle={`${num(summary.total_discharges)} ${t('خروج', 'discharges')} (${num(summary.discharges_alive)} ${t('أحياء', 'alive')})`}
              tone="gold"
              statusLabel={
                data.comparison?.admissions_change_pct !== null && data.comparison?.admissions_change_pct !== undefined
                  ? `${data.comparison.admissions_change_pct > 0 ? '+' : ''}${num(data.comparison.admissions_change_pct)}%`
                  : undefined
              }
              statusKind="info"
              provenance={`${t('أيام العلاج', 'Treatment days')}: ${num(summary.treatment_days)}`}
            />
            <ExecutiveKpiCard
              label={t('الوفيات ومتوسط الإقامة والدوران', 'Mortality, ALOS & Turnover')}
              value={pct(summary.mortality_rate_pct)}
              subtitle={`${num(summary.deaths)} ${t('وفاة', 'deaths')} · ${t('إقامة', 'ALOS')} ${summary.alos_days === null ? '—' : num(summary.alos_days)} ${t('يوم', 'd')} · ${t('دوران', 'Turnover')} ${summary.bed_turnover_rate === null ? '—' : num(summary.bed_turnover_rate)}`}
              tone="warn"
              statusLabel={t('سياق إكلينيكي', 'Clinical context')}
              statusKind="warn"
              provenance={t('مؤشر وصفي فقط', 'Descriptive indicator')}
            />
          </section>

          {/* Open REC-CC-01 Warning Strip for Staff */}
          {isStaff && data.reconciliation.open_count > 0 && (
            <div className="inst-guardrail" role="status">
              <Icon name="warning" />
              <span>
                {t(
                  `يوجد ${num(data.reconciliation.open_count)} تعارض مطابقة REC-CC-01 غير محلول لهذه الفترة. تُستخدم قيم الإحصاء الأم مرجعياً في المعاينة الحية، ويُمنع اعتماد اللقطة الرسمية قبل إغلاق جميع التعارضات.`,
                  `${num(data.reconciliation.open_count)} unresolved REC-CC-01 reconciliation conflict(s) exist for this period. Master Statistical Workbook values apply in live preview; formal snapshot approval is blocked until resolved.`,
                )}{' '}
                <button type="button" className="text-button" onClick={() => onNavigate('dataManagement')}>
                  {t('فتح طابور المطابقة REC-CC-01', 'Open REC-CC-01 Queue')}
                </button>
              </span>
            </div>
          )}

          {/* 2. Facility Comparison (Current vs Reference) + Financial Coverage Distribution Donut */}
          <div className="inst-grid-2">
            <section className="inst-panel" aria-label={t('مقارنة المنشآت للرعايات', 'Critical Care Facility Comparison')}>
              <div className="inst-panel-head">
                <h2>{t('مقارنة إشغال المنشآت (الحالي مقابل المرجعي)', 'Facility Occupancy (Current vs Reference)')}</h2>
                <span className="inst-pill gold">
                  {num(data.facility_comparison.length)} {t('منشآت', 'facilities')}
                </span>
              </div>
              {data.facility_comparison.length > 0 && (
                <>
                  <GroupedComparisonChart
                    title={t('مقارنة إشغال الرعايات حسب المنشأة', 'Facility Critical Care Occupancy Comparison')}
                    primaryLabel={data.period_key ?? t('الشهر الحالي', 'Current Month')}
                    secondaryLabel={data.reference_period_key ?? t('الفترة المرجعية', 'Reference Period')}
                    groups={data.facility_comparison.map(f => ({
                      label: f.facility_code,
                      primary: f.weighted_occupancy_pct,
                      secondary: f.reference_occupancy_pct,
                    }))}
                  />
                  <HorizontalComparisonBars
                    title={t('تصفية تفاعلية حسب المنشأة', 'Interactive facility cross-filter')}
                    selectedKey={facilityId}
                    onSelect={fid => setFacilityId(prev => (prev === fid ? '' : fid))}
                    items={data.facility_comparison.map(f => ({
                      key: f.facility_id,
                      label: `${locale === 'en' ? f.name_en : f.name_ar} (${f.facility_code})`,
                      value: f.weighted_occupancy_pct,
                      valueText: pct(f.weighted_occupancy_pct),
                      secondaryText: `${num(f.active_beds)} ${t('مفعل', 'active')} · ${num(f.total_admissions)} ${t('دخول', 'adm')}`,
                    }))}
                  />
                </>
              )}
            </section>

            <section className="inst-panel" aria-label={t('توزيع الدخول حسب التغطية المالية والطاقة السريرية', 'Financial Coverage & Bed Capacity')}>
              <div className="inst-panel-head">
                <h2>{t('توزيع الدخول حسب التغطية المالية', 'Admissions by Financial Coverage')}</h2>
                <span className="inst-pill neutral">
                  {num(summary.total_admissions)} {t('حالة', 'cases')}
                </span>
              </div>
              <CapacityDonutSummary
                totalLabel={t('إجمالي حالات الدخول', 'Total Admissions')}
                totalValue={num(summary.total_admissions)}
                segments={[
                  {
                    label: t('نفقة دولة', 'State Expense'),
                    value: summary.admissions_by_coverage.STATE_EXPENSE,
                    valueText: `${num(summary.admissions_by_coverage.STATE_EXPENSE)} (${pct(summary.coverage_share_pct.STATE_EXPENSE)})`,
                    color: '#B89A50',
                  },
                  {
                    label: t('مجاني', 'Free'),
                    value: summary.admissions_by_coverage.FREE,
                    valueText: `${num(summary.admissions_by_coverage.FREE)} (${pct(summary.coverage_share_pct.FREE)})`,
                    color: '#D9CBB0',
                  },
                  {
                    label: t('تأمين صحي', 'Insurance'),
                    value: summary.admissions_by_coverage.INSURANCE,
                    valueText: `${num(summary.admissions_by_coverage.INSURANCE)} (${pct(summary.coverage_share_pct.INSURANCE)})`,
                    color: '#3973AC',
                  },
                  {
                    label: t('نقدي', 'Cash / Paid'),
                    value: summary.admissions_by_coverage.CASH,
                    valueText: `${num(summary.admissions_by_coverage.CASH)} (${pct(summary.coverage_share_pct.CASH)})`,
                    color: '#16846B',
                  },
                ]}
              />

              {/* Historical Multi-Month Trend Summary */}
              {data.historical_trend.length > 0 && (
                <div className="cc-trend-box">
                  <div className="inst-panel-head">
                    <h3>{t('الاتجاه التاريخي الشهري للإشغال', 'Historical Monthly Occupancy Trend')}</h3>
                    <button type="button" className="text-button" onClick={() => setShowTrendTable(v => !v)}>
                      {showTrendTable ? t('إخفاء الجدول', 'Hide table') : t('عرض جدول الفترات', 'View period table')}
                    </button>
                  </div>
                  {showTrendTable ? (
                    <Table
                      label={t('الاتجاه التاريخي الشهري', 'Monthly trend table')}
                      headers={
                        locale === 'en'
                          ? ['Period', 'All Occupancy', 'Intensive', 'Intermediate', 'Admissions', 'Active Beds']
                          : ['الفترة', 'الإشغال الكلي', 'المركزة', 'المتوسطة', 'الدخول', 'الأسرة المفعلة']
                      }
                    >
                      {data.historical_trend.map(pt => (
                        <tr key={pt.period_key}>
                          <td><bdi>{pt.period_key}</bdi></td>
                          <td>{pct(pt.weighted_occupancy_pct)}</td>
                          <td>{pct(pt.intensive_occupancy_pct)}</td>
                          <td>{pct(pt.intermediate_occupancy_pct)}</td>
                          <td>{num(pt.total_admissions)}</td>
                          <td>{num(pt.active_beds)}</td>
                        </tr>
                      ))}
                    </Table>
                  ) : (
                    <GroupedComparisonChart
                      title={t('مقارنة الإشغال عبر الفترات التاريخية', 'Historical Occupancy Comparison')}
                      primaryLabel={t('العناية المركزة', 'Intensive Care')}
                      secondaryLabel={t('الرعاية المتوسطة', 'Intermediate Care')}
                      groups={data.historical_trend.map(pt => ({
                        label: pt.period_key,
                        primary: pt.intensive_occupancy_pct,
                        secondary: pt.intermediate_occupancy_pct,
                      }))}
                    />
                  )}
                </div>
              )}
            </section>
          </div>

          {/* 3. Interactive Facility × Specialty Occupancy Heatmap Matrix (Click Any Cell -> Provenance Drawer) */}
          <section className="inst-panel" aria-label={t('مصفوفة إشغال المنشأة × التخصص', 'Facility by Specialty Occupancy Matrix')}>
            <SectionHeader
              eyebrow={t('تتبع فوري حتى الخلية', 'Cell-Level Drill-Down')}
              title={t('مصفوفة الإشغال (المنشأة × التخصص)', 'Facility × Specialty Occupancy Heatmap Matrix')}
              description={t(
                'انقر على أي خلية لعرض معادلة الحساب والبسط والمقام وإحداثيات خلية الإكسل الأصلية وقرار المطابقة REC-CC-01.',
                'Click any cell to inspect exact numerator, denominator, source workbook cell coordinate, and REC-CC-01 reconciliation lineage.',
              )}
            />
            {data.occupancy_matrix.rows.length === 0 ? (
              <p className="muted">{t('لا توجد صفوف تخصصات ضمن المرشح الحالي.', 'No specialty rows match the active filter.')}</p>
            ) : (
              <div className="table-scroll">
                <table className="cc-heatmap-table" aria-label={t('مصفوفة إشغال المنشأة × التخصص', 'Facility by Specialty Occupancy Matrix')}>
                  <thead>
                    <tr>
                      <th scope="col">{t('المنشأة', 'Facility')}</th>
                      {data.occupancy_matrix.columns.map(col => (
                        <th scope="col" key={col.column_key}>
                          <div>{locale === 'en' ? col.name_en : col.name_ar}</div>
                          <small className="muted">
                            {col.care_type === 'intensive' ? t('مركزة', 'ICU') : t('متوسطة', 'IMCU')}
                          </small>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.occupancy_matrix.rows.map(row => (
                      <tr key={row.facility_id}>
                        <th scope="row">
                          <div>{locale === 'en' ? row.name_en : row.name_ar}</div>
                          <small className="muted"><bdi>{row.facility_code}</bdi></small>
                        </th>
                        {data.occupancy_matrix.columns.map(col => {
                          const cell = row.cells[col.column_key]
                          const tone = heatmapTone(cell)
                          if (!cell) {
                            return (
                              <td key={col.column_key} className="cc-heat-cell" data-tone="na">
                                <span className="muted">{t('غير متوفر', 'N/A')}</span>
                              </td>
                            )
                          }
                          return (
                            <td key={col.column_key} className="cc-heat-cell" data-tone={tone}>
                              <button
                                type="button"
                                className="cc-heat-btn"
                                onClick={() => setSelectedCell({ row, cell })}
                                title={`${row.facility_code} · ${locale === 'en' ? col.name_en : col.name_ar}`}
                              >
                                <strong>
                                  {cell.value_state === 'inactive_capacity'
                                    ? `${t('غير مفعل', 'Inactive')} (${num(cell.inactive_beds)})`
                                    : cell.occupancy_pct === null
                                      ? '—'
                                      : pct(cell.occupancy_pct)}
                                </strong>
                                <small>
                                  {cell.anomaly_flag === 'occupancy_exceeds_100_pct'
                                    ? t('يتجاوز ١٠٠٪', '>100% flag')
                                    : `${num(cell.active_beds)} ${t('سرير', 'beds')}`}
                                </small>
                                <span className="sr-only">
                                  {' '}
                                  {row.facility_code} {col.name_en}
                                </span>
                              </button>
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* 4. Evidence-Linked Executive Observations (Official 4 Categories — Zero Deprecated Terms) */}
          <section className="inst-panel" aria-label={t(INSTITUTIONAL_IDENTITY.executiveObservationsAr, INSTITUTIONAL_IDENTITY.executiveObservationsEn)}>
            <div className="inst-panel-head">
              <div>
                <h2>{t('الملاحظات التنفيذية المرتبطة بالأدلة', 'Evidence-Linked Executive Observations')}</h2>
                <p className="muted">
                  {t(
                    'التصنيفات الرسمية الأربع: الملاحظات الهامة والعاجلة، الملاحظات المزمنة، الملاحظات الهامة وغير العاجلة، والإيجابيات.',
                    'Official 4 institutional categories: Important & Urgent Observations, Chronic Observations, Important & Non-Urgent Observations, and Positive Findings.',
                  )}
                </p>
              </div>
              {isStaff && (
                <button type="button" className="button secondary" onClick={() => setObsFormOpen(v => !v)}>
                  <Icon name="plus" /> {obsFormOpen ? t('إلغاء', 'Cancel') : t('إضافة ملاحظة مرتبطة بدليل', 'Add Observation Draft')}
                </button>
              )}
            </div>

            {obsFormOpen && isStaff && (
              <form className="cc-obs-form" onSubmit={e => void handleAddObservation(e)}>
                <div className="inst-filter-bar">
                  <label className="field">
                    {t('التصنيف الرسمي للملاحظة', 'Official Observation Category')}
                    <select value={obsCategory} onChange={e => setObsCategory(e.target.value)}>
                      {OBSERVATION_CATEGORIES.map(c => (
                        <option key={c.code} value={c.code}>
                          {locale === 'en' ? c.labelEn : c.labelAr}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    {t('عنوان الملاحظة (عربي)', 'Observation Title (Arabic)')}
                    <input value={obsTitleAr} onChange={e => setObsTitleAr(e.target.value)} required minLength={3} />
                  </label>
                  <label className="field">
                    {t('عنوان الملاحظة (إنجليزي)', 'Observation Title (English)')}
                    <input value={obsTitleEn} onChange={e => setObsTitleEn(e.target.value)} />
                  </label>
                </div>
                <label className="field">
                  {t('تفسير المحلل المرتبط بالأدلة', 'Evidence-Grounded Analyst Interpretation')}
                  <textarea
                    rows={2}
                    value={obsInterpretation}
                    onChange={e => setObsInterpretation(e.target.value)}
                    required
                    minLength={5}
                  />
                </label>
                <div>
                  <button type="submit" className="button primary">
                    {t('حفظ الملاحظة كمسودة', 'Save Draft Observation')}
                  </button>
                </div>
              </form>
            )}

            {data.observations.length === 0 ? (
              <p className="muted">
                {t(
                  'لا توجد ملاحظات مسجلة لهذه الفترة بعد. تظل أي ملاحظة جديدة مسودة لحين مراجعتها واعتمادها من المكتب الفني.',
                  'No observations recorded for this period yet. All newly drafted observations require Technical Office review.',
                )}
              </p>
            ) : (
              <ul className="inst-obs-list">
                {data.observations.map(obs => (
                  <li key={obs.id} className="inst-obs-row cc-obs-detail-row">
                    <div>
                      <div className="inst-obs-label">
                        <span className={`inst-dot ${obs.status_token}`} aria-hidden="true" />
                        <span>{locale === 'en' ? obs.category_label_en : obs.category_label_ar}</span>
                        <span className="inst-pill neutral">{obs.review_status}</span>
                        {obs.facility_code && <span className="inst-pill gold"><bdi>{obs.facility_code}</bdi></span>}
                      </div>
                      <strong>{locale === 'en' ? obs.title_en : obs.title_ar}</strong>
                      <p className="muted">{obs.analyst_interpretation}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      {selectedCell && <ProvenanceModal selected={selectedCell} onClose={() => setSelectedCell(null)} />}
    </div>
  )
}
