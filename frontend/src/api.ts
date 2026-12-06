export const UNITS = ['DEMO-A', 'DEMO-B', 'DEMO-C'] as const
export type Unit = typeof UNITS[number]
export type Column = 'unit' | 'day' | 'beds' | 'occupied'
export type FileKind = 'csv' | 'xlsx'

export interface Scope {
  start: string
  end: string
  expected_units: Unit[]
}
export interface Quality {
  input_rows: number
  valid_rows: number
  quarantined_rows: number
  issue_count: number
}
export type IssueCode = 'missing_value' | 'unknown_unit' | 'invalid_date' | 'date_out_of_scope'
  | 'invalid_integer' | 'negative_value' | 'value_too_large' | 'occupied_exceeds_capacity' | 'duplicate_unit_day'
export interface Issue {
  line: number
  code: IssueCode
  field: Column | null
}
export interface Gap {
  unit: Unit
  day: string
  status: 'missing' | 'invalid'
}
export interface EvidenceRow {
  line: number
  unit: Unit
  day: string
  beds: number
  occupied: number
}
interface ResultBase {
  schema_version: '1.0'
  synthetic_only: true
  source: { kind: 'demo' | FileKind; sha256: string | null; generator_version: 'seed-v1' | null;
    columns: Record<Column, number> | null }
  scope: Scope
  quality: Quality
}
export interface RunSummary extends ResultBase {
  id: string
  created_at: string
  status: 'analyzed'
}
export interface Run extends RunSummary {
  report_status: 'draft_requires_human_review'
  audit: { status: 'validated' | 'analyzed'; at: string }[]
  metrics: {
    expected_unit_days: number
    valid_unit_days: number
    completeness_pct: number
    period: { bed_days: number | null; occupied_bed_days: number | null; occupancy_pct: number | null }
    latest_day: { beds: number | null; occupied: number | null; occupancy_pct: number | null; reporting_units: number }
  }
}
export interface Preview extends ResultBase { issues: Issue[] }
export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}
export interface ImportInput {
  file: File
  kind: FileKind
  scope: Scope
  mapping: Record<Column, string>
}

let csrf: string | undefined
export function setCsrf(token?: string) { csrf = token }

const messages: Record<string, string> = {
  file_too_large: 'الحد الأقصى لحجم الملف هو ١ ميبيبايت.',
  upload_timeout: 'استغرق رفع الملف وقتاً أطول من المسموح. حاول مرة أخرى.',
  row_limit: 'يجب ألا يتجاوز الملف ١٬٠٠٠ سطر بعد العناوين.',
  unsupported_file_type: 'اختر ملف CSV أو XLSX.',
  malformed_csv: 'تحقق من ترميز UTF-8 والفواصل وعلامات الاقتباس والأعمدة الأربعة.',
  header_mismatch: 'طابق أسماء الأعمدة الأربعة مع عناوين السطر الأول في الملف.',
  unsupported_workbook: 'استخدم ورقة XLSX واحدة بلا صيغ أو روابط أو عناصر مضمنة.',
  invalid_metadata: 'تحقق من مطابقة الأعمدة والوحدات والفترة (١ إلى ٩٠ يوماً) وإقرار البيانات الاصطناعية.',
  invalid_request: 'تعذّر التحقق من الطلب. راجع المدخلات وحاول مرة أخرى.',
  run_not_found: 'تعذّر العثور على التشغيل المحدد.',
  storage_unavailable: 'قاعدة البيانات المحلية غير متاحة حالياً.',
  invalid_origin: 'افتح الواجهة المحلية لإرسال الطلب.',
  invalid_host: 'افتح عنوان التطبيق المحلي.',
  invalid_credentials: 'اسم المستخدم أو كلمة المرور غير صحيحة.',
  login_throttled: 'تعددت محاولات تسجيل الدخول. حاول بعد بضع دقائق.',
  authentication_required: 'سجّل الدخول للمتابعة.',
  forbidden: 'هذه العملية غير متاحة لدورك.',
  csrf_invalid: 'أعد تحميل الصفحة لتجديد الجلسة.',
  username_exists: 'اسم المستخدم موجود بالفعل.',
  report_not_found: 'تعذر العثور على نسخة التقرير.',
  author_required: 'هذه العملية متاحة لمؤلف التقرير فقط.',
  self_review: 'لا يمكن لمؤلف التقرير اتخاذ قرار مراجعته.',
  transition_invalid: 'تغيّرت حالة التقرير أو لا تسمح بهذا الإجراء.',
  review_comment_required: 'اكتب تعليقاً يحدد التغييرات المطلوبة.',
  quality_blocked: 'توجد مشاكل جودة تمنع الاعتماد حسب الإعدادات الحالية.',
  invalid_copilot_request: 'راجع نص السؤال والوحدات وفترة التشغيل.',
  copilot_busy: 'انتظر اكتمال أحد طلبات المساعد ثم حاول مجدداً.',
  confirmation_unavailable: 'انتهت صلاحية تأكيد المسودة أو سبق استخدامه.',
  execution_not_found: 'هذا التنفيذ غير متاح ضمن نطاقك.',
}

