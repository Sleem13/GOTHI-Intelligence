import { useCallback, useRef, useState } from 'react'
import { createDemo, explainError, getRun, listRuns } from './api'
import type { Run } from './api'
import { Dashboard } from './Dashboard'
import { ImportView } from './ImportView'
import { QualityView } from './QualityView'
import { Dates, Failure, Icon, Pagination, Status } from './ui'
import { useResource } from './useResource'

const views = {
  overview: { label: 'لوحة السعة', description: 'مؤشرات الأسرة والإشغال واكتمال البيانات ضمن النطاق المحدد.' },
  import: { label: 'استيراد البيانات', description: 'حدد النطاق وطابق الأعمدة لمعاينة ملف اصطناعي قبل تحليله.' },
  quality: { label: 'جودة البيانات', description: 'راجع أدلة التحقق والسجلات الصالحة وأيام الوحدات الناقصة.' },
}
type View = keyof typeof views

export function App() {
  const content = useRef<HTMLElement>(null)
  const [view, setView] = useState<View>('overview')
  const [selection, setSelection] = useState<string>()
  const [offset, setOffset] = useState(0)
  const [creating, setCreating] = useState(false)
  const [actionError, setActionError] = useState<string>()
  const loadHistory = useCallback((signal: AbortSignal) => listRuns(offset, signal), [offset])
  const history = useResource(loadHistory)
  const id = selection ?? history.data?.items[0]?.id
  const loadRun = useCallback((signal: AbortSignal) => getRun(id ?? '', signal), [id])
  const details = useResource(id && view !== 'import' ? loadRun : null)
  const page = history.data

  function navigate(next: View) {
    setActionError(undefined)
    setView(next)
    content.current?.scrollIntoView?.({ block: 'start' })
  }

  function onRun(run: Run) {
    setSelection(run.id)
    setOffset(0)
    history.retry()
    navigate('overview')
  }

  async function demo() {
    setCreating(true)
    setActionError(undefined)
    try {
      onRun(await createDemo())
    } catch (error) {
      setActionError(explainError(error))
    } finally {
      setCreating(false)
    }
  }

  return <div className="shell">
    <a href="#content" className="skip">انتقل إلى المحتوى</a>
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-icon"><Icon name="brand"/></span>
        <div><strong lang="en" dir="ltr">GOTHI Intelligence</strong><span>تحليل السعة والإشغال</span></div>
      </div>
      <nav aria-label="التنقل الرئيسي">
        {(Object.keys(views) as View[]).map(key => <button key={key} onClick={() => navigate(key)}
          aria-current={view === key ? 'page' : undefined}><Icon name={key}/>{views[key].label}</button>)}
      </nav>
      <div className="sidebar-footer"><Icon name="flask"/> إثبات قيمة محلي</div>
    </aside>

    <main ref={content} id="content" tabIndex={-1}>
      <div className="topline">
        <span className="watermark"><Icon name="flask"/> بيانات اصطناعية فقط</span>
      </div>
      <div className="main-content">
        <header className="intro">
          <div><h1>{views[view].label}</h1><p>{views[view].description}</p></div>
          {view === 'overview' && <button className="button primary" onClick={() => void demo()} disabled={creating}>
            <Icon name="plus"/> تشغيل العرض الاصطناعي
          </button>}
        </header>
        {view === 'import' ? <ImportView onRun={onRun}/> : <>
          {page && page.total > 0 && <section className="history" aria-label="التشغيلات المحفوظة">
            <label className="field">التشغيل المحفوظ
              <select dir="ltr" value={id ?? ''} onChange={event => setSelection(event.target.value)}>
                {id && !page.items.some(run => run.id === id) && <option value={id}>{id}</option>}
                {page.items.map(run => <option key={run.id} value={run.id}>
                  {run.source.kind.toUpperCase()} · {run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}
                </option>)}
              </select>
            </label>
            <Pagination label="صفحات التشغيلات" page={page} change={next => { setSelection(id); setOffset(next) }}/>
          </section>}
          {creating && <Status>جارٍ إنشاء التشغيل الاصطناعي…</Status>}
          {actionError && <Failure retry={() => void demo()}>{actionError}</Failure>}
          {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
          {(details.loading || (history.loading && !id)) && <Status>جارٍ تحميل التشغيلات…</Status>}
          {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
          {!id && page?.total === 0 && !creating && <section className="panel empty">
            <span className="icon-box"><Icon name="overview"/></span>
            <h2>لا توجد تشغيلات محفوظة</h2>
            <p>شغّل العرض الاصطناعي أو استورد ملفاً اصطناعياً لبدء التحليل.</p>
            <button className="button secondary" onClick={() => navigate(view === 'quality' ? 'overview' : 'import')}>
              {view === 'quality' ? 'فتح لوحة السعة' : 'استيراد ملف'}
            </button>
          </section>}
          {details.data && (view === 'overview'
            ? <Dashboard run={details.data} openQuality={() => navigate('quality')}/>
            : <div className="quality-content">
                <div className="quality-scope"><Icon name="calendar"/> الفترة <Dates scope={details.data.scope}/></div>
                <QualityView key={details.data.id} run={details.data}/>
              </div>)}
        </>}
      </div>
    </main>
  </div>
}
