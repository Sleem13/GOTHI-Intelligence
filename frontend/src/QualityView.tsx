import { useCallback, useState } from 'react'
import { getGaps, getIssues, getRows } from './api'
import type { Page, Run } from './api'
import { Failure, Icon, IssueTable, n, Pagination, Status, Table } from './ui'
import { useResource } from './useResource'

const views = { issues: 'مشاكل التحقق', gaps: 'أيام الوحدات الناقصة', rows: 'السجلات الصالحة' }
type View = keyof typeof views

function Evidence<T>({ runId, loader, label, render }: {
  runId: string
  loader: (id: string, offset: number, signal: AbortSignal) => Promise<Page<T>>
  label: string
  render: (items: T[]) => React.ReactNode
}) {
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => loader(runId, offset, signal), [loader, offset, runId])
  const result = useResource(load)
  if (result.loading) return <Status>جارٍ تحميل الأدلة…</Status>
  if (result.error) return <Failure retry={result.retry}>{result.error}</Failure>
  if (!result.data) return null
  return <>
    {render(result.data.items)}
    <Pagination label={'صفحات ' + label} page={result.data} change={setOffset}/>
  </>
}

export function QualityView({ run }: { run: Run }) {
  const [view, setView] = useState<View>('issues')
  const { quality } = run
  return <>
    <section className="panel detail-panel quality-summary" aria-label="ملخص التحقق">
      <div className="panel-heading"><h2>ملخص التحقق</h2><Icon name="quality"/></div>
      <dl className="summary">
        <div><dt>سجلات الإدخال</dt><dd>{n(quality.input_rows)}</dd></div>
        <div><dt>السجلات الصالحة</dt><dd>{n(quality.valid_rows)}</dd></div>
        <div><dt>السجلات المعزولة</dt><dd>{n(quality.quarantined_rows)}</dd></div>
        <div><dt>أيام الوحدات دون سجل صالح</dt><dd>{n(run.metrics.expected_unit_days - run.metrics.valid_unit_days)}</dd></div>
      </dl>
    </section>
    <section className="panel" aria-label="أدلة جودة البيانات">
      <div className="view-switch" role="group" aria-label="نوع الأدلة">
        {(Object.keys(views) as View[]).map(key => (
          <button key={key} aria-pressed={view === key} onClick={() => setView(key)}>{views[key]}</button>
        ))}
      </div>
      {view === 'issues' && <Evidence key="issues" runId={run.id} loader={getIssues} label={views.issues}
        render={items => <IssueTable items={items}/>}/>}
      {view === 'gaps' && <Evidence key="gaps" runId={run.id} loader={getGaps} label={views.gaps} render={items =>
        items.length ? <Table label={views.gaps} headers={['الوحدة', 'التاريخ', 'الحالة']}>
          {items.map(item => <tr key={item.unit + item.day}><td><bdi>{item.unit}</bdi></td>
            <td><bdi>{item.day}</bdi></td><td><span className="quality-chip">{item.status === 'missing' ? 'مفقود' : 'غير صالح'}</span></td></tr>)}
        </Table> : <Status>لا توجد وحدات أو أيام ناقصة في النطاق.</Status>}/>}
      {view === 'rows' && <Evidence key="rows" runId={run.id} loader={getRows} label={views.rows} render={items =>
        items.length ? <Table label={views.rows} headers={['سطر المصدر', 'الوحدة', 'التاريخ', 'الأسرة', 'الأسرة المشغولة']}>
          {items.map(item => <tr key={item.line}><td>{n(item.line)}</td><td><bdi>{item.unit}</bdi></td>
            <td><bdi>{item.day}</bdi></td><td>{n(item.beds)}</td><td>{n(item.occupied)}</td></tr>)}
        </Table> : <Status>لا توجد سجلات صالحة.</Status>}/>}
    </section>
  </>
}
