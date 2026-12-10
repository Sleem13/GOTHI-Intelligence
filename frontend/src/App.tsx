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
import type { IconName } from './ui'
import { useResource } from './useResource'
import { BuildIdentityPanel } from './BuildIdentityPanel'
import { FRONTEND_BUILD_INFO } from './buildInfo'
import { CommandWorkspace } from './CommandWorkspace'
import type { CommandPage } from './CommandWorkspace'
import { emptyContext } from './commandContext'
import type { CommandContext } from './commandContext'
import { ExecutiveOverview } from './ExecutiveOverview'
import type { PrimarySection } from './ExecutiveOverview'
import {
  CriticalCareWorkspace,
  EquipmentIntelligenceWorkspace,
  InstitutionalFindingsBoard,
  MedicalActivityWorkspace,
  WaitingListsWorkspace,
} from './DomainWorkspaces'
import { SubTabBar } from './InstitutionalPrimitives'
import type { SubTabItem } from './InstitutionalPrimitives'
import { INSTITUTIONAL_IDENTITY } from './terminology'
import './command.css'

interface SectionMeta {
  label: string
  labelEn: string
  icon: IconName
  description: string
  descriptionEn: string
}

const sections: Record<PrimarySection, SectionMeta> = {
  overview: {
    label: 'الرئيسية',
    labelEn: 'Executive Overview',
    icon: 'overview',
    description: 'الملخص التنفيذي المؤسسي، حالة التحقق، جاهزية القطاعات، والتقارير المعتمدة.',
    descriptionEn: 'Institutional executive summary, validation status, domain readiness, and approved reports.',
  },
  medicalActivity: {
    label: 'الأنشطة الطبية',
    labelEn: 'Medical Activity',
    icon: 'activity',
    description: 'تحليل الأنشطة الطبية الشهرية للمستشفيات والمعاهد التعليمية.',
    descriptionEn: 'Monthly hospital and institute medical activity intelligence.',
  },
  criticalCare: {
    label: 'الرعايات',
    labelEn: 'Critical Care',
    icon: 'brand',
    description: 'متابعة الرعايات المركزة والمتوسطة، السعة الفعالة، ومطابقة المصادر REC-CC-01.',
    descriptionEn: 'Intensive and intermediate care capacity, intake readiness, and REC-CC-01 reconciliation.',
  },
  waitingLists: {
    label: 'قوائم الانتظار',
    labelEn: 'Waiting Lists',
    icon: 'calendar',
    description: 'متابعة إحصائيات قوائم الانتظار ونسب الإنجاز وتحقيق المستهدفات.',
    descriptionEn: 'Monthly waiting-list completion and ratified target achievement tracking.',
  },
  equipment: {
    label: 'الأجهزة والأعطال',
    labelEn: 'Equipment Intelligence',
    icon: 'operations',
    description: 'جاهزية الأجهزة الطبية، سجل الأعطال، وتوافر الخدمات بالمستشفيات.',
    descriptionEn: 'Medical equipment faults, downtime monitoring, and service availability.',
  },
  reporting: {
    label: 'التقارير والمتابعة',
    labelEn: 'Reporting & Follow-up',
    icon: 'report',
    description: 'التقارير الرسمية المعتمدة، طابور المراجعة، والملاحظات المؤسسية الأربع والمتابعة.',
    descriptionEn: 'Official reports, independent review queue, institutional findings, and follow-up.',
  },
  dataManagement: {
    label: 'إدارة ومراجعة البيانات',
    labelEn: 'Data Management & Reconciliation',
    icon: 'storage',
    description: 'استقبال ملفات الإكسل، فحص القوالب، ربط المنشآت، وجودة ومطابقة البيانات.',
    descriptionEn: 'Workbook intake, template preflight, facility mapping, quality checks, and REC-CC-01 reconciliation.',
  },
  administration: {
    label: 'الإعدادات والصلاحيات',
    labelEn: 'Administration & Permissions',
    icon: 'quality',
    description: 'إدارة المستخدمين والصلاحيات، دليل المؤشرات، سجل التدقيق، وتشخيص النظام.',
    descriptionEn: 'Account and permission governance, KPI registry, audit trail, and system diagnostics.',
  },
}

const allRoles: Role[] = ['admin', 'analyst', 'reviewer', 'executive']
const staffRoles: Role[] = ['admin', 'analyst', 'reviewer']
const editorRoles: Role[] = ['admin', 'analyst']

