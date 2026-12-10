import { useState } from 'react'
import type { Role } from './governanceApi'
import { useLocale } from './i18n'
import {
  DomainUnavailablePanel,
  SectionHeader,
} from './InstitutionalPrimitives'
import { CriticalCareDashboard } from './CriticalCareDashboard'
import type { PrimarySection } from './ExecutiveOverview'
import { OBSERVATION_CATEGORIES } from './terminology'
import { Icon } from './ui'

export function CriticalCareWorkspace({
  role,
  onNavigate,
}: {
  role: Role
  onNavigate: (section: PrimarySection, subTab?: string) => void
}) {
  return <CriticalCareDashboard role={role} onNavigate={onNavigate} />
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
  const { locale, t } = useLocale()
  const pillClass: Record<'critical' | 'warning' | 'information' | 'positive', string> = {
    critical: 'danger',
    warning: 'warn',
    information: 'info',
    positive: 'ok',
  }
  return (
    <section className="inst-panel" aria-label={t('تصنيفات الملاحظات المؤسسية', 'Institutional Observation Categories')}>
      <SectionHeader
        eyebrow={t('هيكل التقرير المؤسسي المعتمد · المرحلة C3', 'Official Report Taxonomy · Checkpoint C3')}
        title={t('تصنيفات الملاحظات والمتابعة المؤسسية', 'Institutional Observations & Follow-up Board')}
        description={t(
          'ترتبط كل ملاحظة بفترة التقرير والمنشأة والمؤشر المرصود والدليل المرجعي ورد المستشفى وإجراء المتابعة وسجل الاعتماد.',
          'Each institutional observation links reporting period, facility, observed indicator, source evidence, hospital clarification, follow-up action, and approval trail.',
        )}
      />
      <div className="inst-findings-grid">
        {OBSERVATION_CATEGORIES.map(category => (
          <article className="inst-finding-bucket" data-category={category.tone} key={category.code}>
            <h3>
              <span className={`inst-dot ${category.tone}`} aria-hidden="true" />
              <span>{locale === 'en' ? category.labelEn : category.labelAr}</span>
            </h3>
            <p>{locale === 'en' ? category.descriptionEn : category.descriptionAr}</p>
            <span className={`inst-pill ${pillClass[category.tone]}`}>{t('تُفعّل في C3', 'Activates in C3')}</span>
          </article>
        ))}
      </div>
      <div className="inst-guardrail" role="note">
        <Icon name="check" />
        <span>
          {t(
            'ضابط الحوكمة: تظل أي صياغة أو تصنيف مقترح بواسطة المساعد الذكي مسودة غير رسمية حتى يراجعها المحلل ويعتمدها المكتب الفني.',
            'Governance rule: AI-assisted observation classifications or interpretations remain drafts until reviewed by an analyst and approved by the Technical Office.',
          )}
        </span>
      </div>
    </section>
  )
}
