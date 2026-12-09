import { useCallback, useEffect, useState } from 'react'
import type { Run } from './api'
import { getReport, listReports, reportPath } from './governanceApi'
import type { Report, Role, Version } from './governanceApi'
import { listReconciliationQueue, listRegisteredDocuments } from './institutionalApi'
import type { ReconciliationIssue, RegisteredDocumentItem } from './institutionalApi'
import { useLocale } from './i18n'
import { FacilityComparison, OccupancyTrend } from './ReportCharts'
import { ReportingStudio } from './ReportingStudio'
import {
  DataStatusStrip,
  ExecutiveKpiCard,
  SectionHeader,
} from './InstitutionalPrimitives'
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
  const chosenVersion = approvedList.data?.find(item => versionKey(item) === selectedReportKey) ?? approvedList.data?.[0]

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

  // Active metrics come strictly from approved snapshot (executive) or approved snapshot / active run (staff)
  const periodMetrics = snapshot?.period.metrics ?? activeRun?.metrics
  const scope = snapshot?.run.scope ?? activeRun?.scope
  const facilityGroups = snapshot?.facilities ?? []
  const trendPoints = snapshot
    ? snapshot.trend.map(g => ({ day: g.start, rate: g.metrics.period.occupancy_pct }))
    : []
  const gapCount = snapshot ? snapshot.gaps.length : 0
  const issueCount = snapshot ? snapshot.issues.length : (activeRun?.quality.issue_count ?? 0)
  const alertCount = snapshot ? snapshot.alerts.length : 0
  const openRecCount = v2Issues.length

  const periodLabel = scope
    ? `${scope.start} — ${scope.end}`
    : t('غير محدد بعد', 'Not selected yet')

  const validationLabel = periodMetrics
    ? `${pct(periodMetrics.completeness_pct)} (${num(periodMetrics.valid_unit_days)} / ${num(periodMetrics.expected_unit_days)})`
    : t('بانتظار بيانات معتمدة', 'Awaiting validated data')

  return (
    <div className="form-stack">
      <DataStatusStrip
        items={[
          { label: t('فترة التقرير الحالية', 'Current Reporting Period'), value: periodLabel },
          {
            label: t('اكتمال التغطية والتحقق', 'Submission & Validation'),
            value: validationLabel,
          },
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

      {/* Approved Report Hero & Studio Launcher (always reachable on الرئيسية for executives) */}
      {approvedList.data && approvedList.data.length === 0 && role === 'executive' && (
        <section className="inst-panel">
          <Status>{t('لا توجد تقارير معتمدة تجريبياً.', 'No approved demonstration reports available yet.')}</Status>
        </section>
      )}

      {/* Executive KPI Strip — strictly deterministic, zero fabricated metrics */}
      {periodMetrics && (
        <section aria-label={t('مؤشرات لقطة الأدلة', 'Evidence snapshot indicators')} className="inst-kpi-grid">
          <ExecutiveKpiCard
            label={t('الإشغال المرجّح', 'Weighted Occupancy')}
            value={pct(periodMetrics.period.occupancy_pct)}
            subtitle={`${val(periodMetrics.period.occupied_bed_days)} ${t('من', 'of')} ${val(periodMetrics.period.bed_days)} ${t('يوم سرير', 'bed-days')}`}
            tone="teal"
            statusLabel={snapshot ? t('معتمد', 'Approved') : t('تشغيل محلي', 'Local run')}
            statusKind={snapshot ? 'ok' : 'neutral'}
            provenance={snapshot ? `${t('لقطة', 'Snapshot')} ${report!.report_id.slice(0, 8)}/v${report!.version}` : `${t('تشغيل', 'Run')} ${activeRun?.id.slice(0, 8)}`}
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
            label={t('مؤشرات تتطلب المتابعة', 'Items Requiring Attention')}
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

      {/* Visual Analytics Row: Trend & Facility Comparison (only when real approved snapshot data exists) */}
      {snapshot && (
        <div className="inst-grid-2">
          <div className="inst-panel">
            <div className="inst-panel-head">
              <h2>{t('الأداء اليومي والمقارنة التاريخية', 'Daily Trend & Historical Comparison')}</h2>
              <button type="button" className="text-button" onClick={onOpenCapacityLens}>
                {t('تحليل السعة والفترات', 'Capacity & Period Comparison')} <Icon name="left" />
              </button>
            </div>
            <OccupancyTrend key={versionKey(report!)} points={trendPoints} />
          </div>
          <div className="inst-panel">
            <div className="inst-panel-head">
              <h2>{t('مقارنة المنشآت ضمن النطاق', 'Facility Comparison in Scope')}</h2>
              <span className="inst-pill neutral">{num(facilityGroups.length)} {t('منشآت', 'facilities')}</span>
            </div>
            <FacilityComparison groups={facilityGroups} />
          </div>
        </div>
      )}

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

      {/* Significant Institutional Findings Summary + Approved Reports & Official Studio */}
      <div className="inst-grid-2">
        <section className="inst-panel" aria-label={t('ملخص الملاحظات المؤسسية', 'Institutional Findings Summary')}>
          <div className="inst-panel-head">
            <h2>{t('تصنيفات الملاحظات والمتابعة', 'Institutional Findings & Follow-up')}</h2>
            <button type="button" className="text-button" onClick={() => onNavigate('reporting', 'findings')}>
              {t('فتح لوحة المتابعة', 'Open Findings Board')} <Icon name="left" />
            </button>
          </div>
          <p className="muted">
            {t(
              'تصنيف الملاحظات المؤسسية الأربع معتمد هيكلياً (السلبيات العاجلة، المزمنة، الهامة غير العاجلة، والإيجابيات) وتُفعل دورة الردود من المستشفيات في المرحلة C3.',
              'The 4 institutional finding categories (Urgent Negative, Chronic, Important Non-Urgent, Positive) are structured; full clarification workflows activate in Checkpoint C3.',
            )}
          </p>
          <div className="inst-kpi-foot">
            <span className="inst-pill neutral">
              {t('تنبيهات اللقطة الحالية:', 'Current snapshot alerts:')} {num(alertCount)}
            </span>
            <button
              type="button"
              className="text-button"
              onClick={() => onOpenCopilot(locale === 'ar' ? 'اعرض التقارير المعتمدة' : 'Show approved reports')}
            >
              <Icon name="copilot" /> {t('اسأل المساعد عن النتائج', 'Ask Copilot about findings')}
            </button>
          </div>
        </section>

        <section className="inst-panel" aria-label={t('التقارير الرسمية المعتمدة', 'Approved Official Reports')}>
          <div className="inst-panel-head">
            <h2>{t('التقارير المعتمدة المتاحة', 'Available Approved Reports')}</h2>
            <button type="button" className="text-button" onClick={() => onNavigate('reporting', 'reports')}>
              {t('كل التقارير والإصدارات', 'All Reports & Versions')} <Icon name="left" />
            </button>
          </div>

          {approvedList.loading && <Status>{t('جارٍ تحميل التقارير المعتمدة…', 'Loading approved reports…')}</Status>}

          {approvedList.data && approvedList.data.length > 0 && report && (
            <>
              <label className="field">
                {t('نسخة التقرير المعتمد', 'Approved report version')}
                <select
                  dir="ltr"
                  value={versionKey(chosenVersion!)}
                  onChange={e => setSelectedReportKey(e.target.value)}
                >
                  {approvedList.data.map(item => (
                    <option key={versionKey(item)} value={versionKey(item)}>
                      {item.report_id.slice(0, 8)} / v{item.version} · {item.created_at.slice(0, 10)}
                    </option>
                  ))}
                </select>
              </label>
              <div className="actions">
                <ReportingStudio report={report} />
                <a className="button secondary" href={reportPath(report) + '/export/pdf'} download>
                  {t('تنزيل PDF', 'Download PDF')}
                </a>
                <a className="button secondary" href={reportPath(report) + '/export/xlsx'} download>
                  {t('تنزيل Excel', 'Download Excel')}
                </a>
              </div>
              <p className="muted">
                <Dates scope={report.snapshot.run.scope} /> · <bdi>{report.report_id.slice(0, 8)} / v{report.version}</bdi>
              </p>
            </>
          )}

          {approvedList.data && approvedList.data.length === 0 && (
            <p className="muted">
              {t(
                'لم يُعتمد أي تقرير بعد. أنشئ مسودة وأرسلها للمراجعة المستقلة من مساحة التقارير والمتابعة.',
                'No approved report yet. Create a draft and submit it for independent review in Reporting & Follow-up.',
              )}
            </p>
          )}
        </section>
      </div>

      {/* Facility Submission & Evidence Breakdown (when approved snapshot exists) */}
      {snapshot && (
        <section className="inst-panel">
          <details>
            <summary>{t('بيانات المنشآت وسطور المصدر', 'Facility Breakdown & Source Lines')}</summary>
            <Table
              label={t('مقارنة الوحدات', 'Unit comparison')}
              headers={
                locale === 'en'
                  ? ['Facility', 'Available Bed-Days', 'Occupied Bed-Days', 'Occupancy', 'Completeness', 'Evidence']
                  : ['المنشأة', 'أيام الأسرة', 'أيام الأسرة المشغولة', 'الإشغال', 'الاكتمال', 'سطور المصدر']
              }
            >
              {facilityGroups.map(group => (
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
