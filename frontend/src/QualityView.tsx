import { useCallback, useState } from 'react'
import { getGaps, getIssues, getRows } from './api'
import type { Page, Run } from './api'
import { useLocale } from './i18n'
import { Failure, Icon, IssueTable, Pagination, Status, Table } from './ui'
import { useResource } from './useResource'

type View = 'issues' | 'gaps' | 'rows'

function Evidence<T>({ runId, loader, label, render }: {
  runId: string
  loader: (id: string, offset: number, signal: AbortSignal) => Promise<Page<T>>
  label: string
  render: (items: T[]) => React.ReactNode
}) {
  const { t } = useLocale()
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => loader(runId, offset, signal), [loader, offset, runId])
  const result = useResource(load)
  if (result.loading) return <Status>{t('جارٍ تحميل الأدلة…', 'Loading evidence…')}</Status>
  if (result.error) return <Failure retry={result.retry}>{result.error}</Failure>
  if (!result.data) return null
  return <>
    {render(result.data.items)}
    <Pagination label={t('صفحات ', 'Pages: ') + label} page={result.data} change={setOffset}/>
  </>
}

export function QualityView({ run }: { run: Run }) {
  const { locale, t, num } = useLocale()
  const views: Record<View, string> = {
    issues: t('مشاكل التحقق', 'Validation Issues'),
    gaps: t('أيام الوحدات الناقصة', 'Missing / Invalid Unit-Days'),
    rows: t('السجلات الصالحة', 'Valid Records'),
  }
  const [view, setView] = useState<View>('issues')
  const { quality } = run
  return <>
    <section className="panel detail-panel quality-summary" aria-label={t('ملخص التحقق', 'Validation summary')}>
      <div className="panel-heading"><h2>{t('ملخص التحقق', 'Validation Summary')}</h2><Icon name="quality"/></div>
      <dl className="summary">
        <div><dt>{t('سجلات الإدخال', 'Input rows')}</dt><dd>{num(quality.input_rows)}</dd></div>
        <div><dt>{t('السجلات الصالحة', 'Valid rows')}</dt><dd>{num(quality.valid_rows)}</dd></div>
        <div><dt>{t('السجلات المعزولة', 'Quarantined rows')}</dt><dd>{num(quality.quarantined_rows)}</dd></div>
        <div><dt>{t('أيام الوحدات دون سجل صالح', 'Unit-days without valid record')}</dt><dd>{num(run.metrics.expected_unit_days - run.metrics.valid_unit_days)}</dd></div>
      </dl>
    </section>
    <section className="panel" aria-label={t('أدلة جودة البيانات', 'Data quality evidence')}>
      <div className="view-switch" role="group" aria-label={t('نوع الأدلة', 'Evidence type')}>
        {(Object.keys(views) as View[]).map(key => (
          <button key={key} aria-pressed={view === key} onClick={() => setView(key)}>{views[key]}</button>
        ))}
      </div>
      {view === 'issues' && <Evidence key="issues" runId={run.id} loader={getIssues} label={views.issues}
        render={items => <IssueTable items={items}/>}/>}
      {view === 'gaps' && <Evidence key="gaps" runId={run.id} loader={getGaps} label={views.gaps} render={items =>
        items.length ? <Table label={views.gaps} headers={locale === 'en' ? ['Unit', 'Date', 'Status'] : ['الوحدة', 'التاريخ', 'الحالة']}>
          {items.map(item => <tr key={item.unit + item.day}><td><bdi>{item.unit}</bdi></td>
            <td><bdi>{item.day}</bdi></td><td><span className="quality-chip">{item.status === 'missing' ? t('مفقود', 'Missing') : t('غير صالح', 'Invalid')}</span></td></tr>)}
        </Table> : <Status>{t('لا توجد وحدات أو أيام ناقصة في النطاق.', 'No missing or invalid unit-days in scope.')}</Status>}/>}
      {view === 'rows' && <Evidence key="rows" runId={run.id} loader={getRows} label={views.rows} render={items =>
        items.length ? <Table label={views.rows} headers={locale === 'en' ? ['Source Line', 'Unit', 'Date', 'Beds', 'Occupied'] : ['سطر المصدر', 'الوحدة', 'التاريخ', 'الأسرة', 'الأسرة المشغولة']}>
          {items.map(item => <tr key={item.line}><td>{num(item.line)}</td><td><bdi>{item.unit}</bdi></td>
            <td><bdi>{item.day}</bdi></td><td>{num(item.beds)}</td><td>{num(item.occupied)}</td></tr>)}
        </Table> : <Status>{t('لا توجد سجلات صالحة.', 'No valid records.')}</Status>}/>}
    </section>
  </>
}
