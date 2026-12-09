import { useCallback, useEffect, useRef, useState } from 'react'
import { createDemo, explainError, getRun, listRuns } from './api'
import type { Run } from './api'
import { Dashboard } from './Dashboard'
import { ImportView } from './ImportView'
import { InstitutionalDataHub } from './InstitutionalDataHub'
import { QualityView } from './QualityView'
import { Administration, AlertsView, AuditView, RegistryView } from './Governance'
import { ExecutiveDashboard, Reporting } from './Reporting'
import { SessionGate } from './SessionGate'
import { Copilot } from './Copilot'
import { AgentControl } from './AgentControl'
import { roleLabel } from './governanceApi'
import type { Role, Session } from './governanceApi'
import { LocaleProvider, useLocale } from './i18n'
import { Dates, Failure, Icon, Pagination, Status, Table } from './ui'
import { useResource } from './useResource'

import { CommandWorkspace } from './CommandWorkspace'
import type { CommandPage } from './CommandWorkspace'
import { emptyContext } from './commandContext'
import type { CommandContext } from './commandContext'
import './command.css'

const views = {
  capacity: {
    label: 'تحليل السعة', labelEn: 'Capacity Analysis', icon: 'activity',
    description: 'استخدام أيام الأسرة، ومقارنة الفترات، ومحاكاة التغير في السعة.',
    descriptionEn: 'Bed-day utilization, period comparison, and local capacity simulation.',
  },
  coverage: {
    label: 'جودة التغطية', labelEn: 'Coverage Quality', icon: 'quality',
    description: 'الأيام المتوقعة والصالحة والفجوات ضمن النطاق المصرّح به.',
    descriptionEn: 'Expected vs valid unit-days and gaps within authorized scope.',
  },
  command: {
    label: 'مركز القيادة', labelEn: 'Command Center', icon: 'overview',
    description: 'السعة والتغطية والمقارنة في الفترة المختارة.',
    descriptionEn: 'Executive capacity, coverage, trends, and evidence-linked findings.',
  },
  directory: {
    label: 'دليل المنشآت', labelEn: 'Facility Directory', icon: 'storage',
    description: 'ملفات المنشآت المتاحة ضمن نطاق التحليل.',
    descriptionEn: 'Authorized facility profiles available in the analysis scope.',
  },
  profile: {
    label: 'ملف المنشأة', labelEn: 'Facility Profile', icon: 'activity',
    description: 'المؤشرات والأدلة المرتبطة بالمنشأة.',
    descriptionEn: 'Facility-level indicators, comparison, and source evidence.',
  },
  map: {
    label: 'الذكاء الجغرافي', labelEn: 'Geographic Intelligence', icon: 'source',
    description: 'التوزيع الجغرافي لمنشآت العرض.',
    descriptionEn: 'Offline geographic distribution of exercise facilities.',
  },
  brief: {
    label: 'الموجز التنفيذي', labelEn: 'Executive Briefing', icon: 'report',
    description: 'ملخص إداري مستمد من أدلة الفترة المحددة.',
    descriptionEn: 'Printable administrative briefing grounded in scoped evidence.',
  },
  overview: {
    label: 'الرئيسية', labelEn: 'Overview', icon: 'overview',
    description: 'مؤشرات الأسرة والإشغال واكتمال البيانات ضمن النطاق المحدد.',
    descriptionEn: 'Core capacity, occupancy, and completeness indicators.',
  },
  dataHub: {
    label: 'مركز البيانات المؤسسي', labelEn: 'Institutional Data Hub', icon: 'import',
    description: 'تسجيل مصادر الإكسل، فحص القوالب، ربط المنشآت، ومراجعة طابور المطابقة REC-CC-01.',
    descriptionEn: 'Source registration, template preflight, facility alias mapping, validation, and REC-CC-01 reconciliation.',
  },
  data: {
    label: 'إدارة البيانات', labelEn: 'Data Management', icon: 'storage',
    description: 'مجموعات البيانات المحفوظة ونطاق كل مجموعة ونتيجة التحقق منها.',
    descriptionEn: 'Saved datasets, scope boundaries, and validation outcomes.',
  },
  import: {
    label: 'استيراد البيانات', labelEn: 'Import Data', title: 'استيراد البيانات', icon: 'import',
    description: 'حدد النطاق وطابق الأعمدة لمعاينة ملف اصطناعي قبل تحليله.',
    descriptionEn: 'Define scope and map columns to preview a synthetic file before saving.',
  },
  quality: {
    label: 'جودة البيانات', labelEn: 'Data Quality', icon: 'quality',
    description: 'راجع أدلة التحقق والسجلات الصالحة وأيام الوحدات الناقصة.',
    descriptionEn: 'Inspect validation issues, valid records, and missing unit-days.',
  },
  registry: {
    label: 'التحليلات والمؤشرات', labelEn: 'KPI Registry', icon: 'activity',
    description: 'تعريفات المؤشرات وإصداراتها وطرق احتسابها.',
    descriptionEn: 'Versioned KPI definitions, formulas, and provisional thresholds.',
  },
  reports: {
    label: 'مركز التقارير', labelEn: 'Report Center', icon: 'report',
    description: 'التقارير المرتبطة بلقطات أدلة التشغيل.',
    descriptionEn: 'Versioned reports bound to immutable evidence snapshots.',
  },
  queue: {
    label: 'المراجعة والاعتماد', labelEn: 'Review & Approval', icon: 'check',
    description: 'التقارير التي تنتظر قرار المراجعة.',
    descriptionEn: 'Submitted report versions awaiting independent review.',
  },
  alerts: {
    label: 'التنبيهات', labelEn: 'Alerts', icon: 'warning',
    description: 'راجع التنبيهات التشغيلية التجريبية وسجل الإقرار.',
    descriptionEn: 'Inspect provisional operational alerts and acknowledgment status.',
  },
  audit: {
    label: 'سجل التدقيق', labelEn: 'Audit Trail', icon: 'quality',
    description: 'أحداث التشغيل والإجراءات الإدارية المسجلة محلياً.',
    descriptionEn: 'Locally recorded operational and governance audit events.',
  },
  admin: {
    label: 'الإدارة والحوكمة', labelEn: 'Governance & Admin', icon: 'overview',
    description: 'إدارة الحسابات المحلية وسياسة الحوكمة التجريبية.',
    descriptionEn: 'Manage local accounts and provisional governance thresholds.',
  },
  copilot: {
    label: 'المساعد الذكي', labelEn: 'Governed Copilot', icon: 'copilot',
    description: 'اطرح أسئلة على مؤشرات التشغيل واربط الإجابات بأدلتها.',
    descriptionEn: 'Ask scoped questions grounded in deterministic evidence.',
  },
  agentControl: {
    label: 'مركز العمليات الذكية', labelEn: 'Agent Control Center', icon: 'operations',
    description: 'تابع القدرات التحليلية ونتائج التنفيذ والتحقق من الأدلة.',
    descriptionEn: 'Monitor registered capabilities, execution history, and facility grants.',
  },
  about: {
    label: 'عن المشروع', labelEn: 'About', icon: 'flask',
    description: 'إثبات قيمة محلي ببيانات اصطناعية.',
    descriptionEn: 'Local synthetic Proof of Value platform.',
  },
} as const

