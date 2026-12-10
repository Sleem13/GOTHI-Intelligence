/**
 * Centralized GOTHI Intelligence official institutional terminology registry.
 *
 * Mandatory owner-approved terminology:
 * - Arabic uses "الملاحظات" (never "السلبيات") for the official report categories.
 * - English uses "Observations" (never "Negative Findings") for those categories.
 * - Preserves backward-compatible internal keys for historical records.
 */

import type { Locale } from './i18n'

export type ObservationCategoryCode =
  | 'important_urgent_observation'
  | 'chronic_observation'
  | 'important_non_urgent_observation'
  | 'positive_finding'

export interface ObservationCategoryMeta {
  code: ObservationCategoryCode
  legacyAliases: readonly string[]
  labelAr: string
  labelEn: string
  descriptionAr: string
  descriptionEn: string
  tone: 'critical' | 'warning' | 'information' | 'positive'
}

export const OBSERVATION_CATEGORIES: readonly ObservationCategoryMeta[] = [
  {
    code: 'important_urgent_observation',
    legacyAliases: ['urgent_negative', 'urgent'],
    labelAr: 'الملاحظات الهامة والعاجلة',
    labelEn: 'Important & Urgent Observations',
    descriptionAr: 'تتطلب تدخلاً فورياً ورداً عاجلاً من المنشأة ومتابعة مباشرة من المكتب الفني.',
    descriptionEn: 'Requires immediate intervention, facility clarification, and direct Technical Office follow-up.',
    tone: 'critical',
  },
  {
    code: 'chronic_observation',
    legacyAliases: ['chronic_negative', 'chronic'],
    labelAr: 'الملاحظات المزمنة',
    labelEn: 'Chronic Observations',
    descriptionAr: 'تتكرر عبر أكثر من شهر تقريري وتتطلب خطة معالجة هيكلية ومؤشر تكرار موثّق.',
    descriptionEn: 'Recurring across multiple reporting months with tracked prior occurrences and remediation owner.',
    tone: 'warning',
  },
  {
    code: 'important_non_urgent_observation',
    legacyAliases: ['important_non_urgent_negative', 'important'],
    labelAr: 'الملاحظات الهامة وغير العاجلة',
    labelEn: 'Important & Non-Urgent Observations',
    descriptionAr: 'ملاحظات تشغيلية هامة تُجدول ضمن خطط التحسين الدورية دون افتراض أسباب غير موثقة.',
    descriptionEn: 'Scheduled into periodic improvement plans without fabricating unsupported root causes.',
    tone: 'information',
  },
  {
    code: 'positive_finding',
    legacyAliases: ['positive'],
    labelAr: 'الإيجابيات',
    labelEn: 'Positive Findings',
    descriptionAr: 'إنجازات تشغيلية وتحسنات موثّقة بالأدلة مقارنة بالفترات المرجعية السابقة.',
    descriptionEn: 'Evidence-backed operational improvements verified against historical reference baselines.',
    tone: 'positive',
  },
] as const

export const INSTITUTIONAL_IDENTITY = {
  productName: 'GOTHI Intelligence',
  organizationAr: 'الهيئة العامة للمستشفيات والمعاهد التعليمية',
  organizationEn: 'General Organization for Teaching Hospitals and Institutes',
  officeAr: 'المكتب الفني — فريق تحليل البيانات',
  officeEn: 'Technical Office — Data Analysis Team',
  executiveObservationsAr: 'الملاحظات التنفيذية',
  executiveObservationsEn: 'Executive Observations',
} as const

export const DEPRECATED_USER_FACING_TERMS = [
  'السلبيات',
  'سلبيات',
  'Negative Findings',
  'Urgent Negatives',
  'Chronic Negatives',
  'Non-Urgent Negatives',
] as const

export function observationCategoryLabel(code: string, locale: Locale): string {
  const match = OBSERVATION_CATEGORIES.find(
    item => item.code === code || item.legacyAliases.includes(code),
  )
  if (!match) return code
  return locale === 'en' ? match.labelEn : match.labelAr
}
