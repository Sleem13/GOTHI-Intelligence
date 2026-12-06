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
import { Dates, Failure, Icon, Pagination, Status, Table, n } from './ui'
import { useResource } from './useResource'

import { CommandWorkspace } from './CommandWorkspace'
import type { CommandPage } from './CommandWorkspace'
import { emptyContext } from './commandContext'
import type { CommandContext } from './commandContext'
import './command.css'

const views = {
  capacity:{label:'تحليل السعة',icon:'activity',description:'استخدام أيام الأسرة، ومقارنة الفترات، ومحاكاة التغير في السعة.'},
  coverage:{label:'جودة التغطية',icon:'quality',description:'الأيام المتوقعة والصالحة والفجوات ضمن النطاق المصرّح به.'},
  command:{label:'مركز القيادة',icon:'overview',description:'السعة والتغطية والمقارنة في الفترة المختارة.'},
  directory:{label:'دليل المنشآت',icon:'storage',description:'ملفات المنشآت المتاحة ضمن نطاق التحليل.'},
  profile:{label:'ملف المنشأة',icon:'activity',description:'المؤشرات والأدلة المرتبطة بالمنشأة.'},
  map:{label:'الذكاء الجغرافي',icon:'source',description:'التوزيع الجغرافي لمنشآت العرض.'},
  brief:{label:'الموجز التنفيذي',icon:'report',description:'ملخص إداري مستمد من أدلة الفترة المحددة.'},
  overview: { label: 'الرئيسية', icon: 'overview', description: 'مؤشرات الأسرة والإشغال واكتمال البيانات ضمن النطاق المحدد.' },
  data: { label: 'إدارة البيانات', icon: 'storage', description: 'مجموعات البيانات المحفوظة ونطاق كل مجموعة ونتيجة التحقق منها.' },
  import: { label: 'استيراد البيانات', title: 'استيراد البيانات', icon: 'import', description: 'حدد النطاق وطابق الأعمدة لمعاينة ملف اصطناعي قبل تحليله.' },
  quality: { label: 'جودة البيانات', icon: 'quality', description: 'راجع أدلة التحقق والسجلات الصالحة وأيام الوحدات الناقصة.' },
  registry: { label: 'التحليلات والمؤشرات', icon: 'activity', description: 'تعريفات المؤشرات وإصداراتها وطرق احتسابها.' },
  reports: { label: 'مركز التقارير', icon: 'report', description: 'التقارير المرتبطة بلقطات أدلة التشغيل.' },
  queue: { label: 'المراجعة والاعتماد', icon: 'check', description: 'التقارير التي تنتظر قرار المراجعة.' },
  alerts: { label: 'التنبيهات', icon: 'warning', description: 'راجع التنبيهات التشغيلية التجريبية وسجل الإقرار.' },
  audit: { label: 'سجل التدقيق', icon: 'quality', description: 'أحداث التشغيل والإجراءات الإدارية المسجلة محلياً.' },
  admin: { label: 'الإدارة والحوكمة', icon: 'overview', description: 'إدارة الحسابات المحلية وسياسة الحوكمة التجريبية.' },
  copilot: { label: 'المساعد الذكي', icon: 'copilot', description: 'اطرح أسئلة على مؤشرات التشغيل واربط الإجابات بأدلتها.' },
  agentControl: { label: 'مركز العمليات الذكية', icon: 'operations', description: 'تابع القدرات التحليلية ونتائج التنفيذ والتحقق من الأدلة.' },
  about: { label: 'عن المشروع', icon: 'flask', description: 'إثبات قيمة محلي ببيانات اصطناعية.' },
} as const
type View = keyof typeof views
const all: Role[] = ['admin', 'analyst', 'reviewer', 'executive']
const staff: Role[] = ['admin', 'analyst', 'reviewer']
const editors: Role[] = ['admin', 'analyst']
const access: Record<View, Role[]> = {
  capacity:all, coverage:all, command:all, directory:all, profile:all, map:all, brief:all, overview: all, data: editors, import: editors, quality: staff, registry: all, reports: all,
  queue: ['admin', 'reviewer'], alerts: staff, audit: ['admin'], admin: ['admin'],
  copilot: all, agentControl: staff, about: all,
}
const navigationGroups: { label: string; views: View[] }[] = [
  {label:'غرفة القيادة',views:['command','capacity','directory','coverage','map','brief']},
  { label: 'مساحة العمل', views: ['overview', 'registry', 'copilot'] },
  { label: 'البيانات', views: ['data', 'quality'] },
  { label: 'التقارير والمتابعة', views: ['reports', 'queue', 'alerts'] },
  { label: 'الذكاء والتحكم', views: ['agentControl', 'audit', 'admin', 'about'] },
]