type View = keyof typeof views
const all: Role[] = ['admin', 'analyst', 'reviewer', 'executive']
const staff: Role[] = ['admin', 'analyst', 'reviewer']
const editors: Role[] = ['admin', 'analyst']
const access: Record<View, Role[]> = {
  capacity: all, coverage: all, command: all, directory: all, profile: all, map: all, brief: all,
  overview: all, dataHub: staff, data: editors, import: editors, quality: staff, registry: all, reports: all,
  queue: ['admin', 'reviewer'], alerts: staff, audit: ['admin'], admin: ['admin'],
  copilot: all, agentControl: staff, about: all,
}
const navigationGroups: { label: string; labelEn: string; views: View[] }[] = [
  { label: 'غرفة القيادة', labelEn: 'Command Room', views: ['command', 'capacity', 'directory', 'coverage', 'map', 'brief'] },
  { label: 'مساحة العمل', labelEn: 'Workspace', views: ['overview', 'registry', 'copilot'] },
  { label: 'البيانات', labelEn: 'Data', views: ['dataHub', 'data', 'quality'] },
  { label: 'التقارير والمتابعة', labelEn: 'Reporting', views: ['reports', 'queue', 'alerts'] },
  { label: 'الذكاء والتحكم', labelEn: 'Governance', views: ['agentControl', 'audit', 'admin', 'about'] },
]
const roleLabelEn: Record<Role, string> = {
  admin: 'Administrator',
  analyst: 'Analyst',
  reviewer: 'Reviewer',
  executive: 'Executive Viewer',
}

