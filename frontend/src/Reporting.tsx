import { ReportingStudio } from './ReportingStudio'
import type { ReactNode } from 'react'
import { useCallback, useState } from 'react'
import { explainError } from './api'
import type { RunSummary } from './api'
import { alertLabel, createReport, getReport, listReports, reportPath, reviewReport, stateLabel, submitReport } from './governanceApi'
import type { Group, Report, User, Version } from './governanceApi'
import { useLocale } from './i18n'
import { Dates, Failure, Icon, IssueTable, Status, Table } from './ui'
import { FacilityComparison, OccupancyTrend } from './ReportCharts'
import { useResource } from './useResource'

const versionKey = (version: Pick<Version, 'report_id' | 'version'>) => `${version.report_id}/${version.version}`
const stateLabelEn: Record<string, string> = {
  DRAFT: 'Draft',
  SUBMITTED: 'Submitted for Review',
  CHANGES_REQUESTED: 'Changes Requested',
  APPROVED: 'Approved (Local Demo)',
  SUPERSEDED: 'Superseded',
}
const alertLabelEn: Record<string, string> = {
  missing_submission: 'Missing unit submission',
  invalid_records: 'Quarantined invalid records',
  occupancy_threshold: 'Occupancy threshold exceeded',
  operational_change: 'Daily occupancy change',
}

export function SummaryCards({ group }: { group: Group }) {
  const { t, num, pct, val } = useLocale()
  const { metrics } = group
  return <section className="metrics" aria-label={t('مؤشرات لقطة الأدلة', 'Evidence snapshot indicators')}>
    <article className="metric panel"><span className="icon-box"><Icon name="activity"/></span>
      <h2>{t('الإشغال المرجّح', 'Weighted Occupancy')}</h2><p className="metric-value">{pct(metrics.period.occupancy_pct)}</p>
      <p>{val(metrics.period.occupied_bed_days)} {t('من', 'of')} {val(metrics.period.bed_days)} {t('يوم سرير', 'bed-days')}</p></article>
    <article className="metric panel"><span className="icon-box"><Icon name="check"/></span>
      <h2>{t('اكتمال البيانات', 'Data Completeness')}</h2><p className="metric-value">{pct(metrics.completeness_pct)}</p>
      <p>{num(metrics.valid_unit_days)} {t('من', 'of')} {num(metrics.expected_unit_days)} {t('يوم وحدة', 'unit-days')}</p></article>
    <article className="metric panel"><span className="icon-box gold"><Icon name="overview"/></span>
      <h2>{t('أيام الأسرة المتاحة', 'Available Bed-Days')}</h2><p className="metric-value">{val(metrics.period.bed_days)}</p></article>
    <article className="metric panel"><span className="icon-box"><Icon name="calendar"/></span>
      <h2>{t('أيام الأسرة المشغولة', 'Occupied Bed-Days')}</h2><p className="metric-value">{val(metrics.period.occupied_bed_days)}</p></article>
  </section>
}

function EvidenceRow({ group }: { group: Group }) {
  const { t, num, pct, val } = useLocale()
  const { period, completeness_pct } = group.metrics
  return <tr><td><bdi>{group.key}</bdi></td><td>{val(period.bed_days)}</td>
    <td>{val(period.occupied_bed_days)}</td>
    <td>{pct(period.occupancy_pct)}
      {period.occupancy_pct !== null && <progress className="mini-progress" value={period.occupancy_pct} max={100}
        aria-label={t(`الإشغال في ${group.key}`, `Occupancy for ${group.key}`)}/>}</td>
    <td>{pct(completeness_pct)}</td>
    <td><details><summary>{num(group.source_lines.length)} {t('سطر', 'rows')}</summary><bdi>{group.source_lines.join(', ') || '—'}</bdi></details></td></tr>
}