const sectionAccess: Record<PrimarySection, Role[]> = {
  overview: allRoles,
  medicalActivity: allRoles,
  criticalCare: allRoles,
  waitingLists: allRoles,
  equipment: allRoles,
  reporting: allRoles,
  dataManagement: staffRoles,
  administration: ['admin'],
}

const navigationGroups: { label: string; labelEn: string; sections: PrimarySection[] }[] = [
  {
    label: 'مساحات العمل',
    labelEn: 'Workspaces',
    sections: ['overview', 'medicalActivity', 'criticalCare', 'waitingLists', 'equipment', 'reporting'],
  },
  {
    label: 'إدارة العمل',
    labelEn: 'Operations & Governance',
    sections: ['dataManagement', 'administration'],
  },
]

const roleLabelEn: Record<Role, string> = {
  admin: 'Administrator',
  analyst: 'Analyst',
  reviewer: 'Reviewer',
  executive: 'Executive Viewer',
}

type OverviewTab = 'summary' | 'snapshot' | 'analytics'
type ReportingTab = 'reports' | 'queue' | 'findings'
type DataTab = 'hub' | 'datasets' | 'import' | 'quality'
type AdminTab = 'users' | 'registry' | 'audit' | 'diagnostics' | 'about'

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

  const [section, setSection] = useState<PrimarySection>('overview')
  const [copilotOpen, setCopilotOpen] = useState(false)
  const [presentationMode, setPresentationMode] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')

  // Per-section sub-tabs (consolidating legacy views cleanly without sidebar bloat)
  const [overviewTab, setOverviewTab] = useState<OverviewTab>('summary')
  const [commandPage, setCommandPage] = useState<CommandPage>('command')
  const [reportingTab, setReportingTab] = useState<ReportingTab>('reports')
  const [dataTab, setDataTab] = useState<DataTab>('hub')
  const [adminTab, setAdminTab] = useState<AdminTab>('users')

  const [ctx, setCtx] = useState<CommandContext>(emptyContext)
  const [copilotCtx, setCopilotCtx] = useState<CommandContext>()
  const [reportLink, setReportLink] = useState<{ report_id: string; version: number }>()
  const [compact, setCompact] = useState(false)
  const [prompt, setPrompt] = useState('')
  const [navOpen, setNavOpen] = useState(false)
  const currentLocation = useRef<string>('overview')

  const [selection, setSelection] = useState<string>()
  const [offset, setOffset] = useState(0)
  const [creating, setCreating] = useState(false)
  const [actionError, setActionError] = useState<string>()
  const [signOutError, setSignOutError] = useState<string>()
  const [signingOut, setSigningOut] = useState(false)

  const isExecutive = user.role === 'executive'
  const isStaff = staffRoles.includes(user.role)
  const isEditor = editorRoles.includes(user.role)
  const canReview = user.role === 'admin' || user.role === 'reviewer'

  // Never fetch /v1/runs for executive role
  const loadHistory = useCallback((signal: AbortSignal) => listRuns(offset, signal), [offset])
  const needsRuns =
    !isExecutive &&
    !copilotOpen &&
    (section === 'overview' || section === 'reporting' || section === 'dataManagement')
  const history = useResource(needsRuns ? loadHistory : null)
  const id = selection ?? history.data?.items[0]?.id
  const loadRun = useCallback((signal: AbortSignal) => getRun(id ?? '', signal), [id])
  const needsRunDetails =
    !isExecutive &&
    Boolean(id) &&
    ((section === 'overview' && (overviewTab === 'summary' || overviewTab === 'snapshot')) ||
      (section === 'dataManagement' && dataTab === 'quality'))
  const details = useResource(needsRunDetails ? loadRun : null)
  const page = history.data

  const sectionLabel = (key: PrimarySection) => (locale === 'ar' ? sections[key].label : sections[key].labelEn)
  const sectionDescription = (key: PrimarySection) =>
    locale === 'ar' ? sections[key].description : sections[key].descriptionEn

  const activeTitle = copilotOpen ? t('المساعد الذكي المؤسسي', 'Institutional AI Copilot') : sectionLabel(section)
  const activeDescription = copilotOpen
    ? t('مساعد سياقي مرتبط بالأدلة المعتمدة ضمن نطاق صلاحياتك فقط.', 'Contextual assistant grounded strictly in authorized evidence.')
    : sectionDescription(section)
  const group = navigationGroups.find(g => g.sections.includes(section))

  const locationKey = copilotOpen ? 'copilot' : `${section}:${overviewTab}:${reportingTab}:${dataTab}:${adminTab}`
  useEffect(() => {
    if (currentLocation.current === locationKey) return
    currentLocation.current = locationKey
    heading.current?.focus({ preventScroll: true })
    content.current?.scrollIntoView?.({ block: 'start' })
  }, [locationKey])

  function navigateSection(next: PrimarySection, subTab?: string) {
    if (!sectionAccess[next].includes(user.role)) return
    setCopilotOpen(false)
    setReportLink(undefined)
    setCopilotCtx(undefined)
    setActionError(undefined)
    setPrompt('')
    setSection(next)
    if (next === 'overview' && subTab) setOverviewTab(subTab as OverviewTab)
    if (next === 'reporting' && subTab) setReportingTab(subTab as ReportingTab)
    if (next === 'dataManagement' && subTab) setDataTab(subTab as DataTab)
    if (next === 'administration' && subTab) setAdminTab(subTab as AdminTab)
    setNavOpen(false)
  }

  function openCopilot(question?: string, context?: CommandContext) {
    setCopilotCtx(context)
    setPrompt(question ?? '')
    setCopilotOpen(true)
    setNavOpen(false)
  }

  function onRun(run: Run) {
    setSelection(run.id)
    setOffset(0)
    history.retry()
    setCopilotOpen(false)
    setSection('overview')
    setOverviewTab('snapshot')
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
    setSigningOut(true)
    setSignOutError(undefined)
    try {
      await signOut()
    } catch (error) {
      setSignOutError(explainError(error))
    } finally {
      setSigningOut(false)
    }
  }

  const overviewTabs: SubTabItem<OverviewTab>[] = [
    { id: 'summary', label: t('نظرة تنفيذية', 'Executive Summary'), icon: 'overview' },
    { id: 'snapshot', label: t('اللقطة التنفيذية', 'Run Snapshot'), icon: 'activity' },
    { id: 'analytics', label: t('تحليلات السعة والمنشآت', 'Capacity & Facilities'), icon: 'quality' },
  ]

  const reportingTabs: SubTabItem<ReportingTab>[] = [
    { id: 'reports', label: t('التقارير الرسمية', 'Official Reports'), icon: 'report' },
    ...(canReview
      ? [{ id: 'queue' as const, label: t('المراجعة والاعتماد', 'Review & Approval'), icon: 'check' as const }]
      : []),
    { id: 'findings', label: t('النتائج والمتابعة', 'Findings & Follow-up'), icon: 'warning' },
  ]

  const dataTabs: SubTabItem<DataTab>[] = [
    { id: 'hub', label: t('مركز البيانات والمطابقة', 'Data Hub & REC-CC-01'), icon: 'import' },
    ...(isEditor
      ? [{ id: 'datasets' as const, label: t('مجموعات البيانات', 'Saved Datasets'), icon: 'storage' as const }]
      : []),
    { id: 'quality', label: t('جودة البيانات', 'Data Quality'), icon: 'quality' },
  ]

  const adminTabs: SubTabItem<AdminTab>[] = [
    { id: 'users', label: t('المستخدمون والصلاحيات', 'Users & Permissions'), icon: 'person' },
    { id: 'registry', label: t('دليل المؤشرات', 'KPI Registry'), icon: 'activity' },
    { id: 'audit', label: t('سجل التدقيق', 'Audit Trail'), icon: 'quality' },
    { id: 'diagnostics', label: t('التشخيص والقدرات الذكية', 'System Diagnostics'), icon: 'operations' },
    { id: 'about', label: t('عن المنصة', 'About'), icon: 'flask' },
  ]

  const searchableTargets: { label: string; labelEn: string; section: PrimarySection; subTab?: string }[] = [
    { label: 'الرئيسية — نظرة تنفيذية', labelEn: 'Executive Overview', section: 'overview', subTab: 'summary' },
    { label: 'تحليلات السعة والمنشآت', labelEn: 'Capacity & Facilities', section: 'overview', subTab: 'analytics' },
    { label: 'الأنشطة الطبية', labelEn: 'Medical Activity', section: 'medicalActivity' },
    { label: 'الرعايات المركزة والمتوسطة', labelEn: 'Critical Care', section: 'criticalCare' },
    { label: 'قوائم الانتظار', labelEn: 'Waiting Lists', section: 'waitingLists' },
    { label: 'الأجهزة والأعطال', labelEn: 'Equipment Intelligence', section: 'equipment' },
    { label: 'التقارير الرسمية', labelEn: 'Official Reports', section: 'reporting', subTab: 'reports' },
    { label: 'الملاحظات والمتابعة', labelEn: 'Observations & Follow-up', section: 'reporting', subTab: 'findings' },
    ...(isStaff
      ? [
          { label: 'مركز البيانات والمطابقة REC-CC-01', labelEn: 'Data Hub & REC-CC-01', section: 'dataManagement' as const, subTab: 'hub' },
          { label: 'جودة البيانات', labelEn: 'Data Quality', section: 'dataManagement' as const, subTab: 'quality' },
        ]
      : []),
    ...(user.role === 'admin'
      ? [
          { label: 'الإعدادات والصلاحيات', labelEn: 'Administration & Permissions', section: 'administration' as const, subTab: 'users' },
          { label: 'دليل المؤشرات', labelEn: 'KPI Registry', section: 'administration' as const, subTab: 'registry' },
        ]
      : []),
  ]
  const trimmedSearch = searchQuery.trim().toLowerCase()
  const searchMatches = trimmedSearch
    ? searchableTargets.filter(
        item =>
          item.label.toLowerCase().includes(trimmedSearch) ||
          item.labelEn.toLowerCase().includes(trimmedSearch),
      )
    : []

  return (
    <div className="shell" data-compact={compact} data-presentation={presentationMode}>
      <a href="#content" className="skip">
        {t('انتقل إلى المحتوى', 'Skip to main content')}
      </a>

      <aside className="sidebar" data-expanded={navOpen}>
        <div className="sidebar-header">
          <div className="brand">
            <span className="brand-icon">
              <img
                className="gothi-emblem"
                src="/gothi-emblem.png"
                alt={t(INSTITUTIONAL_IDENTITY.organizationAr, INSTITUTIONAL_IDENTITY.organizationEn)}
                width="48"
                height="48"
              />
            </span>
            <div>
              <strong lang="en" dir="ltr">{INSTITUTIONAL_IDENTITY.productName}</strong>
              <span>{t(INSTITUTIONAL_IDENTITY.officeAr, INSTITUTIONAL_IDENTITY.officeEn)}</span>
            </div>
          </div>
          <button
            type="button"
            className="nav-toggle"
            aria-controls="workspace-nav"
            aria-expanded={navOpen}
            onClick={() => setNavOpen(open => !open)}
          >
            <Icon name="menu" /> {t('التنقل', 'Menu')}
          </button>
        </div>

        <nav aria-label={t('التنقل الرئيسي', 'Main navigation')} id="workspace-nav">
          {navigationGroups
            .filter(g => g.sections.some(key => sectionAccess[key].includes(user.role)))
            .map(g => (
              <div className="nav-section" key={g.label}>
                <span className="nav-label">{locale === 'ar' ? g.label : g.labelEn}</span>
                {g.sections
                  .filter(key => sectionAccess[key].includes(user.role))
                  .map(key => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => navigateSection(key)}
                      aria-label={sectionLabel(key)}
                      title={sectionLabel(key)}
                      aria-current={!copilotOpen && section === key ? 'page' : undefined}
                    >
                      <Icon name={sections[key].icon} />
                      <span>{sectionLabel(key)}</span>
                    </button>
                  ))}
              </div>
            ))}
        </nav>

        <button
          type="button"
          className="sidebar-copilot-card"
          aria-pressed={copilotOpen}
          onClick={() => setCopilotOpen(open => !open)}
        >
          <strong>{t('المساعد التحليلي', 'Analytical Copilot')}</strong>
          <small lang="en" dir="ltr">GOTHI Copilot</small>
        </button>

        <div className="sidebar-footer" title={`Build ${FRONTEND_BUILD_INFO.frontendBuildId} (${FRONTEND_BUILD_INFO.gitCommitShort})`}>
          <Icon name="flask" /> {t('بيئة مؤسسية تجريبية محلية', 'Local Institutional PoV')}
          {FRONTEND_BUILD_INFO.gitCommitShort !== 'unavailable' && (
            <span className="muted" lang="en" dir="ltr" style={{ marginInlineStart: 'auto', fontSize: '0.72rem' }}>
              {FRONTEND_BUILD_INFO.gitCommitShort}
            </span>
          )}
        </div>
      </aside>

      <main ref={content} id="content" tabIndex={-1}>
        {presentationMode && (
          <div className="presentation-banner" role="region" aria-label={t('شريط وضع العرض', 'Presentation banner')}>
            <span>
              <strong>{t('وضع العرض التنفيذي', 'Executive Presentation Mode')}</strong> ·{' '}
              {t('بيانات اصطناعية محلية موثّقة', 'Verified synthetic demonstration data')}
            </span>
            <button type="button" className="button secondary" onClick={() => setPresentationMode(false)}>
              {t('إنهاء وضع العرض', 'Exit Presentation Mode')}
            </button>
          </div>
        )}

        <div className="topline">
          <div className="breadcrumb">
            {!presentationMode && (
              <button
                type="button"
                className="rail-toggle"
                aria-label={compact ? t('توسيع القائمة', 'Expand menu') : t('طي القائمة', 'Collapse menu')}
                aria-controls="workspace-nav"
                aria-expanded={!compact}
                onClick={() => setCompact(value => !value)}
              >
                <Icon name="menu" />
              </button>
            )}
            <span>{group ? (locale === 'ar' ? group.label : group.labelEn) : ''}</span>
            <Icon name="left" />
            <strong>{activeTitle}</strong>
          </div>

          <small className="data-note">
            <Icon name="source" />
            <span className="note-long">
              {t('مصدر البيانات · مجموعة توضيحية لأغراض العرض', 'Data source · Synthetic demonstration dataset')}
            </span>
            <span className="note-short">{t('بيانات توضيحية', 'Synthetic data')}</span>
          </small>

          <div className="topline-actions">
            <div className="global-search">
              <input
                type="search"
                value={searchQuery}
                onChange={e => setSearchQuery(e.target.value)}
                aria-label={t('بحث سريع في المساحات', 'Quick workspace search')}
                placeholder={t('بحث في المساحات…', 'Search workspaces…')}
              />
              {trimmedSearch && (
                <div className="global-search-menu" role="region" aria-label={t('نتائج البحث', 'Search results')}>
                  {searchMatches.length === 0 ? (
                    <span className="muted" style={{ padding: '0.4rem 0.6rem', fontSize: '0.8rem' }}>
                      {t('لا توجد مساحة مطابقة ضمن صلاحياتك.', 'No matching workspace in your scope.')}
                    </span>
                  ) : (
                    searchMatches.map(item => (
                      <button
                        key={item.labelEn}
                        type="button"
                        onClick={() => {
                          navigateSection(item.section, item.subTab)
                          setSearchQuery('')
                        }}
                      >
                        <span>{locale === 'ar' ? item.label : item.labelEn}</span>
                        <Icon name="left" />
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>

            <button
              type="button"
              className={`contextual-btn${copilotOpen ? ' active' : ''}`}
              aria-pressed={copilotOpen}
              onClick={() => setCopilotOpen(open => !open)}
            >
              <Icon name="copilot" />
              <span>{t('المساعد الذكي', 'AI Copilot')}</span>
            </button>

            <button
              type="button"
              className="contextual-btn"
              aria-pressed={presentationMode}
              onClick={() => setPresentationMode(mode => !mode)}
            >
              <Icon name="overview" />
              <span>{t('وضع العرض', 'Presentation Layout')}</span>
            </button>

            <button
              type="button"
              className="lang-toggle"
              onClick={toggleLocale}
              title={t('Switch interface to English', 'التبديل إلى العربية')}
              lang={locale === 'ar' ? 'en' : 'ar'}
            >
              {locale === 'ar' ? 'English' : 'العربية'}
            </button>

            <details className="profile">
              <summary role="button">
                <span className="avatar">
                  <Icon name="person" />
                </span>
                <span>
                  <bdi>{user.username}</bdi>
                  <small>{locale === 'ar' ? roleLabel[user.role] : roleLabelEn[user.role]}</small>
                </span>
                <Icon name="chevron" />
              </summary>
              <div>
                <button type="button" className="button secondary" disabled={signingOut} onClick={() => void leave()}>
                  {t('خروج', 'Sign out')}
                </button>
              </div>
            </details>
          </div>
        </div>

        <div className="main-content">
          <header className="intro">
            <div>
              <h1 ref={heading} tabIndex={-1}>
                {activeTitle}
              </h1>
              <p>{activeDescription}</p>
            </div>
            {!copilotOpen && section === 'overview' && isEditor && (
              <button type="button" className="button primary" onClick={() => void demo()} disabled={creating}>
                <Icon name="plus" /> {t('تحميل مجموعة العرض', 'Load Demo Dataset')}
              </button>
            )}
            {!copilotOpen && section === 'dataManagement' && dataTab === 'datasets' && isEditor && (
              <button type="button" className="button primary" onClick={() => setDataTab('import')}>
                <Icon name="import" /> {t('استيراد البيانات', 'Import Data')}
              </button>
            )}
          </header>

          {signOutError && <Failure>{signOutError}</Failure>}
          {actionError && <Failure retry={() => void demo()}>{actionError}</Failure>}

          {/* Contextual AI Copilot View (accessible from any business page) */}
          {copilotOpen && (
            <div className="form-stack">
              <div className="inst-copilot-return">
                <span>
                  {t('المساعد السياقي مرتبط بمساحة:', 'Contextual Copilot opened from:')}{' '}
                  <strong>{sectionLabel(section)}</strong>
                </span>
                <button type="button" className="button secondary" onClick={() => setCopilotOpen(false)}>
                  {t('العودة إلى المساحة', 'Return to Workspace')}
                </button>
              </div>
              <Copilot role={user.role} initialQuestion={prompt} initialRun={id} context={copilotCtx} />
            </div>
          )}

          {/* 1. Executive Overview — الرئيسية */}
          {!copilotOpen && section === 'overview' && (
            <div className="form-stack">
              <SubTabBar
                ariaLabel={t('أقسام الرئيسية', 'Executive Overview views')}
                items={overviewTabs}
                active={overviewTab}
                onSelect={tab => setOverviewTab(tab)}
              />

              {overviewTab === 'summary' && (
                <ExecutiveOverview
                  role={user.role}
                  activeRun={details.data}
                  onNavigate={(next, sub) => navigateSection(next, sub)}
                  onOpenCopilot={q => openCopilot(q)}
                  onOpenCapacityLens={() => {
                    setCommandPage('capacity')
                    setOverviewTab('analytics')
                  }}
                  onLoadDemo={isEditor ? () => void demo() : undefined}
                  loadingDemo={creating}
                />
              )}

              {overviewTab === 'snapshot' && isExecutive && <ExecutiveDashboard />}

              {overviewTab === 'snapshot' && !isExecutive && (
                <>
                  {page && page.total > 0 && (
                    <section className="history" aria-label={t('التشغيلات المحفوظة', 'Saved runs')}>
                      <label className="field">
                        {t('مجموعة البيانات والفترة', 'Dataset & Period')}
                        <select dir="ltr" value={id ?? ''} onChange={event => setSelection(event.target.value)}>
                          {id && !page.items.some(run => run.id === id) && <option value={id}>{id}</option>}
                          {page.items.map(run => (
                            <option key={run.id} value={run.id}>
                              {run.source.kind.toUpperCase()} · {run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}
                            </option>
                          ))}
                        </select>
                      </label>
                      <Pagination
                        label={t('صفحات التشغيلات', 'Run pages')}
                        page={page}
                        change={next => {
                          setSelection(id)
                          setOffset(next)
                        }}
                      />
                    </section>
                  )}
                  {creating && <Status>{t('جارٍ إنشاء التشغيل الاصطناعي…', 'Creating synthetic run…')}</Status>}
                  {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
                  {(details.loading || (history.loading && !id)) && (
                    <Status>{t('جارٍ تحميل التشغيلات…', 'Loading runs…')}</Status>
                  )}
                  {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
                  {!id && page?.total === 0 && !creating && (
                    <section className="panel empty">
                      <span className="icon-box">
                        <Icon name="overview" />
                      </span>
                      <h2>{t('لا توجد تشغيلات محفوظة', 'No saved runs')}</h2>
                      <p>
                        {t(
                          'حمّل مجموعة العرض أو استورد ملفاً توضيحياً لبدء التحليل.',
                          'Load the demo dataset or import a synthetic file to begin analysis.',
                        )}
                      </p>
                      {isEditor && (
                        <button
                          type="button"
                          className="button secondary"
                          onClick={() => navigateSection('dataManagement', 'import')}
                        >
                          {t('استيراد ملف', 'Import file')}
                        </button>
                      )}
                    </section>
                  )}
                  {details.data && (
                    <Dashboard
                      run={details.data}
                      openQuality={() => navigateSection('dataManagement', 'quality')}
                    />
                  )}
                  <section className="panel quick-questions">
                    <Icon name="copilot" />
                    <h2>{t('اسأل المساعد', 'Ask Copilot')}</h2>
                    {(locale === 'ar'
                      ? ['ما نسبة الإشغال المرجّح؟', 'ما نسبة اكتمال البيانات؟', 'قارن الوحدات']
                      : ['What is the weighted occupancy?', 'What is data completeness?', 'Compare units']
                    ).map(item => (
                      <button type="button" className="button secondary" key={item} onClick={() => openCopilot(item)}>
                        {item}
                        <Icon name="left" />
                      </button>
                    ))}
                  </section>
                </>
              )}

              {overviewTab === 'analytics' && (
                <CommandWorkspace
                  page={commandPage}
                  context={ctx}
                  update={setCtx}
                  go={next => setCommandPage(next)}
                  ask={c => {
                    openCopilot(
                      c.source.startsWith('report:')
                        ? locale === 'ar'
                          ? 'اعرض حالة التقرير'
                          : 'Show report status'
                        : locale === 'ar'
                          ? 'ما نسبة الإشغال المرجّح؟'
                          : 'What is the weighted occupancy?',
                      c,
                    )
                  }}
                  report={(report_id, version) => {
                    setReportLink({ report_id, version })
                    setSection('reporting')
                    setReportingTab('reports')
                  }}
                />
              )}
            </div>
          )}

          {/* 2. Medical Activity — الأنشطة الطبية */}
          {!copilotOpen && section === 'medicalActivity' && (
            <MedicalActivityWorkspace role={user.role} onNavigate={next => navigateSection(next)} />
          )}

          {/* 3. Critical Care — الرعايات */}
          {!copilotOpen && section === 'criticalCare' && (
            <CriticalCareWorkspace role={user.role} onNavigate={(next, sub) => navigateSection(next, sub)} />
          )}

          {/* 4. Waiting Lists — قوائم الانتظار */}
          {!copilotOpen && section === 'waitingLists' && (
            <WaitingListsWorkspace role={user.role} onNavigate={next => navigateSection(next)} />
          )}

          {/* 5. Equipment Intelligence — الأجهزة والأعطال */}
          {!copilotOpen && section === 'equipment' && (
            <EquipmentIntelligenceWorkspace role={user.role} onNavigate={next => navigateSection(next)} />
          )}

          {/* 6. Reporting & Follow-up — التقارير والمتابعة */}
          {!copilotOpen && section === 'reporting' && (
            <div className="form-stack">
              <SubTabBar
                ariaLabel={t('أقسام التقارير والمتابعة', 'Reporting & Follow-up tabs')}
                items={reportingTabs}
                active={reportingTab}
                onSelect={tab => {
                  setReportLink(undefined)
                  setReportingTab(tab)
                }}
              />
              {reportingTab === 'reports' && (
                <Reporting
                  key="reports"
                  user={user}
                  queue={false}
                  runs={page?.items ?? []}
                  currentRun={id}
                  initialVersion={reportLink}
                />
              )}
              {reportingTab === 'queue' && canReview && (
                <Reporting
                  key="queue"
                  user={user}
                  queue={true}
                  runs={page?.items ?? []}
                  currentRun={id}
                  initialVersion={reportLink}
                />
              )}
              {reportingTab === 'findings' && (
                <div className="form-stack">
                  <InstitutionalFindingsBoard />
                  {isStaff && <AlertsView />}
                </div>
              )}
            </div>
          )}

          {/* Supporting 1: Data Management & Reconciliation — إدارة ومراجعة البيانات (Staff Only) */}
          {!copilotOpen && section === 'dataManagement' && isStaff && (
            <div className="form-stack">
              <SubTabBar
                ariaLabel={t('أقسام إدارة البيانات', 'Data management tabs')}
                items={dataTabs}
                active={dataTab === 'import' ? 'datasets' : dataTab}
                onSelect={tab => setDataTab(tab)}
              />

              {dataTab === 'hub' && <InstitutionalDataHub role={user.role} />}

              {dataTab === 'datasets' && isEditor && (
                <section className="panel detail-panel form-stack">
                  <h2>{t('مجموعات البيانات', 'Datasets')}</h2>
                  {history.loading && <Status>{t('جارٍ تحميل المجموعات…', 'Loading datasets…')}</Status>}
                  {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
                  {page &&
                    (page.total === 0 ? (
                      <Status>{t('لم تُحفظ أي مجموعة بيانات بعد.', 'No datasets saved yet.')}</Status>
                    ) : (
                      <>
                        <Table
                          label={t('مجموعات البيانات', 'Datasets')}
                          headers={
                            locale === 'ar'
                              ? ['المصدر', 'الفترة', 'المنشآت', 'السجلات الصالحة', 'السجلات المعزولة', 'الإجراء']
                              : ['Source', 'Period', 'Facilities', 'Valid Rows', 'Quarantined', 'Action']
                          }
                        >
                          {page.items.map(run => (
                            <tr key={run.id}>
                              <td>
                                <bdi>
                                  {run.source.kind.toUpperCase()} · {run.id.slice(0, 8)}
                                </bdi>
                              </td>
                              <td>
                                <Dates scope={run.scope} />
                              </td>
                              <td>
                                <bdi>{run.scope.expected_units.join(' · ')}</bdi>
                              </td>
                              <td>{num(run.quality.valid_rows)}</td>
                              <td>{num(run.quality.quarantined_rows)}</td>
                              <td>
                                <button
                                  type="button"
                                  className="text-button"
                                  onClick={() => {
                                    setSelection(run.id)
                                    setDataTab('quality')
                                  }}
                                >
                                  {t('مراجعة الجودة', 'Review quality')}
                                </button>
                              </td>
                            </tr>
                          ))}
                        </Table>
                        <Pagination label={t('صفحات مجموعات البيانات', 'Dataset pages')} page={page} change={setOffset} />
                      </>
                    ))}
                </section>
              )}

              {dataTab === 'import' && isEditor && <ImportView onRun={onRun} />}

              {dataTab === 'quality' && (
                <>
                  {page && page.total > 0 && (
                    <section className="history" aria-label={t('التشغيلات المحفوظة', 'Saved runs')}>
                      <label className="field">
                        {t('مجموعة البيانات والفترة', 'Dataset & Period')}
                        <select dir="ltr" value={id ?? ''} onChange={event => setSelection(event.target.value)}>
                          {id && !page.items.some(run => run.id === id) && <option value={id}>{id}</option>}
                          {page.items.map(run => (
                            <option key={run.id} value={run.id}>
                              {run.source.kind.toUpperCase()} · {run.scope.start} / {run.scope.end} · {run.id.slice(0, 8)}
                            </option>
                          ))}
                        </select>
                      </label>
                    </section>
                  )}
                  {(details.loading || (history.loading && !id)) && (
                    <Status>{t('جارٍ تحميل جودة البيانات…', 'Loading data quality…')}</Status>
                  )}
                  {details.error && <Failure retry={details.retry}>{details.error}</Failure>}
                  {!id && page?.total === 0 && (
                    <Status>{t('لا توجد تشغيلات محفوظة لفحص جودتها بعد.', 'No saved runs available for quality inspection.')}</Status>
                  )}
                  {details.data && (
                    <div className="quality-content">
                      <div className="quality-scope">
                        <Icon name="calendar" /> {t('الفترة', 'Period')} <Dates scope={details.data.scope} />
                      </div>
                      <QualityView key={details.data.id} run={details.data} />
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* Supporting 2: Administration & Permissions — الإعدادات والصلاحيات (Admin Only) */}
          {!copilotOpen && section === 'administration' && user.role === 'admin' && (
            <div className="form-stack">
              <SubTabBar
                ariaLabel={t('أقسام الإعدادات والصلاحيات', 'Administration tabs')}
                items={adminTabs}
                active={adminTab}
                onSelect={tab => setAdminTab(tab)}
              />
              {adminTab === 'users' && <Administration user={user} />}
              {adminTab === 'registry' && <RegistryView />}
              {adminTab === 'audit' && <AuditView />}
              {adminTab === 'diagnostics' && (
                <div className="form-stack">
                  <BuildIdentityPanel />
                  <AgentControl role={user.role} />
                </div>
              )}
              {adminTab === 'about' && (
                <div className="form-stack">
                  <BuildIdentityPanel />
                  <section className="panel detail-panel form-stack">
                    <h2>المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار</h2>
                    <p lang="en" dir="ltr">
                      Governed Institutional Intelligence Platform
                    </p>
                    <p>
                      {t('إعداد المقترح والتطوير التقني: د. محمد سليم', 'Proposal & Technical Development: Dr. Muhammad Selim')}{' '}
                      <bdi>{locale === 'ar' ? 'Dr. Muhammad Selim' : 'د. محمد سليم'}</bdi>
                    </p>
                    <p>
                      {t('الإشراف: د. محمد جمال، رئيس القسم', 'Supervision: Dr. Mohamed Gamal, Head of Department')}{' '}
                      <bdi>{locale === 'ar' ? 'Dr. Mohamed Gamal' : 'د. محمد جمال'}</bdi>
                    </p>
                    <p className="muted">
                      {t(
                        'العرض يعمل ببيانات اصطناعية محلية. يلزم اعتماد مؤسسي مستقل قبل أي استخدام فعلي.',
                        'This local demonstration uses synthetic data only. Independent institutional authorization is required before operational use.',
                      )}
                    </p>
                  </section>
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
