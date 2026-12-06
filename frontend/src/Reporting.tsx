import { ReportingStudio } from './ReportingStudio'
import type { ReactNode } from 'react'
import { useCallback, useState } from 'react'
import { explainError } from './api'
import type { RunSummary } from './api'
import { alertLabel, createReport, getReport, listReports, reportPath, reviewReport, stateLabel, submitReport } from './governanceApi'
import type { Group, Report, User, Version } from './governanceApi'
import { dateTime, Dates, Failure, Icon, IssueTable, n, pct, Status, Table, valueText } from './ui'
import { FacilityComparison, OccupancyTrend } from './ReportCharts'
import { useResource } from './useResource'

const versionKey = (version: Pick<Version,"report_id"|"version">) => `${version.report_id}/${version.version}`

export function SummaryCards({ group }: { group: Group }) {
  const { metrics } = group
  return <section className="metrics" aria-label="مؤشرات لقطة الأدلة">
    <article className="metric panel"><span className="icon-box"><Icon name="activity"/></span>
      <h2>الإشغال المرجّح</h2><p className="metric-value">{pct(metrics.period.occupancy_pct)}</p>
      <p>{valueText(metrics.period.occupied_bed_days)} من {valueText(metrics.period.bed_days)} يوم سرير</p></article>
    <article className="metric panel"><span className="icon-box"><Icon name="check"/></span>
      <h2>اكتمال البيانات</h2><p className="metric-value">{pct(metrics.completeness_pct)}</p>
      <p>{n(metrics.valid_unit_days)} من {n(metrics.expected_unit_days)} يوم وحدة</p></article>
    <article className="metric panel"><span className="icon-box gold"><Icon name="overview"/></span>
      <h2>أيام الأسرة المتاحة</h2><p className="metric-value">{valueText(metrics.period.bed_days)}</p></article>
    <article className="metric panel"><span className="icon-box"><Icon name="calendar"/></span>
      <h2>أيام الأسرة المشغولة</h2><p className="metric-value">{valueText(metrics.period.occupied_bed_days)}</p></article>
  </section>
}

function EvidenceRow({ group }: { group: Group }) {
  const { period, completeness_pct } = group.metrics
  return <tr><td><bdi>{group.key}</bdi></td><td>{valueText(period.bed_days)}</td>
    <td>{valueText(period.occupied_bed_days)}</td>
    <td>{pct(period.occupancy_pct)}
      {period.occupancy_pct !== null && <progress className="mini-progress" value={period.occupancy_pct} max={100}
        aria-label={`الإشغال في ${group.key}`}/>}</td>
    <td>{pct(completeness_pct)}</td>
    <td><details><summary>{n(group.source_lines.length)} سطر</summary><bdi>{group.source_lines.join(', ') || '—'}</bdi></details></td></tr>
}

function ReportHeader({ report, selector }: { report?: Report; selector?: ReactNode }) {
  return <section className="panel detail-panel form-stack executive-hero">
      <div className="report-heading">{selector}{report && <><div><h2>تقرير السعة والإشغال التنفيذي</h2>
        <p><Dates scope={report.snapshot.run.scope}/></p></div>
        <span className="state-badge" data-state={report.status}>{stateLabel[report.status]} · الإصدار {n(report.version)}</span></>}</div>
      {report && <><p>{report.snapshot.run.scope.expected_units.map(unit => <bdi key={unit} className="unit-chip">{unit}</bdi>)}</p>
      <div className="actions">{report.status==="APPROVED"&&<ReportingStudio report={report}/>}<a className="button secondary" href={reportPath(report) + '/export/pdf'} download>تنزيل PDF</a>
        <a className="button secondary" href={reportPath(report) + '/export/xlsx'} download>تنزيل Excel</a></div>
      <details className="report-source"><summary>مرجع التقرير والتشغيل</summary>
        <div className="provenance muted"><span>المؤلف <bdi>{report.author_id}</bdi></span><span>التقرير <bdi>{report.report_id}</bdi></span>
          <span>التشغيل <bdi>{report.run_id}</bdi></span><span>{dateTime(report.created_at)}</span></div>
      </details></>}
    </section>
}