export function App() {
  return (
    <LocaleProvider>
      <SessionGate>{(session, signOut) => <Workspace session={session} signOut={signOut} />}</SessionGate>
    </LocaleProvider>
  )
}

export function Workspace({ session, signOut }: { session: Session; signOut: () => Promise<void> }) {
  const { locale, toggleLocale, t, num } = useLocale()
  const { user } = session
  const content = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const [view, setView] = useState<View>(user.role === 'executive' ? 'command' : 'overview')
  const [ctx, setCtx] = useState<CommandContext>(emptyContext)
  const [copilotCtx, setCopilotCtx] = useState<CommandContext>()
  const [reportLink, setReportLink] = useState<{ report_id: string; version: number }>()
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

  const viewLabel = (key: View) => (locale === 'ar' ? views[key].label : views[key].labelEn)
  const viewDescription = (key: View) => (locale === 'ar' ? views[key].description : views[key].descriptionEn)
  const title = view === 'overview'
    ? (user.role === 'executive' ? t('اللوحة التنفيذية', 'Executive Dashboard') : t('نظرة عامة على السعة', 'Capacity Overview'))
    : viewLabel(view)
  const group = navigationGroups.find(g => g.views.includes(view === 'import' ? 'data' : view))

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
    <a href="#content" className="skip">{t('انتقل إلى المحتوى', 'Skip to main content')}</a>
    <aside className="sidebar" data-expanded={navOpen}>
      <div className="sidebar-header">
        <div className="brand">
          <span className="brand-icon"><img className="gothi-emblem" src="/gothi-emblem.png" alt={t('شعار الهيئة العامة للمستشفيات والمعاهد التعليمية', 'GOTHI emblem')} width="48" height="48" /></span>
          <div><strong lang="en" dir="ltr">GOTHI Intelligence</strong><span>{t('التحليل المؤسسي', 'Institutional Analytics')}</span></div>
        </div>
        <button type="button" className="nav-toggle" aria-controls="workspace-nav" aria-expanded={navOpen}
          onClick={() => setNavOpen(open => !open)}><Icon name="menu" /> {t('التنقل', 'Menu')}</button>
      </div>
      <nav aria-label={t('التنقل الرئيسي', 'Main navigation')} id="workspace-nav">
        {navigationGroups.filter(g => g.views.some(key => access[key].includes(user.role))).map(g => <div className="nav-section" key={g.label}>
          <span className="nav-label">{locale === 'ar' ? g.label : g.labelEn}</span>
          {g.views.filter(key => access[key].includes(user.role)).map(key => <button key={key} onClick={() => navigate(key)}
            aria-label={viewLabel(key)} title={viewLabel(key)} aria-current={view === key || (key === 'data' && view === 'import') ? 'page' : undefined}><Icon name={views[key].icon} />
            <span>{viewLabel(key)}</span></button>)}
        </div>)}
      </nav>
      <div className="sidebar-footer"><Icon name="flask" /> {t('مساحة العمل المحلية', 'Local Workspace')}</div>
    </aside>

    <main ref={content} id="content" tabIndex={-1}>
      <div className="topline">
        <div className="breadcrumb"><button className="rail-toggle" aria-label={compact ? t('توسيع القائمة', 'Expand menu') : t('طي القائمة', 'Collapse menu')} aria-controls="workspace-nav"
          aria-expanded={!compact} onClick={() => setCompact(value => !value)}><Icon name="menu" /></button>
          <span>{group ? (locale === 'ar' ? group.label : group.labelEn) : ''}</span><Icon name="left" /><strong>{viewLabel(view)}</strong></div>
        <small className="data-note"><Icon name="source" /><span className="note-long">{t('مصدر البيانات · مجموعة توضيحية لأغراض العرض', 'Data source · Synthetic demonstration dataset')}</span><span className="note-short">{t('بيانات توضيحية', 'Synthetic data')}</span></small>
        <div className="topline-actions">
          <button
            type="button"
            className="lang-toggle"
            onClick={toggleLocale}
            title={t('Switch interface to English', 'التبديل إلى العربية')}
            lang={locale === 'ar' ? 'en' : 'ar'}
          >
            {locale === 'ar' ? 'English' : 'العربية'}
          </button>
          <details className="profile"><summary role="button"><span className="avatar"><Icon name="person" /></span>
            <span><bdi>{user.username}</bdi><small>{locale === 'ar' ? roleLabel[user.role] : roleLabelEn[user.role]}</small></span><Icon name="chevron" /></summary><div>
            <button className="button secondary" disabled={signingOut} onClick={() => void leave()}>{t('خروج', 'Sign out')}</button></div></details>
        </div>
      </div>
      <div className="main-content">
        <header className="intro">
          <div><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{viewDescription(view)}</p></div>
          {view === 'data' && <button className="button primary" onClick={() => navigate('import')}><Icon name="import" /> {t('استيراد البيانات', 'Import Data')}</button>}
          {view === 'overview' && editors.includes(user.role) && <button className="button primary" onClick={() => void demo()} disabled={creating}>
            <Icon name="plus" /> {t('تحميل مجموعة العرض', 'Load Demo Dataset')}
          </button>}
        </header>
        {view === 'overview' && <button className="cmd-launch" onClick={() => navigate('command')}><Icon name="overview" /> {t('مركز القيادة', 'Command Center')} <Icon name="left" /></button>}
        {commandPage && <CommandWorkspace page={view as CommandPage} context={ctx} update={setCtx} go={navigate}
          ask={c => { navigate('copilot'); setCopilotCtx(c); setPrompt(c.source.startsWith('report:') ? (locale === 'ar' ? 'اعرض حالة التقرير' : 'Show report status') : (locale === 'ar' ? 'ما نسبة الإشغال المرجّح؟' : 'What is the weighted occupancy?')) }}
          report={(report_id, version) => { navigate('reports'); setReportLink({ report_id, version }) }} />}
        {signOutError && <Failure>{signOutError}</Failure>}
        {view === 'dataHub' && <InstitutionalDataHub role={user.role} />}
        {view === 'data' && <section className="panel detail-panel form-stack"><h2>{t('مجموعات البيانات', 'Datasets')}</h2>
          {history.loading && <Status>{t('جارٍ تحميل المجموعات…', 'Loading datasets…')}</Status>}
          {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
          {page && (page.total === 0 ? <Status>{t('لم تُحفظ أي مجموعة بيانات بعد.', 'No datasets saved yet.')}</Status> : <>
            <Table label={t('مجموعات البيانات', 'Datasets')} headers={locale === 'ar' ? ['المصدر', 'الفترة', 'المنشآت', 'السجلات الصالحة', 'السجلات المعزولة', 'الإجراء'] : ['Source', 'Period', 'Facilities', 'Valid Rows', 'Quarantined', 'Action']}>
              {page.items.map(run => <tr key={run.id}><td><bdi>{run.source.kind.toUpperCase()} · {run.id.slice(0, 8)}</bdi></td>
                <td><Dates scope={run.scope} /></td><td><bdi>{run.scope.expected_units.join(' · ')}</bdi></td>
                <td>{num(run.quality.valid_rows)}</td><td>{num(run.quality.quarantined_rows)}</td><td><button className="text-button"
                  onClick={() => { setSelection(run.id); navigate('quality') }}>{t('مراجعة الجودة', 'Review quality')}</button></td></tr>)}</Table>
            <Pagination label={t('صفحات مجموعات البيانات', 'Dataset pages')} page={page} change={setOffset} /></>)}</section>}
        {view === 'import' && <ImportView onRun={onRun} />}
        {view === 'registry' && <RegistryView />}
        {(view === 'reports' || view === 'queue') && <Reporting key={view} user={user} queue={view === 'queue'}
          runs={page?.items ?? []} currentRun={id} initialVersion={reportLink} />}
        {view === 'alerts' && <AlertsView />}
        {view === 'audit' && <AuditView />}
        {view === 'admin' && <Administration user={user} />}
        {view === 'copilot' && <Copilot role={user.role} initialQuestion={prompt} initialRun={id} context={copilotCtx} />}
        {view === 'agentControl' && <AgentControl role={user.role} />}
        {view === 'about' && <section className="panel detail-panel form-stack">
          <h2>المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار</h2><p lang="en" dir="ltr">Governed Institutional Intelligence Platform</p>
          <p>{t('إعداد المقترح والتطوير التقني: د. محمد سليم', 'Proposal & Technical Development: Dr. Muhammad Selim')} <bdi>{locale === 'ar' ? 'Dr. Muhammad Selim' : 'د. محمد سليم'}</bdi></p>
          <p>{t('الإشراف: د. محمد جمال، رئيس القسم', 'Supervision: Dr. Mohamed Gamal, Head of Department')} <bdi>{locale === 'ar' ? 'Dr. Mohamed Gamal' : 'د. محمد جمال'}</bdi></p>
          <p className="muted">{t('العرض يعمل ببيانات اصطناعية محلية. يلزم اعتماد مؤسسي مستقل قبل أي استخدام فعلي.', 'This local demonstration uses synthetic data only. Independent institutional authorization is required before operational use.')}</p>
        </section>}
        {view === 'overview' && user.role === 'executive' && <ExecutiveDashboard />}
        {(view === 'overview' || view === 'quality') && user.role !== 'executive' && <>
          {page && page.total > 0 && <section className="history" aria-label={t('التشغيلات المحفوظة', 'Saved runs')}>
            <label className="field">{t('مجموعة البيانات والفترة', 'Dataset & Period')}
              <select dir="ltr" value={id ?? ''} onChange={event => setSelection(event.target.value)}>
                {id && !page.items.some(run => run.id === id) && <option value={id}>{id}</option>}
                {page.items.map(run => <option key={run.id} value={run.id}>
                  {run.source.kind.toUpperCase()} · {run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}
                </option>)}
              </select>
            </label>
            <Pagination label={t('صفحات التشغيلات', 'Run pages')} page={page} change={next => { setSelection(id); setOffset(next) }} />
          </section>}
          {creating && <Status>{t('جارٍ إنشاء التشغيل الاصطناعي…', 'Creating synthetic run…')}</Status>}
          {actionError && <Failure retry={() => void demo()}>{actionError}</Failure>}
          {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
          {(details.loading || (history.loading && !id)) && <Status>{t('جارٍ تحميل التشغيلات…', 'Loading runs…')}</Status>}
          {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
          {!id && page?.total === 0 && !creating && <section className="panel empty">
            <span className="icon-box"><Icon name="overview" /></span>
            <h2>{t('لا توجد تشغيلات محفوظة', 'No saved runs')}</h2>
            <p>{t('حمّل مجموعة العرض أو استورد ملفاً توضيحياً لبدء التحليل.', 'Load the demo dataset or import a synthetic file to begin analysis.')}</p>
            {(view === 'quality' || editors.includes(user.role)) && <button className="button secondary" onClick={() => navigate(view === 'quality' ? 'overview' : 'import')}>
              {view === 'quality' ? t('فتح لوحة السعة', 'Open capacity view') : t('استيراد ملف', 'Import file')}
            </button>}
          </section>}
          {details.data && (view === 'overview'
            ? <Dashboard run={details.data} openQuality={() => navigate('quality')} />
            : <div className="quality-content">
              <div className="quality-scope"><Icon name="calendar" /> {t('الفترة', 'Period')} <Dates scope={details.data.scope} /></div>
              <QualityView key={details.data.id} run={details.data} />
            </div>)}
        </>}
        {view === 'overview' && <section className="panel quick-questions"><Icon name="copilot" /><h2>{t('اسأل المساعد', 'Ask Copilot')}</h2>
          {(user.role === 'executive'
            ? (locale === 'ar' ? ['اعرض التقارير المعتمدة', 'اعرض حالة التقرير'] : ['Show approved reports', 'Show report status'])
            : (locale === 'ar' ? ['ما نسبة الإشغال المرجّح؟', 'ما نسبة اكتمال البيانات؟', 'قارن الوحدات'] : ['What is the weighted occupancy?', 'What is data completeness?', 'Compare units'])
          ).map(item =>
            <button className="button secondary" key={item} onClick={() => { navigate('copilot'); setPrompt(item) }}>{item}<Icon name="left" /></button>)}</section>}
      </div>
    </main>
  </div>
}
