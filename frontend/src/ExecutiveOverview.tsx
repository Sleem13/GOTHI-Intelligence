import { useCallback, useEffect, useState } from 'react'
import type { Run } from './api'
import { getReport, listReports, reportPath } from './governanceApi'
import type { Report, Role, Version } from './governanceApi'
import { listReconciliationQueue, listRegisteredDocuments } from './institutionalApi'
import type { ReconciliationIssue, RegisteredDocumentItem } from './institutionalApi'
import { useLocale } from './i18n'
import { OccupancyTrend } from './ReportCharts'
import { ReportingStudio } from './ReportingStudio'
import {
  CapacityDonutSummary,
  DataStatusStrip,
  ExecutiveKpiCard,
  ExecutiveObservationsList,
  GroupedComparisonChart,
  HorizontalComparisonBars,
  SectionHeader,
} from './InstitutionalPrimitives'
import { INSTITUTIONAL_IDENTITY } from './terminology'
import { Dates, Failure, Icon, Status, Table } from './ui'
import { useResource } from './useResource'

export type PrimarySection =
  | 'overview'
  | 'medicalActivity'
  | 'criticalCare'
  | 'waitingLists'
  | 'equipment'
  | 'reporting'
  | 'dataManagement'
  | 'administration'

interface ExecutiveOverviewProps {
  role: Role
  activeRun?: Run | null
  onNavigate: (section: PrimarySection, subTab?: string) => void
  onOpenCopilot: (question?: string) => void
  onOpenCapacityLens: () => void
  onLoadDemo?: () => void
  loadingDemo?: boolean
}

const versionKey = (v: Pick<Version, 'report_id' | 'version'>) => `${v.report_id}/${v.version}`