export function ReportEvidence({ report, executive = false }: { report: Report; executive?: boolean }) {
  const snapshot = report.snapshot
  const headers = ['المجموعة', 'أيام الأسرة', 'أيام الأسرة المشغولة', 'الإشغال', 'الاكتمال', 'الدليل']
  const timeline = <section className="panel detail-panel review-trail"><h2>سجل قرارات المراجعة</h2>
      <ol className="timeline" aria-label="مسار التقرير"><li><strong>إنشاء النسخة</strong><time>{dateTime(report.created_at)}</time></li>
        {report.decisions.map((decision, index) => <li key={index}><strong>{stateLabel[decision.status]}</strong><time>{dateTime(decision.at)}</time></li>)}</ol>
      {report.decisions.length > 0 && <details open={!executive}><summary>تفاصيل قرارات المراجعة</summary><Table label="قرارات المراجعة" headers={['الحالة', 'الوقت', 'صاحب الإجراء', 'التعليق']}>
        {report.decisions.map((item, index) => <tr key={item.at + index}><td>{stateLabel[item.status]}</td>
          <td>{dateTime(item.at)}</td><td><bdi>{item.actor}</bdi></td><td className="break-text">{item.comment ?? '—'}</td></tr>)}
      </Table></details>}
    </section>
  return <>
    {!executive && <ReportHeader report={report}/>}
    {!executive && timeline}
    <SummaryCards group={snapshot.period}/>
    <div className="chart-grid"><OccupancyTrend key={versionKey(report)} points={snapshot.trend.map(group => ({ day: group.start, rate: group.metrics.period.occupancy_pct }))}/>
      <FacilityComparison groups={snapshot.facilities}/></div>
    <section className="panel detail-panel form-stack"><h2>الجودة والتنبيهات عند إنشاء النسخة</h2>
      <p>أيام وحدات بلا سجل صالح {n(snapshot.gaps.length)}</p><IssueTable items={snapshot.issues}/>
      {snapshot.alerts.length === 0 ? <p className="muted">لا توجد تنبيهات في اللقطة.</p> : <ul>
        {snapshot.alerts.map(alert => <li key={alert.id}>{alertLabel[alert.code]} · <bdi>{alert.id.slice(0, 8)}</bdi></li>)}</ul>}
    </section>
    <section className="panel detail-panel"><details><summary>بيانات المنشآت وسطور المصدر</summary>
      <Table label="مقارنة الوحدات" headers={headers}>{snapshot.facilities.map(group => <EvidenceRow group={group} key={group.key}/>)}</Table></details>
    </section>
    <section className="panel detail-panel form-stack">
      <details open={!executive && snapshot.trend.length < 10}><summary>جدول الاتجاه اليومي</summary>
      <Table label="الاتجاه اليومي" headers={headers}>{snapshot.trend.map(group => <EvidenceRow group={group} key={group.key}/>)}</Table>
    </details></section>
    <section className="panel detail-panel form-stack"><h2>حدود الاستخدام والمتابعة</h2>
      <ul>{[...snapshot.limitations, ...snapshot.follow_up].map(text => <li key={text}>{text}</li>)}</ul>
      <details><summary>إصدارات التعريفات وبصمة الأدلة</summary>
        <p className="muted break-text"><bdi>{report.evidence_sha256}</bdi></p>
        <ul>{snapshot.definitions.map(item => <li key={item.id}>{item.label_ar} · <bdi>{item.id} {item.version}</bdi></li>)}</ul>
      </details>
    </section>

    {executive && timeline}
  </>
}

