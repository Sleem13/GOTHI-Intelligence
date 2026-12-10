import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Workspace } from './App'
import { Reporting } from './Reporting'
import type { Run } from './api'
import type { Session } from './governanceApi'

const session: Session = { user: { id: 'synthetic-admin-id', username: 'demo-admin', role: 'admin', active: true }, csrf: '' }
const signOut = async () => undefined

const run: Run = {
  schema_version: '1.0', synthetic_only: true, id: '8bda943f-485c-455d-93e2-142ec762b744',
  created_at: '2026-01-02T10:00:00Z', status: 'analyzed', report_status: 'draft_requires_human_review',
  scope: { start: '2026-01-01', end: '2026-01-02', expected_units: ['DEMO-A', 'DEMO-B'] },
  source: { kind: 'demo', sha256: null, generator_version: 'seed-v1', columns: null },
  quality: { input_rows: 4, valid_rows: 3, quarantined_rows: 1, issue_count: 1 },
  metrics: {
    expected_unit_days: 4, valid_unit_days: 3, completeness_pct: 75,
    period: { bed_days: 110, occupied_bed_days: 60, occupancy_pct: 54.55 },
    latest_day: { beds: 0, occupied: 0, occupancy_pct: null, reporting_units: 1 },
  },
  audit: [],
}
const issue = { line: 5, code: 'invalid_integer', field: 'occupied' }
const page = (items: unknown[]) => ({ items, total: items.length, limit: 20, offset: 0 })
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

function defaultInstitutionalMock(path: string): Response | null {
  if (path.startsWith('/v1/reports?')) return json([])
  if (path.startsWith('/v2/')) return json({ items: [] })
  return null
}

afterEach(() => vi.unstubAllGlobals())

