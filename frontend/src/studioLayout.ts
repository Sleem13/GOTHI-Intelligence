import type { Locale } from './i18n'

export const templates = {
  daily: 'الموجز اليومي', weekly: 'الأداء الأسبوعي', monthly: 'الأداء الشهري',
  quarterly: 'المراجعة ربع السنوية', annual: 'التقرير السنوي', capacity: 'السعة والإشغال',
  comparison: 'مقارنة المنشآت', quality: 'جودة البيانات', approvals: 'المراجعة والاعتماد', custom: 'تقرير مخصص',
}
export const templatesEn: Record<keyof typeof templates, string> = {
  daily: 'Daily Executive Brief', weekly: 'Weekly Performance', monthly: 'Monthly Performance',
  quarterly: 'Quarterly Review', annual: 'Annual Report', capacity: 'Capacity & Occupancy',
  comparison: 'Facility Comparison', quality: 'Data Quality', approvals: 'Review & Approvals', custom: 'Custom Report',
}
export const metrics = {
  available: 'أيام الأسرة المتاحة', occupied: 'أيام الأسرة المشغولة',
  occupancy: 'الإشغال المرجّح %', completeness: 'اكتمال البيانات %',
}
export const metricsEn: Record<keyof typeof metrics, string> = {
  available: 'Available Bed-Days', occupied: 'Occupied Bed-Days',
  occupancy: 'Weighted Occupancy %', completeness: 'Data Completeness %',
}
export const sections = {
  performance: 'بطاقة أداء المنشآت', geography: 'التوزيع الجغرافي',
  facilities: 'مقارنة المنشآت', trend: 'التحليل اليومي', quality: 'جودة البيانات',
  approvals: 'سجل الاعتماد', evidence: 'الأدلة', dictionary: 'قاموس المؤشرات',
  comparison: 'الفترة المقارنة', source: 'بيانات المصدر',
}
export const sectionsEn: Record<keyof typeof sections, string> = {
  performance: 'Performance Scorecard', geography: 'Geographic Overview',
  facilities: 'Facility Comparison', trend: 'Daily Analysis', quality: 'Data Quality',
  approvals: 'Approval History', evidence: 'Evidence', dictionary: 'KPI Dictionary',
  comparison: 'Period Comparison', source: 'Authorized Source Data',
}
export const presets: Record<string, string[]> = {
  daily: ['performance', 'facilities', 'quality', 'evidence'],
  weekly: ['performance', 'trend', 'comparison', 'facilities', 'evidence'],
  monthly: ['performance', 'trend', 'facilities', 'quality', 'evidence'],
  quarterly: ['performance', 'comparison', 'facilities', 'trend', 'dictionary'],
  annual: ['performance', 'geography', 'trend', 'quality', 'dictionary', 'evidence'],
  capacity: ['performance', 'trend', 'facilities', 'source', 'evidence'],
  comparison: ['performance', 'facilities', 'comparison', 'evidence'],
  quality: ['quality', 'source', 'evidence'],
  approvals: ['approvals', 'evidence'],
  custom: Object.keys(sections),
}

export function templateLabels(locale: Locale): Record<string, string> {
  return locale === 'en' ? templatesEn : templates
}
export function metricLabels(locale: Locale): Record<string, string> {
  return locale === 'en' ? metricsEn : metrics
}
export function sectionLabels(locale: Locale): Record<string, string> {
  return locale === 'en' ? sectionsEn : sections
}

const key = 'gothi.studio.layout.v1'
const defaultMetrics = Object.keys(metrics)

export interface StudioLayout {
  template: string
  format: string
  metrics: string[]
  sections: string[]
  chart: string
  landscape: boolean
  wide: boolean
  language?: Locale
}

function selection(value: unknown, allowed: string[], fallback: string[], allowEmpty: boolean): string[] {
  if (!Array.isArray(value)) return [...fallback]
  const items = Array.from(new Set(value.filter((item): item is string =>
    typeof item === 'string' && allowed.includes(item))))
  return items.length || allowEmpty ? items : [...fallback]
}

export function validateLayout(input: unknown): StudioLayout {
  const raw = input && typeof input === 'object' ? input as Record<string, unknown> : {}
  const template = typeof raw.template === 'string' && Object.hasOwn(templates, raw.template) ? raw.template : 'daily'
  const format = typeof raw.format === 'string' && ['xlsx', 'pptx', 'pdf', 'svg', 'png'].includes(raw.format) ? raw.format : 'xlsx'
  const chart = typeof raw.chart === 'string' && ['line', 'bar', 'none'].includes(raw.chart) ? raw.chart : 'bar'
  const result: StudioLayout = {
    template, format, chart,
    metrics: selection(raw.metrics, defaultMetrics, defaultMetrics, false),
    sections: selection(raw.sections, Object.keys(sections), presets[template], true),
    landscape: raw.landscape === true,
    wide: raw.wide !== false,
  }
  if (raw.language === 'ar' || raw.language === 'en') {
    result.language = raw.language
  }
  return result
}

export function loadLayout(): StudioLayout {
  try { return validateLayout(JSON.parse(localStorage.getItem(key) ?? '{}')) }
  catch { return validateLayout({}) }
}

export function saveLayout(layout: StudioLayout) {
  // Persist display choices only. Scope, report, people and evidence are never serialized.
  localStorage.setItem(key, JSON.stringify(validateLayout(layout)))
}