export function explainError(error: unknown): string {
  return error instanceof ApiError ? error.message : 'تعذّر الاتصال بالخدمة المحلية. تحقق من تشغيلها ثم حاول مرة أخرى.'
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message) }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let options = init
  if (csrf && init?.method && !['GET', 'HEAD', 'OPTIONS'].includes(init.method)) {
    const headers = new Headers(init.headers)
    headers.set('X-Gothi-CSRF', csrf)
    options = { ...init, headers }
  }
  const response = await fetch(path, options)
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { error?: { code?: string } } | null
    const code = payload?.error?.code
    const message = code && Object.hasOwn(messages, code) ? messages[code] : undefined
    if (response.status === 401 && path !== '/v1/session/login' && path !== '/v1/session') {
      window.dispatchEvent(new Event('gothi:session-expired'))
    }
    throw new ApiError(message ?? 'تعذّر إكمال طلب الخدمة المحلية.', response.status)
  }
  if (response.status === 204) return undefined as T
  return await response.json() as T
}

const runUrl = (id: string) => '/v1/runs/' + encodeURIComponent(id)
export const PAGE_SIZE = 20
const pageQuery = (offset: number) => '?limit=' + PAGE_SIZE + '&offset=' + offset

export const listRuns = (offset: number, signal?: AbortSignal) =>
  request<Page<RunSummary>>('/v1/runs' + pageQuery(offset), { signal })
export const getRun = (id: string, signal?: AbortSignal) => request<Run>(runUrl(id), { signal })
export const createDemo = () => request<Run>('/v1/runs/demo', { method: 'POST' })
export const getIssues = (id: string, offset: number, signal: AbortSignal) =>
  request<Page<Issue>>(runUrl(id) + '/issues' + pageQuery(offset), { signal })
export const getGaps = (id: string, offset: number, signal: AbortSignal) =>
  request<Page<Gap>>(runUrl(id) + '/gaps' + pageQuery(offset), { signal })
export const getRows = (id: string, offset: number, signal: AbortSignal) =>
  request<Page<EvidenceRow>>(runUrl(id) + '/rows' + pageQuery(offset), { signal })

function upload<T>(path: string, { file, kind, scope, mapping }: ImportInput) {
  return request<T>(path, {
    method: 'POST',
    headers: {
      'Content-Type': kind === 'csv' ? 'text/csv' : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      'X-Gothi-Import': JSON.stringify({ synthetic_only: true, scope, mapping }),
    },
    body: file,
  })
}
export const previewImport = (input: ImportInput) => upload<Preview>('/v1/imports/preview', input)
export const createImport = (input: ImportInput) => upload<Run>('/v1/runs/import', input)