describe('synthetic capacity workflow', () => {
  it('closes compact navigation and focuses the destination heading', async () => {
    vi.stubGlobal('fetch', vi.fn(async (path: string) => defaultInstitutionalMock(path) ?? json(page([]))))
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    const navigation = screen.getByRole('button', { name: /^التنقل$/ })
    expect(navigation).toHaveAttribute('aria-expanded', 'false')
    await user.click(navigation)
    expect(navigation).toHaveAttribute('aria-expanded', 'true')
    await user.click(screen.getByRole('button', { name: 'إدارة ومراجعة البيانات' }))
    expect(navigation).toHaveAttribute('aria-expanded', 'false')
    expect(screen.getByRole('heading', { name: 'إدارة ومراجعة البيانات' })).toHaveFocus()
  })

  it('creates a real API-backed dashboard and shows issue and gap evidence', async () => {
    let created = false
    const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
      const fallback = defaultInstitutionalMock(path)
      if (fallback) return fallback
      if (path.startsWith('/v1/runs?')) return json(page(created ? [run] : []))
      if (path === '/v1/runs/demo' && init?.method === 'POST') {
        created = true
        return json(run, 201)
      }
      if (path.includes('/issues?')) return json(page([issue]))
      if (path.includes('/gaps?')) return json(page([{ unit: 'DEMO-B', day: '2026-01-02', status: 'invalid' }]))
      if (path === '/v1/runs/' + run.id) return json(run)
      throw new Error('Unexpected route: ' + path)
    })
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    await user.click(screen.getByRole('button', { name: 'اللقطة التنفيذية' }))
    expect(await screen.findByText('لا توجد تشغيلات محفوظة')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'تحميل مجموعة العرض' }))
    expect(await screen.findByText('الإشغال المرجّح')).toBeVisible()
    expect(within(screen.getByRole('region', { name: 'المؤشرات' })).getByText(/٥٤[٫.]٥٥/)).toBeVisible()
    expect(screen.getByText('غير معرّفة')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'عرض جودة البيانات' }))
    expect(await screen.findByText('عدد صحيح مطلوب')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'أيام الوحدات الناقصة' }))
    expect(within(await screen.findByRole('table', { name: 'أيام الوحدات الناقصة' })).getByText('غير صالح')).toBeVisible()
  })

  it('requires a preview and invalidates it when the inputs change', async () => {
    const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
      const fallback = defaultInstitutionalMock(path)
      if (fallback) return fallback
      if (path.startsWith('/v1/runs?')) return json(page([]))
      if (path === '/v1/imports/preview' && init?.method === 'POST') return json({ quality: run.quality, issues: [issue] })
      if (path === '/v1/runs/import' && init?.method === 'POST') return json(run, 201)
      if (path === '/v1/runs/' + run.id) return json(run)
      throw new Error('Unexpected route: ' + path)
    })
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    await user.click(screen.getByRole('button', { name: 'إدارة ومراجعة البيانات' }))
    await user.click(screen.getByRole('button', { name: 'مجموعات البيانات' }))
    await user.click(screen.getByRole('button', { name: 'استيراد البيانات' }))
    const file = new File(['unit,day,beds,occupied'], 'synthetic.csv', { type: 'text/csv' })
    await user.upload(screen.getByLabelText('اختيار ملف اصطناعي'), file)
    fireEvent.change(screen.getByLabelText('بداية الفترة'), { target: { value: '2026-01-01' } })
    fireEvent.change(screen.getByLabelText('نهاية الفترة'), { target: { value: '2026-01-02' } })
    await user.click(screen.getByLabelText('DEMO-A'))
    await user.click(screen.getByLabelText(/أؤكد/))
    const form = screen.getByRole('button', { name: 'معاينة التحقق' }).closest('form')!
    fireEvent.submit(form)
    expect(await screen.findByText('نتيجة المعاينة')).toBeVisible()

    await user.click(screen.getByLabelText('DEMO-B'))
    expect(screen.queryByText('نتيجة المعاينة')).not.toBeInTheDocument()
    fireEvent.submit(form)
    await user.click(await screen.findByRole('button', { name: 'حفظ التشغيل وتحليله' }))
    expect(await screen.findByText('الإشغال المرجّح')).toBeVisible()
    const saved = fetchMock.mock.calls.find(([path]) => path === '/v1/runs/import')?.[1]
    expect(saved?.body).toBe(file)
    expect(JSON.parse(new Headers(saved?.headers).get('x-gothi-import')!)).toMatchObject({
      synthetic_only: true, scope: { expected_units: ['DEMO-A', 'DEMO-B'] },
    })
  })

  it('reports a local API error and retries', async () => {
    let attempts = 0
    const fetchMock = vi.fn(async (path: string) => {
      const fallback = defaultInstitutionalMock(path)
      if (fallback) return fallback
      if (path.startsWith('/v1/runs?')) {
        attempts += 1
        return attempts === 1 ? json({ error: { code: 'storage_unavailable' } }, 503) : json(page([]))
      }
      return json(page([]))
    })
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    await user.click(screen.getByRole('button', { name: 'اللقطة التنفيذية' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('قاعدة البيانات المحلية غير متاحة')
    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }))
    expect(await screen.findByText('لا توجد تشغيلات محفوظة')).toBeVisible()
  })

  it('explains unsupported mapped headers before making an upload request', async () => {
    const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
      new Headers(init?.headers)
      const fallback = defaultInstitutionalMock(path)
      if (fallback) return fallback
      if (path.startsWith('/v1/runs?')) return json(page([]))
      throw new Error('Unexpected request: ' + path)
    })
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    await user.click(screen.getByRole('button', { name: 'إدارة ومراجعة البيانات' }))
    await user.click(screen.getByRole('button', { name: 'مجموعات البيانات' }))
    await user.click(screen.getByRole('button', { name: 'استيراد البيانات' }))
    await user.upload(screen.getByLabelText('اختيار ملف اصطناعي'), new File(['unit,day,beds,occupied'], 'synthetic.csv'))
    fireEvent.change(screen.getByLabelText('بداية الفترة'), { target: { value: '2026-01-01' } })
    fireEvent.change(screen.getByLabelText('نهاية الفترة'), { target: { value: '2026-01-02' } })
    await user.click(screen.getByLabelText('DEMO-A'))
    await user.click(screen.getByLabelText(/أؤكد/))
    await user.clear(screen.getByRole('textbox', { name: 'الوحدة' }))
    await user.type(screen.getByRole('textbox', { name: 'الوحدة' }), 'الوحدة')
    fireEvent.submit(screen.getByRole('button', { name: 'معاينة التحقق' }).closest('form')!)
    expect(await screen.findByRole('alert')).toHaveTextContent('استخدم أسماء أعمدة بأحرف لاتينية')
    expect(fetchMock.mock.calls.some(([path]) => path === '/v1/imports/preview')).toBe(false)
  })

  it('keeps the loading state visible until run history resolves', async () => {
    let resolveHistory!: (response: Response) => void
    const pending = new Promise<Response>(resolve => { resolveHistory = resolve })
    vi.stubGlobal('fetch', vi.fn((path: string) => {
      if (path.startsWith('/v1/runs?')) return pending
      return Promise.resolve(defaultInstitutionalMock(path) ?? json(page([])))
    }))
    const user = userEvent.setup()
    render(<Workspace session={session} signOut={signOut}/>)
    await user.click(screen.getByRole('button', { name: 'اللقطة التنفيذية' }))
    expect(screen.getByRole('status')).toHaveTextContent('جارٍ تحميل التشغيلات')
    expect(screen.queryByText('لا توجد تشغيلات محفوظة')).not.toBeInTheDocument()
    resolveHistory(json(page([])))
    expect(await screen.findByText('لا توجد تشغيلات محفوظة')).toBeVisible()
  })
})

it('allows returning from an empty report page', async () => {
  const reports = Array.from({ length: 30 }, (_, index) => ({
    report_id: `synthetic-${index}`, version: 1, status: 'SUBMITTED', created_at: run.created_at,
  }))
  vi.stubGlobal('fetch', vi.fn(async (path: string) => json(path.includes('offset=30') ? [] : reports)))
  const user = userEvent.setup()
  render(<Reporting user={session.user} queue runs={[]}/> )
  await user.click(await screen.findByRole('button', { name: 'التالي' }))
  expect(await screen.findByText('لا توجد تقارير بانتظار المراجعة.')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'السابق' }))
  expect(await screen.findByRole('table', { name: 'قائمة المراجعة' })).toBeVisible()
})