export function App() {
  return <SessionGate>{(session, signOut) => <Workspace session={session} signOut={signOut}/>}</SessionGate>
}

export function Workspace({ session, signOut }: { session: Session; signOut: () => Promise<void> }) {
  const { user } = session
  const content = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const [view, setView] = useState<View>(user.role==='executive'?'command':'overview')
  const [ctx,setCtx]=useState<CommandContext>(emptyContext)
  const [copilotCtx,setCopilotCtx]=useState<CommandContext>()
  const [reportLink,setReportLink]=useState<{report_id:string;version:number}>()
  const [compact, setCompact] = useState(false)
  const [prompt, setPrompt] = useState('')
  const [navOpen, setNavOpen] = useState(false)
  const currentView = useRef(view)
  const [selection, setSelection] = useState<string>()
  const [offset, setOffset] = useState(0)
  const [creating, setCreating] = useState(false)
  const [actionError, setActionError] = useState<string>()
  const [signOutError, setSignOutError] = useState<string>()
  const [signingOut, setSigningOut] = useState(false)
  const loadHistory = useCallback((signal: AbortSignal) => listRuns(offset, signal), [offset])
  const commandPage = ['command', 'capacity', 'coverage', 'directory', 'profile', 'map', 'brief'].includes(view)
  const history = useResource(user.role === 'executive' || commandPage ? null : loadHistory)
  const id = selection ?? history.data?.items[0]?.id
  const loadRun = useCallback((signal: AbortSignal) => getRun(id ?? '', signal), [id])
  const details = useResource(id && (view === 'overview' || view === 'quality') ? loadRun : null)
  const page = history.data
  const title = view === 'overview' ? (user.role === 'executive' ? 'اللوحة التنفيذية' : 'نظرة عامة على السعة') : views[view].label
  const group = navigationGroups.find(group => group.views.includes(view === 'import' ? 'data' : view))

  useEffect(() => {
    if (currentView.current === view) return
    currentView.current = view
    heading.current?.focus({ preventScroll: true })
    content.current?.scrollIntoView?.({ block: 'start' })
  }, [view])

  function navigate(next: View) {
    setReportLink(undefined)
    setCopilotCtx(undefined)
    setActionError(undefined)
    setPrompt('')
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

  return <div className="shell" data-compact={compact}>
    <a href="#content" className="skip">انتقل إلى المحتوى</a>
    <aside className="sidebar" data-expanded={navOpen}>
      <div className="sidebar-header">
        <div className="brand">
          <span className="brand-icon"><img className="gothi-emblem" src="/gothi-emblem.png" alt="شعار الهيئة العامة للمستشفيات والمعاهد التعليمية" width="48" height="48"/></span>
          <div><strong lang="en" dir="ltr">GOTHI Intelligence</strong><span>التحليل المؤسسي</span></div>
        </div>
        <button type="button" className="nav-toggle" aria-controls="workspace-nav" aria-expanded={navOpen}
          onClick={() => setNavOpen(open => !open)}><Icon name="menu"/> التنقل</button>
      </div>
      <nav aria-label="التنقل الرئيسي" id="workspace-nav">
        {navigationGroups.filter(group => group.views.some(key => access[key].includes(user.role))).map(({ label, views: items }) => <div className="nav-section" key={label}>
          <span className="nav-label">{label}</span>
          {items.filter(key => access[key].includes(user.role)).map(key => <button key={key} onClick={() => navigate(key)}
            aria-label={views[key].label} title={views[key].label} aria-current={view === key || (key === 'data' && view === 'import') ? 'page' : undefined}><Icon name={views[key].icon}/>
            <span>{views[key].label}</span></button>)}
        </div>)}
      </nav>
      <div className="sidebar-footer"><Icon name="flask"/> مساحة العمل المحلية</div>
    </aside>

    <main ref={content} id="content" tabIndex={-1}>
      <div className="topline">
        <div className="breadcrumb"><button className="rail-toggle" aria-label={compact ? 'توسيع القائمة' : 'طي القائمة'} aria-controls="workspace-nav"
          aria-expanded={!compact} onClick={() => setCompact(value => !value)}><Icon name="menu"/></button>
          <span>{group?.label}</span><Icon name="left"/><strong>{views[view].label}</strong></div>
        <small className="data-note"><Icon name="source"/><span className="note-long">مصدر البيانات · مجموعة توضيحية لأغراض العرض</span><span className="note-short">بيانات توضيحية</span></small>
        <details className="profile"><summary role="button"><span className="avatar"><Icon name="person"/></span>
          <span><bdi>{user.username}</bdi><small>{roleLabel[user.role]}</small></span><Icon name="chevron"/></summary><div>
          <button className="button secondary" disabled={signingOut} onClick={() => void leave()}>خروج</button></div></details>

      </div>
      <div className="main-content">
        <header className="intro">
          <div><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{views[view].description}</p></div>
          {view === 'data' && <button className="button primary" onClick={() => navigate('import')}><Icon name="import"/> استيراد البيانات</button>}
          {view === 'overview' && editors.includes(user.role) && <button className="button primary" onClick={() => void demo()} disabled={creating}>
            <Icon name="plus"/> تحميل مجموعة العرض
          </button>}
        </header>
        {view==='overview'&&<button className="cmd-launch" onClick={()=>navigate('command')}><Icon name="overview"/> مركز القيادة <Icon name="left"/></button>}
        {commandPage&&<CommandWorkspace page={view as CommandPage} context={ctx} update={setCtx} go={navigate}
          ask={c=>{navigate('copilot');setCopilotCtx(c);setPrompt(c.source.startsWith('report:')?'اعرض حالة التقرير':'ما نسبة الإشغال المرجّح؟')}}
          report={(report_id,version)=>{navigate('reports');setReportLink({report_id,version})}}/>}
        {signOutError && <Failure>{signOutError}</Failure>}
        {view === 'data' && <section className="panel detail-panel form-stack"><h2>مجموعات البيانات</h2>
          {history.loading && <Status>جارٍ تحميل المجموعات…</Status>}
          {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
          {page && (page.total === 0 ? <Status>لم تُحفظ أي مجموعة بيانات بعد.</Status> : <>
            <Table label="مجموعات البيانات" headers={['المصدر', 'الفترة', 'المنشآت', 'السجلات الصالحة', 'السجلات المعزولة', 'الإجراء']}>
              {page.items.map(run => <tr key={run.id}><td><bdi>{run.source.kind.toUpperCase()} · {run.id.slice(0, 8)}</bdi></td>
                <td><Dates scope={run.scope}/></td><td><bdi>{run.scope.expected_units.join(' · ')}</bdi></td>
                <td>{n(run.quality.valid_rows)}</td><td>{n(run.quality.quarantined_rows)}</td><td><button className="text-button"
                  onClick={() => { setSelection(run.id); navigate('quality') }}>مراجعة الجودة</button></td></tr>)}</Table>
            <Pagination label="صفحات مجموعات البيانات" page={page} change={setOffset}/></>)}</section>}
        {view === 'import' && <ImportView onRun={onRun}/>}
        {view === 'registry' && <RegistryView/>}
        {(view === 'reports' || view === 'queue') && <Reporting key={view} user={user} queue={view === 'queue'}
          runs={page?.items ?? []} currentRun={id} initialVersion={reportLink}/>}
        {view === 'alerts' && <AlertsView/>}
        {view === 'audit' && <AuditView/>}
        {view === 'admin' && <Administration user={user}/>}
        {view === 'copilot' && <Copilot role={user.role} initialQuestion={prompt} initialRun={id} context={copilotCtx}/>}
        {view === 'agentControl' && <AgentControl role={user.role}/>}
        {view === 'about' && <section className="panel detail-panel form-stack">
          <h2>المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار</h2><p lang="en" dir="ltr">Governed Institutional Intelligence Platform</p>
          <p>إعداد المقترح والتطوير التقني: د. محمد سليم <bdi>Dr. Muhammad Selim</bdi></p>
          <p>الإشراف: د. محمد جمال، رئيس القسم <bdi>Dr. Mohamed Gamal</bdi></p>
          <p className="muted">العرض يعمل ببيانات اصطناعية محلية. يلزم اعتماد مؤسسي مستقل قبل أي استخدام فعلي.</p>
        </section>}
        {view === 'overview' && user.role === 'executive' && <ExecutiveDashboard/>}
        {(view === 'overview' || view === 'quality') && user.role !== 'executive' && <>
          {page && page.total > 0 && <section className="history" aria-label="التشغيلات المحفوظة">
            <label className="field">مجموعة البيانات والفترة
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
            <p>حمّل مجموعة العرض أو استورد ملفاً توضيحياً لبدء التحليل.</p>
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
        {view === 'overview' && <section className="panel quick-questions"><Icon name="copilot"/><h2>اسأل المساعد</h2>
          {(user.role === 'executive' ? ['اعرض التقارير المعتمدة', 'اعرض حالة التقرير'] : ['ما نسبة الإشغال المرجّح؟', 'ما نسبة اكتمال البيانات؟', 'قارن الوحدات']).map(item =>
            <button className="button secondary" key={item} onClick={() => { navigate('copilot'); setPrompt(item) }}>{item}<Icon name="left"/></button>)}</section>}
      </div>
    </main>
  </div>
}
