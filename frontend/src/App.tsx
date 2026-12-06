import { useCallback, useEffect, useRef, useState } from 'react'
import { createDemo, explainError, getRun, listRuns } from './api'
import type { Run } from './api'
import { Dashboard } from './Dashboard'
import { ImportView } from './ImportView'
import { QualityView } from './QualityView'
import { Administration, AlertsView, AuditView, RegistryView } from './Governance'
import { ExecutiveDashboard, Reporting } from './Reporting'
import { SessionGate } from './SessionGate'
import { Copilot } from './Copilot'
import { AgentControl } from './AgentControl'
import { roleLabel } from './governanceApi'
import type { Role, Session } from './governanceApi'
import { Dates, Failure, Icon, Pagination, Status } from './ui'
import { useResource } from './useResource'

const views = {
  overview: { label: 'لوحة السعة', icon: 'overview', description: 'مؤشرات الأسرة والإشغال واكتمال البيانات ضمن النطاق المحدد.' },
  import: { label: 'استيراد البيانات', title: 'مركز إدارة البيانات', icon: 'import', description: 'حدد النطاق وطابق الأعمدة لمعاينة ملف اصطناعي قبل تحليله.' },
  quality: { label: 'جودة البيانات', icon: 'quality', description: 'راجع أدلة التحقق والسجلات الصالحة وأيام الوحدات الناقصة.' },
  registry: { label: 'دليل المؤشرات', icon: 'activity', description: 'تعريفات المؤشرات وإصداراتها وطرق احتسابها.' },
  reports: { label: 'مركز التقارير', icon: 'calendar', description: 'التقارير المرتبطة بلقطات أدلة التشغيل.' },
  queue: { label: 'قائمة المراجعة', icon: 'check', description: 'التقارير التي تنتظر قرار المراجعة.' },
  alerts: { label: 'التنبيهات', icon: 'warning', description: 'راجع التنبيهات التشغيلية التجريبية وسجل الإقرار.' },
  audit: { label: 'سجل التدقيق', icon: 'quality', description: 'أحداث التشغيل والإجراءات الإدارية المسجلة محلياً.' },
  admin: { label: 'الإدارة', icon: 'overview', description: 'إدارة الحسابات المحلية وسياسة الحوكمة التجريبية.' },
  copilot: { label: 'المساعد الذكي', icon: 'activity', description: 'اطرح أسئلة على مؤشرات التشغيل واربط الإجابات بأدلتها.' },
  agentControl: { label: 'مركز الوكلاء', icon: 'check', description: 'راجع الوكلاء وسجل التنفيذ وحدود الوصول.' },
  about: { label: 'عن المشروع', icon: 'flask', description: 'إثبات قيمة محلي ببيانات اصطناعية.' },
} as const
type View = keyof typeof views
const all: Role[] = ['admin', 'analyst', 'reviewer', 'executive']
const staff: Role[] = ['admin', 'analyst', 'reviewer']
const editors: Role[] = ['admin', 'analyst']
const access: Record<View, Role[]> = {
  overview: all, import: editors, quality: staff, registry: all, reports: all,
  queue: ['admin', 'reviewer'], alerts: staff, audit: ['admin'], admin: ['admin'],
  copilot: all, agentControl: staff, about: all,
}
const navigationGroups: { label: string; views: View[] }[] = [
  { label: 'البيانات والمؤشرات', views: ['overview', 'import', 'quality', 'registry'] },
  { label: 'التقارير والمتابعة', views: ['reports', 'queue', 'alerts'] },
  { label: 'الذكاء والتحكم', views: ['copilot', 'agentControl', 'audit', 'admin', 'about'] },
]

export function App() {
  return <SessionGate>{(session, signOut) => <Workspace session={session} signOut={signOut}/>}</SessionGate>
}