function ReportHeader({ report, selector }: { report?: Report; selector?: ReactNode }) {
  const { locale, t, num, dt } = useLocale()
  const stLabel = (s: Report['status']) => (locale === 'en' ? (stateLabelEn[s] ?? s) : stateLabel[s])
  return <section className="panel detail-panel form-stack executive-hero">
      <div className="report-heading">{selector}{report && <><div><h2>{t('تقرير السعة والإشغال التنفيذي', 'Executive Capacity & Occupancy Report')}</h2>
        <p><Dates scope={report.snapshot.run.scope}/></p></div>
        <span className="state-badge" data-state={report.status}>{stLabel(report.status)} · {t('الإصدار', 'Version')} {num(report.version)}</span></>}</div>
      {report && <><p>{report.snapshot.run.scope.expected_units.map(unit => <bdi key={unit} className="unit-chip">{unit}</bdi>)}</p>
      <div className="actions">{report.status === 'APPROVED' && <ReportingStudio report={report}/>}<a className="button secondary" href={reportPath(report) + '/export/pdf'} download>{t('تنزيل PDF', 'Download PDF')}</a>
        <a className="button secondary" href={reportPath(report) + '/export/xlsx'} download>{t('تنزيل Excel', 'Download Excel')}</a></div>
      <details className="report-source"><summary>{t('مرجع التقرير والتشغيل', 'Report & Run Provenance')}</summary>
        <div className="provenance muted"><span>{t('المؤلف', 'Author')} <bdi>{report.author_id}</bdi></span><span>{t('التقرير', 'Report')} <bdi>{report.report_id}</bdi></span>
          <span>{t('التشغيل', 'Run')} <bdi>{report.run_id}</bdi></span><span>{dt(report.created_at)}</span></div>
      </details></>}
    </section>
}

export function ReportEvidence({ report, executive = false }: { report: Report; executive?: boolean }) {
  const { locale, t, num, dt } = useLocale()
  const stLabel = (s: Report['status']) => (locale === 'en' ? (stateLabelEn[s] ?? s) : stateLabel[s])
  const snapshot = report.snapshot
  const headers = locale === 'en'
    ? ['Group', 'Available Bed-Days', 'Occupied Bed-Days', 'Occupancy', 'Completeness', 'Evidence']
    : ['المجموعة', 'أيام الأسرة', 'أيام الأسرة المشغولة', 'الإشغال', 'الاكتمال', 'الدليل']
  const timeline = <section className="panel detail-panel review-trail"><h2>{t('سجل قرارات المراجعة', 'Review Decision Trail')}</h2>
      <ol className="timeline" aria-label={t('مسار التقرير', 'Report lifecycle')}><li><strong>{t('إنشاء النسخة', 'Version created')}</strong><time>{dt(report.created_at)}</time></li>
        {report.decisions.map((decision, index) => <li key={index}><strong>{stLabel(decision.status)}</strong><time>{dt(decision.at)}</time></li>)}</ol>
      {report.decisions.length > 0 && <details open={!executive}><summary>{t('تفاصيل قرارات المراجعة', 'Review decision details')}</summary><Table label={t('قرارات المراجعة', 'Review decisions')} headers={locale === 'en' ? ['Status', 'Timestamp', 'Actor', 'Comment'] : ['الحالة', 'الوقت', 'صاحب الإجراء', 'التعليق']}>
        {report.decisions.map((item, index) => <tr key={item.at + index}><td>{stLabel(item.status)}</td>
          <td>{dt(item.at)}</td><td><bdi>{item.actor}</bdi></td><td className="break-text">{item.comment ?? '—'}</td></tr>)}
      </Table></details>}
    </section>
  return <>
    {!executive && <ReportHeader report={report}/>}
    {!executive && timeline}
    <SummaryCards group={snapshot.period}/>
    <div className="chart-grid"><OccupancyTrend key={versionKey(report)} points={snapshot.trend.map(group => ({ day: group.start, rate: group.metrics.period.occupancy_pct }))}/>
      <FacilityComparison groups={snapshot.facilities}/></div>
    <section className="panel detail-panel form-stack"><h2>{t('الجودة والتنبيهات عند إنشاء النسخة', 'Quality & Alerts at Snapshot Time')}</h2>
      <p>{t('أيام وحدات بلا سجل صالح', 'Unit-days without valid record')} {num(snapshot.gaps.length)}</p><IssueTable items={snapshot.issues}/>
      {snapshot.alerts.length === 0 ? <p className="muted">{t('لا توجد تنبيهات في اللقطة.', 'No alerts recorded in snapshot.')}</p> : <ul>
        {snapshot.alerts.map(alert => <li key={alert.id}>{locale === 'en' ? (alertLabelEn[alert.code] ?? alert.code) : alertLabel[alert.code]} · <bdi>{alert.id.slice(0, 8)}</bdi></li>)}</ul>}
    </section>
    <section className="panel detail-panel"><details><summary>{t('بيانات المنشآت وسطور المصدر', 'Facility Breakdown & Source Lines')}</summary>
      <Table label={t('مقارنة الوحدات', 'Facility Comparison')} headers={headers}>{snapshot.facilities.map(group => <EvidenceRow group={group} key={group.key}/>)}</Table></details>
    </section>
    <section className="panel detail-panel form-stack">
      <details open={!executive && snapshot.trend.length < 10}><summary>{t('جدول الاتجاه اليومي', 'Daily Trend Table')}</summary>
      <Table label={t('الاتجاه اليومي', 'Daily Trend')} headers={headers}>{snapshot.trend.map(group => <EvidenceRow group={group} key={group.key}/>)}</Table>
    </details></section>
    <section className="panel detail-panel form-stack"><h2>{t('حدود الاستخدام والمتابعة', 'Limitations & Follow-Up')}</h2>
      <ul>{[...snapshot.limitations, ...snapshot.follow_up].map(text => <li key={text}>{text}</li>)}</ul>
      <details><summary>{t('إصدارات التعريفات وبصمة الأدلة', 'KPI Definition Versions & Evidence SHA-256')}</summary>
        <p className="muted break-text"><bdi>{report.evidence_sha256}</bdi></p>
        <ul>{snapshot.definitions.map(item => <li key={item.id}>{locale === 'en' ? item.label_en : item.label_ar} · <bdi>{item.id} {item.version}</bdi></li>)}</ul>
      </details>
    </section>

    {executive && timeline}
  </>
}