export function Reporting({ user, queue, runs, currentRun, initialVersion }: {
  user: User; queue: boolean; runs: RunSummary[]; currentRun?: string; initialVersion?: Pick<Version,"report_id"|"version">
}) {
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<Pick<Version,"report_id"|"version">|undefined>(initialVersion)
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
      setNotice(`حُفظ الإجراء · ${stateLabel[updated.status]}`)
    } catch (failure) {
      setError(explainError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <>
    {authoring && <section className="panel detail-panel report-heading">
      <label className="field">التشغيل الذي يستند إليه التقرير
        <select value={runId} onChange={event => setRunId(event.target.value)} dir="ltr">
          <option value="">اختر تشغيلاً</option>
          {runId && !runs.some(run => run.id === runId) && <option value={runId}>{runId}</option>}
          {runs.map(run => <option key={run.id} value={run.id}>{run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}</option>)}
        </select>
      </label>
      <div className="actions"><button className="button primary" disabled={!runId || busy}
        onClick={() => void change(() => createReport(runId))}>إنشاء مسودة</button>
        {canRevise && report && <button className="button secondary" disabled={!runId || busy}
          onClick={() => void change(() => createReport(runId, report))}>إنشاء إصدار جديد</button>}</div>
    </section>}
    {error && <Failure>{error}</Failure>}
    {notice && <p className="notice success" role="status">{notice}</p>}
    {busy && <Status>جارٍ حفظ الإجراء…</Status>}
    {versions.loading && <Status>جارٍ تحميل التقارير…</Status>}
    {versions.error && <Failure retry={versions.retry}>{versions.error}</Failure>}
    {versions.data?.length === 0 && <Status>{queue ? 'لا توجد تقارير بانتظار المراجعة.' : 'لا توجد تقارير متاحة.'}</Status>}
    {!!versions.data?.length && <section className="panel detail-panel">
      <Table label={queue ? 'قائمة المراجعة' : 'التقارير'} headers={['التقرير', 'النسخة', 'الحالة', 'وقت الإنشاء', 'عرض']}>
        {versions.data.map(version => <tr key={versionKey(version)}><td><bdi>{version.report_id.slice(0, 8)}</bdi></td>
          <td>{n(version.version)}</td><td><span className="state-badge" data-state={version.status}>{stateLabel[version.status]}</span></td><td>{dateTime(version.created_at)}</td>
          <td><button className="button secondary" aria-pressed={selected && versionKey(selected) === versionKey(version)}
            disabled={busy} onClick={() => pick(version)}>عرض الأدلة</button></td></tr>)}
      </Table>
    </section>}
    {versions.data && (offset > 0 || versions.data.length >= 30) && <div className="actions">
      <button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>السابق</button>
      <button className="button secondary" disabled={versions.data.length < 30} onClick={() => setOffset(offset + 30)}>التالي</button>
    </div>}
    {details.loading && <Status>جارٍ تحميل الأدلة…</Status>}
    {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
    {report && <>
      {own && authoring && report.status === 'DRAFT' && <div className="actions">
        <button className="button primary" disabled={busy} onClick={() => void change(() => submitReport(report))}>إرسال للمراجعة</button>
      </div>}
      {mayReview && <section className="panel detail-panel form-stack">
        <label className="field">تعليق المراجعة<textarea rows={3} maxLength={1000} value={comment}
          onChange={event => setComment(event.target.value)}/></label>
        {blocked && <p className="muted">توجد مشاكل تمنع الاعتماد · <bdi>{Object.entries(report.blocking).map(([rule, count]) => `${rule} (${count})`).join(' / ')}</bdi></p>}
        <div className="actions"><button className="button primary" disabled={busy || blocked}
          onClick={() => void change(() => reviewReport(report, 'approve', comment))}>اعتماد التقرير</button>
          <button className="button secondary" disabled={busy || !comment.trim()}
            onClick={() => void change(() => reviewReport(report, 'changes', comment))}>طلب تعديلات</button></div>
      </section>}
      <ReportEvidence report={report}/>
    </>}
  </>
}

const approvedReports = (signal: AbortSignal) => listReports(signal, 'APPROVED')
export function ExecutiveDashboard() {
  const versions = useResource(approvedReports)
  const [selected, setSelected] = useState('')
  const latest = versions.data?.find(version => versionKey(version) === selected) ?? versions.data?.[0]
  const load = useCallback((signal: AbortSignal) => {
    if (!latest) return Promise.reject(new Error('No approved reports'))
    return getReport(latest, signal)
  }, [latest])
  const report = useResource(latest ? load : null)
  if (versions.loading) return <Status>جارٍ تحميل التقارير المعتمدة…</Status>
  if (versions.error) return <Failure retry={versions.retry}>{versions.error}</Failure>
  if (!latest) return <Status>لا توجد تقارير معتمدة تجريبياً.</Status>
  return <><ReportHeader report={report.data} selector={<label className="report-select field">نسخة التقرير المعتمد
    <select value={versionKey(latest)} onChange={event => setSelected(event.target.value)}>
      {versions.data?.map(version => <option key={versionKey(version)} value={versionKey(version)}>
        {dateTime(version.created_at)} · {version.report_id.slice(0, 8)} · الإصدار {n(version.version)}</option>)}</select></label>}/>
    {report.loading && <Status>جارٍ تحميل أدلة التقرير…</Status>}
    {report.error && <Failure retry={report.retry}>{report.error}</Failure>}
    {report.data && <ReportEvidence report={report.data} executive/>}</>
}