export function Workspace({ session, signOut }: { session: Session; signOut: () => Promise<void> }) {
  const { user } = session
  const content = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const [view, setView] = useState<View>('overview')
  const [navOpen, setNavOpen] = useState(false)
  const currentView = useRef(view)
  const [selection, setSelection] = useState<string>()
  const [offset, setOffset] = useState(0)
  const [creating, setCreating] = useState(false)
  const [actionError, setActionError] = useState<string>()
  const [signOutError, setSignOutError] = useState<string>()
  const [signingOut, setSigningOut] = useState(false)
  const loadHistory = useCallback((signal: AbortSignal) => listRuns(offset, signal), [offset])
  const history = useResource(user.role === 'executive' ? null : loadHistory)
  const id = selection ?? history.data?.items[0]?.id
  const loadRun = useCallback((signal: AbortSignal) => getRun(id ?? '', signal), [id])
  const details = useResource(id && (view === 'overview' || view === 'quality') ? loadRun : null)
  const page = history.data
  const title = view === 'import' ? views.import.title : view === 'overview' && user.role === 'executive'
    ? 'اللوحة التنفيذية' : views[view].label

  useEffect(() => {
    if (currentView.current === view) return
    currentView.current = view
    heading.current?.focus({ preventScroll: true })
    content.current?.scrollIntoView?.({ block: 'start' })
  }, [view])

  function navigate(next: View) {
    setActionError(undefined)
    setView(next)
    setNavOpen(false)
    if (next === view && navOpen) heading.current?.focus()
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

  async function leave() {
    setSigningOut(true); setSignOutError(undefined)
    try { await signOut() } catch (error) { setSignOutError(explainError(error)) } finally { setSigningOut(false) }
  }

  return <div className="shell">
    <a href="#content" className="skip">انتقل إلى المحتوى</a>
    <aside className="sidebar" data-expanded={navOpen}>
      <div className="sidebar-header">
        <div className="brand">
          <span className="brand-icon"><Icon name="brand"/></span>
          <div><strong lang="en" dir="ltr">GOTHI Intelligence</strong><span>تحليل السعة والإشغال</span></div>
        </div>
        <button type="button" className="nav-toggle" aria-controls="workspace-nav" aria-expanded={navOpen}
          onClick={() => setNavOpen(open => !open)}><Icon name="menu"/> التنقل</button>
      </div>
      <nav aria-label="التنقل الرئيسي" id="workspace-nav">
        {navigationGroups.map(({ label, views: items }) => <div className="nav-section" key={label}>
          <span className="nav-label">{label}</span>
          {items.filter(key => access[key].includes(user.role)).map(key => <button key={key} onClick={() => navigate(key)}
            aria-current={view === key ? 'page' : undefined}><Icon name={views[key].icon}/>
            {key === 'overview' && user.role === 'executive' ? 'اللوحة التنفيذية' : views[key].label}</button>)}
        </div>)}
      </nav>
      <div className="sidebar-footer"><Icon name="flask"/> إثبات قيمة محلي</div>
    </aside>

    <main ref={content} id="content" tabIndex={-1}>
      <div className="topline">
        <div className="session-tools"><span><bdi>{user.username}</bdi> · {roleLabel[user.role]}</span>
          <button className="button secondary" disabled={signingOut} onClick={() => void leave()}>خروج</button></div>
        <span className="watermark"><Icon name="flask"/> بيانات اصطناعية فقط</span>
      </div>
      <div className="main-content">
        <header className="intro">
          <div><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{views[view].description}</p></div>
          {view === 'overview' && editors.includes(user.role) && <button className="button primary" onClick={() => void demo()} disabled={creating}>
            <Icon name="plus"/> تشغيل العرض الاصطناعي
          </button>}
        </header>
        {signOutError && <Failure>{signOutError}</Failure>}
        {view === 'import' && <ImportView onRun={onRun}/>}
        {view === 'registry' && <RegistryView/>}
        {(view === 'reports' || view === 'queue') && <Reporting key={view} user={user} queue={view === 'queue'}
          runs={page?.items ?? []} currentRun={id}/>}
        {view === 'alerts' && <AlertsView/>}
        {view === 'audit' && <AuditView/>}
        {view === 'admin' && <Administration user={user}/>}
        {view === 'copilot' && <Copilot role={user.role}/>}
        {view === 'agentControl' && <AgentControl role={user.role}/>}
        {view === 'about' && <section className="panel detail-panel form-stack">
          <h2>إثبات قيمة لتقارير السعة والإشغال</h2>
          <p>إعداد المقترح والتطوير التقني: د. محمد سليم <bdi>Dr. Muhammad Selim</bdi></p>
          <p>الإشراف: د. محمد جمال، رئيس القسم <bdi>Dr. Mohamed Gamal</bdi></p>
          <p className="muted">العرض يعمل ببيانات اصطناعية محلية. يلزم اعتماد مؤسسي مستقل قبل أي استخدام فعلي.</p>
        </section>}
        {view === 'overview' && user.role === 'executive' && <ExecutiveDashboard/>}
        {(view === 'overview' || view === 'quality') && user.role !== 'executive' && <>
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
            {(view === 'quality' || editors.includes(user.role)) && <button className="button secondary" onClick={() => navigate(view === 'quality' ? 'overview' : 'import')}>
              {view === 'quality' ? 'فتح لوحة السعة' : 'استيراد ملف'}
            </button>}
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