export function Reporting({ user, queue, runs, currentRun, initialVersion }: {
  user: User; queue: boolean; runs: RunSummary[]; currentRun?: string; initialVersion?: Pick<Version, 'report_id' | 'version'>
}) {
  const { locale, t, num, dt } = useLocale()
  const stLabel = (s: Version['status']) => (locale === 'en' ? (stateLabelEn[s] ?? s) : stateLabel[s])
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<Pick<Version, 'report_id' | 'version'> | undefined>(initialVersion)
  const [runId, setRunId] = useState(currentRun ?? '')
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [notice, setNotice] = useState<string>()
  const list = useCallback((signal: AbortSignal) => listReports(signal, queue ? 'SUBMITTED' : undefined, offset), [queue, offset])
  const versions = useResource(list)
  const load = useCallback((signal: AbortSignal) => {
    if (!selected) return Promise.reject(new Error('No selection'))
    return getReport(selected, signal)
  }, [selected])
  const details = useResource(selected ? load : null)
  const authoring = !queue && (user.role === 'analyst' || user.role === 'admin')
  const report = details.data
  const own = report?.author_id === user.id
  const mayReview = report?.status === 'SUBMITTED' && !own && (user.role === 'reviewer' || user.role === 'admin')
  const canRevise = authoring && own && (report?.status === 'CHANGES_REQUESTED' || report?.status === 'APPROVED')
  const blocked = Object.keys(report?.blocking ?? {}).length > 0

  function pick(version: Version) {
    setSelected(version); setError(undefined); setNotice(undefined); setComment('')
  }

  async function change(operation: () => Promise<Version>) {
    setBusy(true); setError(undefined); setNotice(undefined)
    try {
      const updated = await operation()
      pick(updated); versions.retry()
      setNotice(`${t('حُفظ الإجراء', 'Action saved')} · ${stLabel(updated.status)}`)
    } catch (failure) {
      setError(explainError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <>
    {authoring && <section className="panel detail-panel report-heading">
      <label className="field">{t('التشغيل الذي يستند إليه التقرير', 'Source run for report')}
        <select value={runId} onChange={event => setRunId(event.target.value)} dir="ltr">
          <option value="">{t('اختر تشغيلاً', 'Select a run')}</option>
          {runId && !runs.some(run => run.id === runId) && <option value={runId}>{runId}</option>}
          {runs.map(run => <option key={run.id} value={run.id}>{run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}</option>)}
        </select>
      </label>
      <div className="actions"><button className="button primary" disabled={!runId || busy}
        onClick={() => void change(() => createReport(runId))}>{t('إنشاء مسودة', 'Create Draft')}</button>
        {canRevise && report && <button className="button secondary" disabled={!runId || busy}
          onClick={() => void change(() => createReport(runId, report))}>{t('إنشاء إصدار جديد', 'Create New Version')}</button>}</div>
    </section>}
    {error && <Failure>{error}</Failure>}
    {notice && <p className="notice success" role="status">{notice}</p>}
    {busy && <Status>{t('جارٍ حفظ الإجراء…', 'Saving action…')}</Status>}
    {versions.loading && <Status>{t('جارٍ تحميل التقارير…', 'Loading reports…')}</Status>}
    {versions.error && <Failure retry={versions.retry}>{versions.error}</Failure>}
    {versions.data?.length === 0 && <Status>{queue ? t('لا توجد تقارير بانتظار المراجعة.', 'No reports awaiting review.') : t('لا توجد تقارير متاحة.', 'No reports available.')}</Status>}
    {!!versions.data?.length && <section className="panel detail-panel">
      <Table label={queue ? t('قائمة المراجعة', 'Review Queue') : t('التقارير', 'Reports')} headers={locale === 'en' ? ['Report', 'Version', 'Status', 'Created At', 'View'] : ['التقرير', 'النسخة', 'الحالة', 'وقت الإنشاء', 'عرض']}>
        {versions.data.map(version => <tr key={versionKey(version)}><td><bdi>{version.report_id.slice(0, 8)}</bdi></td>
          <td>{num(version.version)}</td><td><span className="state-badge" data-state={version.status}>{stLabel(version.status)}</span></td><td>{dt(version.created_at)}</td>
          <td><button className="button secondary" aria-pressed={selected && versionKey(selected) === versionKey(version)}
            disabled={busy} onClick={() => pick(version)}>{t('عرض الأدلة', 'View Evidence')}</button></td></tr>)}
      </Table>
    </section>}
    {versions.data && (offset > 0 || versions.data.length >= 30) && <div className="actions">
      <button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>{t('السابق', 'Previous')}</button>
      <button className="button secondary" disabled={versions.data.length < 30} onClick={() => setOffset(offset + 30)}>{t('التالي', 'Next')}</button>
    </div>}
    {details.loading && <Status>{t('جارٍ تحميل الأدلة…', 'Loading evidence…')}</Status>}
    {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
    {report && <>
      {own && authoring && report.status === 'DRAFT' && <div className="actions">
        <button className="button primary" disabled={busy} onClick={() => void change(() => submitReport(report))}>{t('إرسال للمراجعة', 'Submit for Review')}</button>
      </div>}
      {mayReview && <section className="panel detail-panel form-stack">
        <label className="field">{t('تعليق المراجعة', 'Review comment')}<textarea rows={3} maxLength={1000} value={comment}
          onChange={event => setComment(event.target.value)}/></label>
        {blocked && <p className="muted">{t('توجد مشاكل تمنع الاعتماد', 'Blocking quality issues prevent approval')} · <bdi>{Object.entries(report.blocking).map(([rule, count]) => `${rule} (${count})`).join(' / ')}</bdi></p>}
        <div className="actions"><button className="button primary" disabled={busy || blocked}
          onClick={() => void change(() => reviewReport(report, 'approve', comment))}>{t('اعتماد التقرير', 'Approve Report')}</button>
          <button className="button secondary" disabled={busy || !comment.trim()}
            onClick={() => void change(() => reviewReport(report, 'changes', comment))}>{t('طلب تعديلات', 'Request Changes')}</button></div>
      </section>}
      <ReportEvidence report={report}/>
    </>}
  </>
}

const approvedReports = (signal: AbortSignal) => listReports(signal, 'APPROVED')
export function ExecutiveDashboard() {
  const { t, num, dt } = useLocale()
  const versions = useResource(approvedReports)
  const [selected, setSelected] = useState('')
  const latest = versions.data?.find(version => versionKey(version) === selected) ?? versions.data?.[0]
  const load = useCallback((signal: AbortSignal) => {
    if (!latest) return Promise.reject(new Error('No approved reports'))
    return getReport(latest, signal)
  }, [latest])
  const report = useResource(latest ? load : null)
  if (versions.loading) return <Status>{t('جارٍ تحميل التقارير المعتمدة…', 'Loading approved reports…')}</Status>
  if (versions.error) return <Failure retry={versions.retry}>{versions.error}</Failure>
  if (!latest) return <Status>{t('لا توجد تقارير معتمدة تجريبياً.', 'No locally approved reports yet.')}</Status>
  return <><ReportHeader report={report.data} selector={<label className="report-select field">{t('نسخة التقرير المعتمد', 'Approved Report Version')}
    <select value={versionKey(latest)} onChange={event => setSelected(event.target.value)}>
      {versions.data?.map(version => <option key={versionKey(version)} value={versionKey(version)}>
        {dt(version.created_at)} · {version.report_id.slice(0, 8)} · {t('الإصدار', 'Version')} {num(version.version)}</option>)}</select></label>}/>
    {report.loading && <Status>{t('جارٍ تحميل أدلة التقرير…', 'Loading report evidence…')}</Status>}
    {report.error && <Failure retry={report.retry}>{report.error}</Failure>}
    {report.data && <ReportEvidence report={report.data} executive/>}</>
}
