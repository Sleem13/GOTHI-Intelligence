import { useEffect, useState } from 'react'
import type { Role } from './governanceApi'
import {
  listInstitutionalFacilities,
  listPeriods,
  listReconciliationQueue,
  listRegisteredDocuments,
} from './institutionalApi'
import type {
  InstitutionalFacility,
  ReconciliationIssue,
  RegisteredDocumentItem,
  ReportingPeriod,
} from './institutionalApi'
import { useLocale } from './i18n'
import {
  ClinicalContextBanner,
  DomainUnavailablePanel,
  ExecutiveKpiCard,
  SectionHeader,
} from './InstitutionalPrimitives'
import type { PrimarySection } from './ExecutiveOverview'
import { Icon, Status } from './ui'

export function CriticalCareWorkspace({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection, subTab?: string) => void
}) {
  const { locale, t, num } = useLocale()
  const isStaff = role !== 'executive'

  const [periods, setPeriods] = useState<ReportingPeriod[]>([])
  const [facilities, setFacilities] = useState<InstitutionalFacility[]>([])
  const [documents, setDocuments] = useState<RegisteredDocumentItem[]>([])
  const [issues, setIssues] = useState<ReconciliationIssue[]>([])
  const [loading, setLoading] = useState(false)

  const [selectedPeriod, setSelectedPeriod] = useState('')
  const [referencePeriod, setReferencePeriod] = useState('')
  const [selectedFacility, setSelectedFacility] = useState('')
  const [selectedGroup, setSelectedGroup] = useState('')
  const [careCategory, setCareCategory] = useState<'all' | 'intensive' | 'intermediate'>('all')
  const [specialty, setSpecialty] = useState('')

  useEffect(() => {
    if (!isStaff) return
    const controller = new AbortController()
    Promise.resolve().then(() => {
      if (!controller.signal.aborted) setLoading(true)
    })
    Promise.allSettled([
      listPeriods(controller.signal),
      listInstitutionalFacilities(controller.signal),
      listRegisteredDocuments(undefined, controller.signal),
      listReconciliationQueue(undefined, undefined, controller.signal),
    ]).then(([pRes, fRes, dRes, iRes]) => {
      if (controller.signal.aborted) return
      if (pRes.status === 'fulfilled') setPeriods(pRes.value.items)
      if (fRes.status === 'fulfilled') setFacilities(fRes.value.items)
      if (dRes.status === 'fulfilled') setDocuments(dRes.value.items)
      if (iRes.status === 'fulfilled') setIssues(iRes.value.items)
      setLoading(false)
    })
    return () => controller.abort()
  }, [isStaff])

  const filteredIssues = issues.filter(item => {
    if (selectedPeriod && item.period_key !== selectedPeriod) return false
    if (selectedFacility && item.facility_id !== selectedFacility) return false
    return true
  })
  const openIssues = filteredIssues.filter(item => item.status === 'OPEN')
  const ccDocs = documents.filter(doc =>
    doc.template_family === 'critical_care_analysis' || doc.template_family === 'master_statistical_workbook',
  )

  return (
    <div className="form-stack">
      <ClinicalContextBanner
        text={t(
          'ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة الحالات والمزيج المرضي ومراجعة طبية متخصصة، ولا يجوز تفسيرها بمفردها كحكم على جودة الرعاية.',
          'Clinical context guardrail: Critical care mortality counts and rates are descriptive operational indicators requiring case-mix, severity assessment, and clinical review; they must never be interpreted in isolation as quality-of-care conclusions.',
        )}
      />

      {/* Functional Domain Filter Bar */}
      <section className="inst-filter-bar" aria-label={t('مرشحات قطاع الرعايات', 'Critical Care Filters')}>
        <label className="field">
          {t('شهر التقرير', 'Reporting Month')}
          <select value={selectedPeriod} onChange={e => setSelectedPeriod(e.target.value)}>
            <option value="">{t('كل الفترات المسجلة', 'All registered periods')}</option>
            {periods.map(p => (
              <option key={p.period_key} value={p.period_key}>
                {p.period_key} ({p.period_start} — {p.period_end})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('فترة المقارنة المرجعية', 'Historical Reference')}
          <select value={referencePeriod} onChange={e => setReferencePeriod(e.target.value)}>
            <option value="">{t('متوسط النصف الأول / الفترة السابقة', 'H1 average / Prior period')}</option>
            {periods.map(p => (
              <option key={p.period_key} value={p.period_key}>
                {p.period_key} ({p.period_start} — {p.period_end})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('المنشأة', 'Facility')}
          <select value={selectedFacility} onChange={e => setSelectedFacility(e.target.value)}>
            <option value="">{t('كل المنشآت المصرح بها', 'All authorized facilities')}</option>
            {facilities.map(f => (
              <option key={f.id} value={f.id}>
                {locale === 'ar' ? f.name_ar : f.name_en} ({f.facility_code})
              </option>
            ))}
          </select>
        </label>

        <label className="field">
          {t('مجموعة التقارير', 'Reporting Group')}
          <select value={selectedGroup} onChange={e => setSelectedGroup(e.target.value)}>
            <option value="">{t('كل مجموعات التقارير', 'All reporting groups')}</option>
            <option value="teaching_hospitals">{t('المستشفيات التعليمية', 'Teaching Hospitals')}</option>
            <option value="specialized_institutes">{t('المعاهد المتخصصة', 'Specialized Institutes')}</option>
          </select>
        </label>

        <label className="field">
          {t('فئة الرعاية', 'Care Category')}
          <select
            value={careCategory}
            onChange={e => setCareCategory(e.target.value as 'all' | 'intensive' | 'intermediate')}
          >
            <option value="all">{t('الرعايات المركزة والمتوسطة', 'Intensive & Intermediate Care')}</option>
            <option value="intensive">{t('العناية المركزة فقط', 'Intensive Care Only')}</option>
            <option value="intermediate">{t('الرعاية المتوسطة فقط', 'Intermediate Care Only')}</option>
          </select>
        </label>

        <label className="field">
          {t('التخصص الدقيق', 'Specialty')}
          <select value={specialty} onChange={e => setSpecialty(e.target.value)}>
            <option value="">{t('كل تخصصات الرعاية', 'All Critical Care specialties')}</option>
            <option value="general_icu">{t('عناية عامة', 'General ICU')}</option>
            <option value="cardiac">{t('رعاية قلب', 'Cardiac Care (CCU)')}</option>
            <option value="pediatric">{t('رعاية أطفال', 'Pediatric ICU')}</option>
            <option value="stroke">{t('رعاية سكتة دماغية', 'Stroke Unit')}</option>
            <option value="burn">{t('رعاية حروق', 'Burn ICU')}</option>
          </select>
        </label>
      </section>

      {loading && <Status>{t('جارٍ تحميل حالة جاهزية الرعايات…', 'Loading Critical Care readiness…')}</Status>}

      {/* Live Phase B Foundation Readiness Cards (Staff) */}
      {isStaff && (
        <section className="inst-kpi-grid" aria-label={t('جاهزية بيانات الرعايات', 'Critical Care Data Readiness')}>
          <ExecutiveKpiCard
            label={t('مصادر الرعايات المسجلة', 'Registered Source Workbooks')}
            value={num(ccDocs.length)}
            subtitle={t('الإحصاء الأم وملفات تحليل الرعايات (v2)', 'Master & Critical Care workbooks (v2)')}
            tone="navy"
            statusLabel={t('متصل بـ Phase B', 'Phase B live')}
            statusKind="ok"
            provenance={t('إدارة المصادر', 'Manage sources')}
            onInspect={() => onNavigate('dataManagement')}
          />
          <ExecutiveKpiCard
            label={t('المنشآت المسجلة بسجل v2', 'Registered v2 Facilities')}
            value={num(facilities.length)}
            subtitle={t('مربوطة بضابط عدم دمج الأسماء المتشابهة', 'Protected by alias collision guard')}
            tone="teal"
            provenance={t('سجل المنشآت', 'Facility registry')}
            onInspect={() => onNavigate('dataManagement')}
          />
          <ExecutiveKpiCard
            label={t('مطابقات REC-CC-01 المفتوحة', 'Open REC-CC-01 Conflicts')}
            value={num(openIssues.length)}
            subtitle={`${num(filteredIssues.length)} ${t('إجمالي سجلات المطابقة ضمن المرشح', 'total reconciliation records in filter')}`}
            tone={openIssues.length > 0 ? 'warn' : 'ok'}
            statusLabel={openIssues.length > 0 ? t('تتطلب قرار محلل', 'Analyst review') : t('لا توجد تعارضات مفتوحة', 'No open conflicts')}
            statusKind={openIssues.length > 0 ? 'warn' : 'ok'}
            provenance={t('طابور المطابقة', 'Reconciliation queue')}
            onInspect={() => onNavigate('dataManagement')}
          />
          <ExecutiveKpiCard
            label={t('حالة محرك مؤشرات الرعايات', 'KPI Calculation Engine')}
            value={t('بانتظار C1', 'Pending C1')}
            subtitle={t('١٣ مؤشراً حتمياً + مصفوفة المنشأة × التخصص', '13 deterministic KPIs + Facility × Specialty matrix')}
            tone="gold"
            statusLabel={t('تعريفات مؤقتة', 'Provisional KPIs')}
            statusKind="gold"
          />
        </section>
      )}

      {/* Honest C1 Gate Notice — Zero Fabricated KPIs */}
      <DomainUnavailablePanel
        eyebrow={t('أولوية التنفيذ الأولى · المرحلة C1', 'Priority #1 Domain · Checkpoint C1')}
        title={t('لوحة مؤشرات الرعايات المركزة والمتوسطة ومصفوفة الإشغال', 'Critical & Intermediate Care KPI Dashboard & Occupancy Matrix')}
        summary={t(
          'تم استكمال أساس البيانات المؤسسي (استقبال ملفات الإكسل، سجل المنشآت، وقواعد المطابقة REC-CC-01). ستُعرض مؤشرات الأسرة الفعالة وغير الفعالة، الدخول حسب التغطية المالية، الخروج والوفيات، أيام العلاج، الإشغال، متوسط الإقامة، ومعدل الدوران فور تفعيل محرك المؤشرات الحتمي في المرحلة C1 دون عرض أي أرقام تقديرية.',
          'Institutional data foundation (hardened Excel intake, facility registry, and REC-CC-01 reconciliation) is active. Active/inactive beds, admissions by financial coverage, discharges, mortality, treatment days, occupancy, ALOS, bed turnover, and the Facility × Specialty occupancy matrix activate in Checkpoint C1 once the deterministic KPI engine and provisional definitions are wired — zero placeholder numbers are shown.',
        )}
        targetPhase={t('المرحلة C1 (مخطط تالٍ مباشرة)', 'Checkpoint C1 (Next milestone)')}
        requiredSources={t('الإحصاء الأم (المصدر المرجعي للرعايات) + ملف تحليل الرعايات المركزة والمتوسطة', 'Master Statistical Workbook (authoritative source) + Critical Care analytical workbook')}
        governanceNote={t('مرجعية الإحصاء الأم سارية لقطاع الرعايات فقط، وتعريفات المؤشرات مؤقتة لحين اعتماد المالك', 'Master authority applies to Critical Care scope; KPI definitions remain provisional until owner sign-off')}
        actionLabel={isStaff ? t('فتح مركز البيانات والمطابقة REC-CC-01', 'Open Data Hub & REC-CC-01') : undefined}
        onAction={isStaff ? () => onNavigate('dataManagement') : undefined}
      />
    </div>
  )
}

const MEDICAL_ACTIVITY_SERVICES = [
  { id: 'outpatient', ar: 'العيادات الخارجية', en: 'Outpatient Clinics' },
  { id: 'emergency', ar: 'الطوارئ والاستقبال', en: 'Emergency Services' },
  { id: 'inpatient', ar: 'الأقسام الداخلية', en: 'Inpatient Departments' },
  { id: 'surgery', ar: 'العمليات الجراحية', en: 'Surgical Activity' },
  { id: 'radiology', ar: 'الأشعة التشخيصية والتداخلية', en: 'Radiology Services' },
  { id: 'labs', ar: 'المعامل والتحاليل', en: 'Laboratory Services' },
  { id: 'dialysis', ar: 'الغسيل الكلوي', en: 'Dialysis Sessions' },
  { id: 'endoscopy', ar: 'المناظير التشخيصية والعلاجية', en: 'Endoscopy Services' },
  { id: 'neonatal', ar: 'الحضانات والمبتسرين', en: 'Neonatal / NICU Services' },
] as const

export function MedicalActivityWorkspace({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection) => void
}) {
  const { locale, t } = useLocale()
  const [selectedService, setSelectedService] = useState('all')
  const isStaff = role !== 'executive'

  return (
    <div className="form-stack">
      <section className="inst-filter-bar" aria-label={t('مرشحات الأنشطة الطبية', 'Medical Activity Filters')}>
        <label className="field">
          {t('تصنيف الخدمة الطبية', 'Medical Service Category')}
          <select value={selectedService} onChange={e => setSelectedService(e.target.value)}>
            <option value="all">{t('كل الخدمات الطبية (٩ قطاعات رئيسية)', 'All medical services (9 core categories)')}</option>
            {MEDICAL_ACTIVITY_SERVICES.map(s => (
              <option key={s.id} value={s.id}>
                {locale === 'ar' ? s.ar : s.en}
              </option>
            ))}
          </select>
        </label>
      </section>

      <DomainUnavailablePanel
        eyebrow={t('هيكل قطاع قابل لإعادة الاستخدام · المرحلة D', 'Reusable Domain Blueprint · Phase D')}
        title={t('تحليل الأنشطة الطبية الشهرية للمستشفيات والمعاهد', 'Monthly Hospital & Institute Medical Activity Intelligence')}
        summary={t(
          'تم تجهيز هيكل القطاع لتغطية خدمات العيادات والطوارئ والداخلي والعمليات والأشعة والمعامل والغسيل الكلوي والمناظير والحضانات. لا تُعرض أرقام أو نسب مقارنة قبل اكتمال مستخلص أقسام الإحصاء الأم ومطابقة الفروع في المرحلة D.',
          'Reusable domain architecture is prepared for outpatient, emergency, inpatient, surgery, radiology, labs, dialysis, endoscopy, and neonatal activity. No speculative volumes or unapproved comparisons are displayed before Phase D 28-section Master workbook extraction and multi-branch rollup verification.',
        )}
        targetPhase={t('المرحلة D (بعد استكمال المسار الرأسي للرعايات)', 'Phase D (After Critical Care vertical slice)')}
        requiredSources={t('الإحصاء الأم الشهري (٢٨ قسماً) + ملفات تحليل الأنشطة الطبية', 'Monthly Master Statistical Workbook (28 sections) + Medical Activity workbooks')}
        governanceNote={t('منع الازدواجية بين فروع المستشفيات ومجموعات التقارير شرط إلزامي', 'Strict double-counting prevention across multi-branch reporting groups is mandatory')}
        actionLabel={isStaff ? t('إدارة ومراجعة البيانات', 'Go to Data Management') : undefined}
        onAction={isStaff ? () => onNavigate('dataManagement') : undefined}
      />

      <section className="inst-panel" aria-label={t('نطاق الخدمات الطبية المخططة', 'Planned Medical Service Scope')}>
        <SectionHeader
          title={t('نطاق الخدمات الطبية المعتمدة في التصميم', 'Planned Medical Service Taxonomy')}
          description={t(
            'كل خدمة ترتبط لاحقاً بمصادرها المعتمدة ومعادلات المقارنة الشهرية والتاريخية بدون حسابات ارتجالية.',
            'Each service category binds deterministically to approved source sections and historical comparison baselines once enabled in Phase D.',
          )}
        />
        <div className="inst-domain-list">
          {MEDICAL_ACTIVITY_SERVICES.filter(s => selectedService === 'all' || s.id === selectedService).map(service => (
            <article key={service.id} className="inst-domain-card">
              <div className="inst-panel-head">
                <h3>{locale === 'ar' ? service.ar : service.en}</h3>
                <span className="inst-pill neutral">{t('غير مفعّل', 'Unavailable')}</span>
              </div>
              <p>{t('بانتظار ربط قوالب الإحصاء الأم في المرحلة D.', 'Awaiting Phase D Master workbook mapping.')}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  )
}

export function WaitingListsWorkspace({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection) => void
}) {
  const { t } = useLocale()
  const isStaff = role !== 'executive'
  return (
    <DomainUnavailablePanel
      eyebrow={t('قطاع مؤجّل وفق الخطة · المرحلة E', 'Planned Domain · Phase E')}
      title={t('ذكاء قوائم الانتظار ومعدلات الإنجاز', 'Waiting Lists & Completion Intelligence')}
      summary={t(
        'سيشمل هذا القطاع متابعة قوائم الانتظار حسب التخصص، نسب الإنجاز، تحقيق المستهدفات المعتمدة، وتوزيع مدد الانتظار مع التمييز الصريح بين الصفر والخدمة غير المتاحة (NA). لم يتم عرض أي بيانات افتراضية.',
        'This workspace will cover specialty waiting-list volumes, completion ratios, ratified target achievement, and wait-duration bands while strictly distinguishing zero from not-applicable (NA) services. No artificial dashboard is displayed.',
      )}
      targetPhase={t('المرحلة E', 'Phase E')}
      requiredSources={t('إحصائية قوائم الانتظار الشهرية + مستهدفات المكتب الفني المعتمدة', 'Monthly Waiting-List statistics workbook + ratified Technical Office targets')}
      governanceNote={t('لا تُختلق مستهدفات إنجاز قبل اعتمادها رسمياً من الجهة المالكة', 'Target thresholds will not be invented prior to formal institutional approval')}
      actionLabel={isStaff ? t('إدارة ومراجعة البيانات', 'Go to Data Management') : undefined}
      onAction={isStaff ? () => onNavigate('dataManagement') : undefined}
    />
  )
}

export function EquipmentIntelligenceWorkspace({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection) => void
}) {
  const { t } = useLocale()
  const isStaff = role !== 'executive'
  return (
    <DomainUnavailablePanel
      eyebrow={t('قطاع مؤجّل وفق الخطة · المرحلة E', 'Planned Domain · Phase E')}
      title={t('الأجهزة الطبية والأعطال وتوافر الخدمات', 'Medical Equipment Faults & Service Availability')}
      summary={t(
        'سيشمل هذا القطاع متابعة الأعطال، الخدمات المتوقفة بدون بديل، مدد التوقف، وتوافر الأجهزة حسب القسم والمنشأة، مع إخفاء الأرقام التسلسلية وأسعار التوريد (T3) افتراضياً. لم يتم عرض أي بيانات افتراضية.',
        'This workspace will track equipment faults, interrupted services without backup, downtime durations, and departmental availability with default masking of restricted T3 serial numbers and procurement costs. No placeholder data is shown.',
      )}
      targetPhase={t('المرحلة E', 'Phase E')}
      requiredSources={t('سجلات الأعطال الشهرية + سجل الأصول والأجهزة المعتمد', 'Monthly Equipment Fault registers + approved Equipment Inventory registry')}
      governanceNote={t('إخفاء إلزامي لمعرفات الأجهزة الحساسة (T3) عن الواجهات والتقارير التنفيذية', 'Mandatory masking of sensitive T3 equipment identifiers from executive views and exports')}
      actionLabel={isStaff ? t('إدارة ومراجعة البيانات', 'Go to Data Management') : undefined}
      onAction={isStaff ? () => onNavigate('dataManagement') : undefined}
    />
  )
}

export function InstitutionalFindingsBoard() {
  const { t } = useLocale()
  return (
    <section className="inst-panel" aria-label={t('تصنيفات الملاحظات المؤسسية', 'Institutional Findings Categories')}>
      <SectionHeader
        eyebrow={t('هيكل التقرير المؤسسي المعتمد · المرحلة C3', 'Official Report Taxonomy · Checkpoint C3')}
        title={t('تصنيفات الملاحظات والمتابعة المؤسسية', 'Institutional Findings & Follow-up Board')}
        description={t(
          'ترتبط كل ملاحظة بفترة التقرير والمنشأة والمؤشر المرصود والدليل المرجعي ورد المستشفى وإجراء المتابعة وسجل الاعتماد.',
          'Each institutional finding links reporting period, facility, observed indicator, source evidence, hospital clarification, follow-up action, and approval trail.',
        )}
      />
      <div className="inst-findings-grid">
        <article className="inst-finding-bucket" data-category="urgent">
          <h3>{t('السلبيات هامة وعاجلة', 'Important & Urgent Negatives')}</h3>
          <p>{t('تتطلب تدخلاً فورياً ورداً عاجلاً من المنشأة ومتابعة مباشرة من المكتب الفني.', 'Requires immediate intervention, hospital clarification, and direct Technical Office follow-up.')}</p>
          <span className="inst-pill danger">{t('تُفعّل في C3', 'Activates in C3')}</span>
        </article>
        <article className="inst-finding-bucket" data-category="chronic">
          <h3>{t('السلبيات المزمنة', 'Chronic Negatives')}</h3>
          <p>{t('تتكرر عبر أكثر من شهر تقريري وتتطلب خطة معالجة هيكلية ومؤشر تكرار موثّق.', 'Recurring across multiple reporting months with tracked prior occurrences and remediation owner.')}</p>
          <span className="inst-pill warn">{t('تُفعّل في C3', 'Activates in C3')}</span>
        </article>
        <article className="inst-finding-bucket" data-category="important">
          <h3>{t('السلبيات هامة وغير عاجلة', 'Important & Non-Urgent Negatives')}</h3>
          <p>{t('ملاحظات تشغيلية هامة تُجدول ضمن خطط التحسين الدورية دون افتراض أسباب غير موثقة.', 'Scheduled into periodic improvement plans without fabricating unsupported root causes.')}</p>
          <span className="inst-pill gold">{t('تُفعّل في C3', 'Activates in C3')}</span>
        </article>
        <article className="inst-finding-bucket" data-category="positive">
          <h3>{t('الإيجابيات', 'Positives & Achievements')}</h3>
          <p>{t('إنجازات تشغيلية وتحسنات موثّقة بالأدلة مقارنة بالفترات المرجعية السابقة.', 'Evidence-backed operational improvements verified against historical reference baselines.')}</p>
          <span className="inst-pill ok">{t('تُفعّل في C3', 'Activates in C3')}</span>
        </article>
      </div>
      <div className="inst-guardrail" role="note">
        <Icon name="check" />
        <span>
          {t(
            'ضابط الحوكمة: تظل أي صياغة أو تصنيف مقترح بواسطة المساعد الذكي مسودة غير رسمية حتى يراجعها المحلل ويعتمدها المكتب الفني.',
            'Governance rule: AI-assisted finding classifications or interpretations remain drafts until reviewed by an analyst and approved by the Technical Office.',
          )}
        </span>
      </div>
    </section>
  )
}
