export const templates={daily:'الموجز اليومي',weekly:'الأداء الأسبوعي',monthly:'الأداء الشهري',quarterly:'المراجعة ربع السنوية',annual:'التقرير السنوي',capacity:'السعة والإشغال',comparison:'مقارنة المنشآت',quality:'جودة البيانات',approvals:'المراجعة والاعتماد',custom:'تقرير مخصص'}
export const metrics={available:'أيام الأسرة المتاحة',occupied:'أيام الأسرة المشغولة',occupancy:'الإشغال المرجّح %',completeness:'اكتمال البيانات %'}
export const sections={facilities:'مقارنة المنشآت',trend:'التحليل اليومي',quality:'جودة البيانات',approvals:'سجل الاعتماد',evidence:'الأدلة',dictionary:'قاموس المؤشرات',comparison:'الفترة المقارنة',source:'بيانات المصدر'}
export const presets:Record<string,string[]>={daily:['facilities','quality','evidence'],weekly:['trend','comparison','facilities','evidence'],monthly:['trend','facilities','quality','evidence'],quarterly:['comparison','facilities','trend','dictionary'],annual:['trend','quality','dictionary','evidence'],capacity:['trend','facilities','source','evidence'],comparison:['facilities','comparison','evidence'],quality:['quality','source','evidence'],approvals:['approvals','evidence'],custom:Object.keys(sections)}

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
  const format = typeof raw.format === 'string' && ['xlsx','pptx','pdf','svg','png'].includes(raw.format) ? raw.format : 'xlsx'
  const chart = typeof raw.chart === 'string' && ['line','bar','none'].includes(raw.chart) ? raw.chart : 'bar'
  return {
    template, format, chart,
    metrics: selection(raw.metrics, defaultMetrics, defaultMetrics, false),
    sections: selection(raw.sections, Object.keys(sections), presets[template], true),
    landscape: raw.landscape === true,
    wide: raw.wide !== false,
  }
}

export function loadLayout(): StudioLayout {
  try { return validateLayout(JSON.parse(localStorage.getItem(key) ?? '{}')) }
  catch { return validateLayout({}) }
}

export function saveLayout(layout: StudioLayout) {
  // Persist display choices only. Scope, report, people and evidence are never serialized.
  localStorage.setItem(key, JSON.stringify(validateLayout(layout)))
}