export function ExecutiveOverview({
  role,
  activeRun,
  onNavigate,
  onOpenCopilot,
  onOpenCapacityLens,
  onLoadDemo,
  loadingDemo,
}: ExecutiveOverviewProps) {
  const { locale, t, num, pct, val } = useLocale()
  const isStaff = role !== 'executive'
  const isEditor = role === 'admin' || role === 'analyst'

  const loadApproved = useCallback((signal: AbortSignal) => listReports(signal, 'APPROVED'), [])
  const approvedList = useResource(loadApproved)
  const [selectedReportKey, setSelectedReportKey] = useState('')
  const [facilityFilter, setFacilityFilter] = useState('')
  const chosenVersion =
    approvedList.data?.find(item => versionKey(item) === selectedReportKey) ?? approvedList.data?.[0]

  const loadChosenReport = useCallback(
    (signal: AbortSignal) => getReport(chosenVersion!, signal),
    [chosenVersion],
  )
  const approvedReport = useResource(chosenVersion ? loadChosenReport : null)

  // Staff-only live Phase B institutional intake & reconciliation summary (never called for executive)
  const [v2Docs, setV2Docs] = useState<RegisteredDocumentItem[]>([])
  const [v2Issues, setV2Issues] = useState<ReconciliationIssue[]>([])

  useEffect(() => {
    if (!isStaff) return
    const controller = new AbortController()
    Promise.allSettled([
      listRegisteredDocuments(undefined, controller.signal),
      listReconciliationQueue(undefined, 'OPEN', controller.signal),
    ]).then(([docsRes, issuesRes]) => {
      if (controller.signal.aborted) return
      if (docsRes.status === 'fulfilled') setV2Docs(docsRes.value.items)
      if (issuesRes.status === 'fulfilled') setV2Issues(issuesRes.value.items)
    })
    return () => controller.abort()
  }, [isStaff])

  const report: Report | undefined = approvedReport.data
  const snapshot = report?.snapshot

  const allFacilityGroups = snapshot?.facilities ?? []
  const filteredFacilityGroups = facilityFilter
    ? allFacilityGroups.filter(g => g.key === facilityFilter)
    : allFacilityGroups

  const activeFacilityGroup = facilityFilter
    ? allFacilityGroups.find(g => g.key === facilityFilter)
    : undefined

  // Deterministic metrics strictly from approved snapshot (or active facility cross-filter / staff run)
  const periodMetrics = activeFacilityGroup?.metrics ?? snapshot?.period.metrics ?? activeRun?.metrics
  const scope = snapshot?.run.scope ?? activeRun?.scope
  const trendPoints = snapshot
    ? snapshot.trend.map(g => ({ day: g.start, rate: g.metrics.period.occupancy_pct }))
    : []
  const sparkValues = trendPoints.map(p => p.rate)
  const gapCount = snapshot ? snapshot.gaps.length : 0
  const issueCount = snapshot ? snapshot.issues.length : (activeRun?.quality.issue_count ?? 0)
  const alertCount = snapshot ? snapshot.alerts.length : 0
  const openRecCount = v2Issues.length

  const periodLabel = scope ? `${scope.start} — ${scope.end}` : t('غير محدد بعد', 'Not selected yet')
  const validationLabel = periodMetrics
    ? `${pct(periodMetrics.completeness_pct)} (${num(periodMetrics.valid_unit_days)} / ${num(periodMetrics.expected_unit_days)})`
    : t('بانتظار بيانات معتمدة', 'Awaiting validated data')

  const occupiedBedDays = periodMetrics?.period.occupied_bed_days ?? 0
  const availableBedDays = periodMetrics?.period.bed_days ?? 0
  const vacantBedDays = Math.max(0, availableBedDays - occupiedBedDays)

  return (
    <div className="form-stack">
      <DataStatusStrip
        items={[
          { label: t('فترة التقرير الحالية', 'Current Reporting Period'), value: periodLabel },
          { label: t('اكتمال التغطية والتحقق', 'Submission & Validation'), value: validationLabel },
          {
            label: t('التقارير المعتمدة المتاحة', 'Approved Reports Available'),
            value: approvedList.data ? num(approvedList.data.length) : '—',
          },
          {
            label: isStaff
              ? t('ملفات v2 ومطابقات REC-CC-01 المفتوحة', 'v2 Sources & Open REC-CC-01')
              : t('نطاق عرض القيادة', 'Executive Governance Scope'),
            value: isStaff
              ? `${num(v2Docs.length)} · ${num(openRecCount)} ${t('مفتوحة', 'open')}`
              : t('لقطات معتمدة فقط', 'Approved snapshots only'),
          },
        ]}
      />

      {approvedList.error && <Failure retry={approvedList.retry}>{approvedList.error}</Failure>}
      {approvedReport.error && <Failure retry={approvedReport.retry}>{approvedReport.error}</Failure>}

      {/* Persistent Period / Facility Cross-Filter & Direct Studio Export Bar when approved reports exist */}
      {approvedList.data && approvedList.data.length > 0 && report && (
        <section className="inst-filter-bar" aria-label={t('مرشحات النظرة التنفيذية', 'Executive overview filters')}>
          <label className="field">
            {t('نسخة التقرير المعتمد', 'Approved report version')}
            <select
              dir="ltr"
              value={versionKey(chosenVersion!)}
              onChange={e => {
                setSelectedReportKey(e.target.value)
                setFacilityFilter('')
              }}
            >
              {approvedList.data.map(item => (
                <option key={versionKey(item)} value={versionKey(item)}>
                  {item.report_id.slice(0, 8)} / v{item.version} · {item.created_at.slice(0, 10)}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            {t('تصفية المنشأة (تصفية تفاعلية)', 'Facility cross-filter')}
            <select value={facilityFilter} onChange={e => setFacilityFilter(e.target.value)}>
              <option value="">{t('جميع المنشآت ضمن اللقطة', 'All facilities in snapshot')}</option>
              {allFacilityGroups.map(g => (
                <option key={g.key} value={g.key}>
                  {g.key}
                </option>
              ))}
            </select>
          </label>

          <div className="inst-section-actions" style={{ justifyContent: 'flex-end' }}>
            <ReportingStudio report={report} />
            <a className="button secondary" href={reportPath(report) + '/export/pdf'} download>
              {t('تنزيل PDF', 'Download PDF')}
            </a>
            <a className="button secondary" href={reportPath(report) + '/export/xlsx'} download>
              {t('تنزيل Excel', 'Download Excel')}
            </a>
          </div>
        </section>
      )}

      {approvedList.data && approvedList.data.length === 0 && role === 'executive' && (
        <section className="inst-panel">
          <Status>{t('لا توجد تقارير معتمدة تجريبياً.', 'No approved demonstration reports available yet.')}</Status>
        </section>
      )}

      {/* Executive KPI Strip — strictly deterministic, subtle gold signature bar + sparkline */}
      {periodMetrics && (
        <section aria-label={t('مؤشرات لقطة الأدلة', 'Evidence snapshot indicators')} className="inst-kpi-grid">
          <ExecutiveKpiCard
            label={t('الإشغال المرجّح', 'Weighted Occupancy')}
            value={pct(periodMetrics.period.occupancy_pct)}
            subtitle={`${val(periodMetrics.period.occupied_bed_days)} ${t('من', 'of')} ${val(periodMetrics.period.bed_days)} ${t('يوم سرير', 'bed-days')}`}
            tone="gold"
            statusLabel={facilityFilter ? facilityFilter : snapshot ? t('معتمد', 'Approved') : t('تشغيل محلي', 'Local run')}
            statusKind={snapshot ? 'ok' : 'neutral'}
            sparkline={!facilityFilter ? sparkValues : undefined}
            provenance={
              snapshot
                ? `${t('لقطة', 'Snapshot')} ${report!.report_id.slice(0, 8)}/v${report!.version}`
                : `${t('تشغيل', 'Run')} ${activeRun?.id.slice(0, 8)}`
            }
            onInspect={onOpenCapacityLens}
          />
          <ExecutiveKpiCard
            label={t('اكتمال البيانات', 'Data Completeness')}
            value={pct(periodMetrics.completeness_pct)}
            subtitle={`${num(periodMetrics.valid_unit_days)} ${t('من', 'of')} ${num(periodMetrics.expected_unit_days)} ${t('يوم وحدة', 'unit-days')}`}
            tone="navy"
            statusLabel={gapCount === 0 ? t('مكتمل', 'Complete') : `${num(gapCount)} ${t('فجوة', 'gaps')}`}
            statusKind={gapCount === 0 ? 'ok' : 'warn'}
            provenance={t('فحص التغطية', 'Inspect coverage')}
            onInspect={onOpenCapacityLens}
          />
          <ExecutiveKpiCard
            label={t('أيام الأسرة المتاحة', 'Available Bed-Days')}
            value={val(periodMetrics.period.bed_days)}
            subtitle={scope ? `${num(scope.expected_units.length)} ${t('وحدات ضمن النطاق', 'units in scope')}` : undefined}
            tone="gold"
            provenance={t('تحليل السعة', 'Capacity lens')}
            onInspect={onOpenCapacityLens}
          />
          <ExecutiveKpiCard
            label={t('بنود تتطلب المتابعة', 'Items Requiring Attention')}
            value={num(issueCount + gapCount + alertCount + (isStaff ? openRecCount : 0))}
            subtitle={
              isStaff
                ? `${num(issueCount)} ${t('تحقق', 'validation')} · ${num(gapCount)} ${t('فجوات', 'gaps')} · ${num(openRecCount)} REC-CC-01`
                : `${num(issueCount)} ${t('تحقق', 'validation')} · ${num(gapCount)} ${t('فجوات', 'gaps')} · ${num(alertCount)} ${t('تنبيهات', 'alerts')}`
            }
            tone={issueCount + gapCount + openRecCount > 0 ? 'warn' : 'ok'}
            statusLabel={issueCount + gapCount + openRecCount > 0 ? t('تتطلب مراجعة', 'Needs review') : t('مستقر', 'Clear')}
            statusKind={issueCount + gapCount + openRecCount > 0 ? 'warn' : 'ok'}
            provenance={isStaff ? t('إدارة ومراجعة البيانات', 'Data & Reconciliation') : t('التقارير والمتابعة', 'Reporting & Follow-up')}
            onInspect={() => onNavigate(isStaff ? 'dataManagement' : 'reporting')}
          />
        </section>
      )}

      {/* No active metrics yet for staff */}
      {!periodMetrics && isStaff && (
        <section className="inst-panel">
          <SectionHeader
            eyebrow={t('نقطة الانطلاق التحليلية', 'Analytical Starting Point')}
            title={t('لم تُحفظ أي لقطة تشغيل بعد', 'No validated run snapshot saved yet')}
            description={t(
              'ابدأ بتحميل مجموعة العرض الاصطناعية أو تسجيل ملف إكسل في مركز البيانات والمطابقة لعرض المؤشرات الموثّقة.',
              'Load the synthetic demonstration dataset or register a workbook in Data Management & Reconciliation to display verified indicators.',
            )}
            actions={
              <>
                {isEditor && onLoadDemo && (
                  <button type="button" className="button primary" disabled={loadingDemo} onClick={onLoadDemo}>
                    <Icon name="plus" /> {t('تحميل مجموعة العرض', 'Load Demo Dataset')}
                  </button>
                )}
                <button type="button" className="button secondary" onClick={() => onNavigate('dataManagement')}>
                  <Icon name="storage" /> {t('فتح إدارة ومراجعة البيانات', 'Open Data Management')}
                </button>
              </>
            }
          />
        </section>
      )}

      {/* Primary Visual Analytics Row: Grouped Occupancy vs Completeness + Daily Trend */}
      {snapshot && (
        <div className="inst-grid-2">
          <section className="inst-panel">
            <div className="inst-panel-head">
              <h2>{t('مقارنة مؤشرات الإشغال والاكتمال حسب المنشأة', 'Facility Occupancy vs Completeness')}</h2>
              <span className="inst-pill gold">{num(allFacilityGroups.length)} {t('منشآت', 'facilities')}</span>
            </div>
            <GroupedComparisonChart
              title={t('مقارنة الإشغال والاكتمال حسب المنشأة', 'Facility Occupancy vs Completeness')}
              primaryLabel={t('الإشغال المرجّح', 'Weighted Occupancy')}
              secondaryLabel={t('اكتمال البيانات', 'Data Completeness')}
              groups={allFacilityGroups.map(g => ({
                label: g.key,
                primary: g.metrics.period.occupancy_pct,
                secondary: g.metrics.completeness_pct,
              }))}
            />
          </section>

          <section className="inst-panel">
            <div className="inst-panel-head">
              <h2>{t('الأداء اليومي والمقارنة التاريخية', 'Daily Trend & Historical Comparison')}</h2>
              <button type="button" className="text-button" onClick={onOpenCapacityLens}>
                {t('تحليل السعة والفترات', 'Capacity & Period Comparison')} <Icon name="left" />
              </button>
            </div>
            <OccupancyTrend key={versionKey(report!)} points={trendPoints} />
          </section>
        </div>
      )}

      {/* Executive Bottom Row: Capacity Donut + Executive Observations List (Matching Owner Reference!) */}
      <div className="inst-grid-2">
        <section className="inst-panel" aria-label={t('الطاقة الاستيعابية وتوزيع الإشغال', 'Bed Capacity & Utilization Distribution')}>
          <div className="inst-panel-head">
            <h2>{t('الطاقة الاستيعابية', 'Bed-Day Capacity')}</h2>
            {facilityFilter && (
              <button type="button" className="text-button" onClick={() => setFacilityFilter('')}>
                {t('إلغاء تصفية المنشأة', 'Clear facility filter')}
              </button>
            )}
          </div>
          {periodMetrics ? (
            <>
              <CapacityDonutSummary
                totalLabel={t('إجمالي أيام الأسرة المتاحة', 'Total Available Bed-Days')}
                totalValue={val(availableBedDays)}
                segments={[
                  {
                    label: t('أيام الأسرة المشغولة', 'Occupied Bed-Days'),
                    value: occupiedBedDays,
                    valueText: val(occupiedBedDays),
                    color: '#B89A50',
                  },
                  {
                    label: t('أيام الأسرة الشاغرة', 'Available Vacant Bed-Days'),
                    value: vacantBedDays,
                    valueText: val(vacantBedDays),
                    color: '#E8D9B5',
                  },
                ]}
              />
              {allFacilityGroups.length > 0 && (
                <HorizontalComparisonBars
                  title={t('تصفية تفاعلية حسب المنشأة', 'Interactive facility comparison')}
                  selectedKey={facilityFilter}
                  onSelect={key => setFacilityFilter(prev => (prev === key ? '' : key))}
                  items={allFacilityGroups.map(g => ({
                    key: g.key,
                    label: g.key,
                    value: g.metrics.period.occupancy_pct,
                    valueText: pct(g.metrics.period.occupancy_pct),
                    secondaryText: `${val(g.metrics.period.occupied_bed_days)} / ${val(g.metrics.period.bed_days)}`,
                  }))}
                />
              )}
            </>
          ) : (
            <p className="muted">
              {t('ستظهر الطاقة الاستيعابية وتوزيع الإشغال فور اعتماد أو حفظ لقطة بيانات.', 'Bed-day capacity and utilization distribution will appear once a verified snapshot is available.')}
            </p>
          )}
        </section>

        <section className="inst-panel" aria-label={t(INSTITUTIONAL_IDENTITY.executiveObservationsAr, INSTITUTIONAL_IDENTITY.executiveObservationsEn)}>
          <div className="inst-panel-head">
            <h2>{t(INSTITUTIONAL_IDENTITY.executiveObservationsAr, INSTITUTIONAL_IDENTITY.executiveObservationsEn)}</h2>
            <button type="button" className="text-button" onClick={() => onNavigate('reporting', 'findings')}>
              {t('فتح لوحة المتابعة', 'Open Observations Board')} <Icon name="left" />
            </button>
          </div>
          <ExecutiveObservationsList onSelectCategory={() => onNavigate('reporting', 'findings')} />
          <div className="inst-kpi-foot">
            <span className="inst-pill neutral">
              {t('تنبيهات اللقطة الحالية:', 'Current snapshot alerts:')} {num(alertCount)}
            </span>
            <button
              type="button"
              className="text-button"
              onClick={() => onOpenCopilot(locale === 'ar' ? 'اعرض التقارير المعتمدة' : 'Show approved reports')}
            >
              <Icon name="copilot" /> {t('اسأل المساعد عن الملاحظات', 'Ask Copilot about observations')}
            </button>
          </div>
        </section>
      </div>

      {/* Institutional Domain Readiness & Service Availability (Honest Status — Zero Fabricated Numbers) */}
      <section className="inst-panel" aria-label={t('جاهزية القطاعات وتوافر الخدمات', 'Domain Readiness & Service Availability')}>
        <SectionHeader
          eyebrow={t('خريطة القطاعات المؤسسية', 'Institutional Domain Map')}
          title={t('تغطية القطاعات وتوافر الخدمات', 'Domain Coverage & Service Availability')}
          description={t(
            'تُعرض المؤشرات للقطاعات المعتمدة فقط، بينما تظهر القطاعات غير المفعّلة بحالة صريحة دون أرقام افتراضية.',
            'Only verified domains display live indicators; unimplemented domains display explicit unavailable states with zero fabricated metrics.',
          )}
        />
        <div className="inst-domain-list">
          <article className="inst-domain-card">
            <div className="inst-panel-head">
              <h3>{t('الرعايات المركزة والمتوسطة', 'Critical & Intermediate Care')}</h3>
              <span className="inst-pill gold">{t('أولوية المرحلة C1', 'Priority C1')}</span>
            </div>
            <p>
              {t(
                'البنية التحتية لاستقبال الملفات والمطابقة REC-CC-01 جاهزة في المرحلة B، ومحرك مؤشرات الرعايات الحتمي مخطط في C1.',
                'Phase B Excel intake and REC-CC-01 reconciliation are live; deterministic Critical Care KPI engine is scheduled in Checkpoint C1.',
              )}
            </p>
            <button type="button" className="text-button" onClick={() => onNavigate('criticalCare')}>
              {t('فتح قطاع الرعايات', 'Open Critical Care')} <Icon name="left" />
            </button>
          </article>

          <article className="inst-domain-card">
            <div className="inst-panel-head">
              <h3>{t('الأنشطة الطبية الشهرية', 'Monthly Medical Activity')}</h3>
              <span className="inst-pill neutral">{t('غير متاح · المرحلة D', 'Unavailable · Phase D')}</span>
            </div>
            <p>
              {t(
                'هيكل لوحة الأنشطة الطبية جاهز لتغطية العيادات والطوارئ والعمليات والأشعة والمعامل بانتظار استخلاص أقسام الإحصاء الأم.',
                'Reusable domain layout ready for outpatient, emergency, surgery, radiology, and labs pending Phase D Master workbook extraction.',
              )}
            </p>
            <button type="button" className="text-button" onClick={() => onNavigate('medicalActivity')}>
              {t('استعراض هيكل القطاع', 'View Domain Blueprint')} <Icon name="left" />
            </button>
          </article>

          <article className="inst-domain-card">
            <div className="inst-panel-head">
              <h3>{t('قوائم الانتظار والأجهزة', 'Waiting Lists & Equipment')}</h3>
              <span className="inst-pill neutral">{t('غير متاح · المرحلة E', 'Unavailable · Phase E')}</span>
            </div>
            <p>
              {t(
                'يتطلب استيراد إحصائية قوائم الانتظار وسجلات الأعطال وضوابط إخفاء الأرقام التسلسلية قبل تفعيل مؤشرات التوقف.',
                'Requires Waiting List & Equipment Fault intake plus T3 serial/cost masking before activating downtime and service availability indicators.',
              )}
            </p>
            <button type="button" className="text-button" onClick={() => onNavigate('equipment')}>
              {t('حالة جاهزية الأجهزة', 'View Equipment Status')} <Icon name="left" />
            </button>
          </article>
        </div>
      </section>

      {/* Facility Submission & Evidence Breakdown */}
      {snapshot && (
        <section className="inst-panel">
          <details>
            <summary>
              {t('بيانات المنشآت وسطور المصدر', 'Facility Breakdown & Source Lines')} ·{' '}
              <Dates scope={report!.snapshot.run.scope} />
            </summary>
            <Table
              label={t('مقارنة الوحدات', 'Unit comparison')}
              headers={
                locale === 'en'
                  ? ['Facility', 'Available Bed-Days', 'Occupied Bed-Days', 'Occupancy', 'Completeness', 'Evidence']
                  : ['المنشأة', 'أيام الأسرة', 'أيام الأسرة المشغولة', 'الإشغال', 'الاكتمال', 'سطور المصدر']
              }
            >
              {filteredFacilityGroups.map(group => (
                <tr key={group.key}>
                  <td><bdi>{group.key}</bdi></td>
                  <td>{val(group.metrics.period.bed_days)}</td>
                  <td>{val(group.metrics.period.occupied_bed_days)}</td>
                  <td>{pct(group.metrics.period.occupancy_pct)}</td>
                  <td>{pct(group.metrics.completeness_pct)}</td>
                  <td><bdi>{group.source_lines.join(', ') || '—'}</bdi></td>
                </tr>
              ))}
            </Table>
          </details>
        </section>
      )}
    </div>
  )
}
