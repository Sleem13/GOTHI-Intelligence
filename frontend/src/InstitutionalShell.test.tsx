import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Workspace } from './App'
import { LocaleProvider } from './i18n'
import type { Role, Session } from './governanceApi'

const makeSession = (role: Role): Session => ({
  csrf: 'synthetic-csrf',
  user: { id: `user-${role}`, username: `demo-${role}`, role, active: true },
})

function stubFetch() {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path.startsWith('/v1/reports?')) return Response.json([])
      if (path.startsWith('/v1/runs?')) return Response.json({ items: [], total: 0, limit: 20, offset: 0 })
      if (path.startsWith('/v2/critical-care/analytics')) {
        return Response.json({
          source_mode: 'empty',
          period_key: null,
          reference_period_key: null,
          days_in_month: null,
          approval_status: 'provisional',
          authority_policy: 'DOC-01_MASTER_AUTHORITATIVE_CC',
          clinical_context_disclaimer_ar:
            'ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة الحالات والمزيج المرضي ومراجعة طبية متخصصة، ولا يجوز تفسيرها بمفردها كحكم على جودة الرعاية.',
          clinical_context_disclaimer_en:
            'Clinical context guardrail: Critical care mortality counts and rates are descriptive operational indicators requiring case-mix, severity assessment, and clinical review.',
          empty_message_ar: 'لا توجد لقطة رعايات معتمدة متاحة للعرض التنفيذي حالياً.',
          empty_message_en: 'No approved Critical Care snapshot is currently available for executive viewing.',
          available_periods: [],
          reconciliation: { open_count: 0, resolved_count: 0, blocks_approval: false },
          snapshot: null,
          snapshots: [],
          summary: null,
          by_care_type: null,
          comparison: null,
          facility_comparison: [],
          specialty_comparison: [],
          occupancy_matrix: { columns: [], rows: [] },
          historical_trend: [],
          observations: [],
        })
      }
      if (path.startsWith('/v2/')) return Response.json({ items: [] })
      if (path.startsWith('/v1/copilot/')) return Response.json({ items: [], runs: [], tools: [] })
      return Response.json([])
    }),
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

describe('Checkpoint B2 simplified institutional navigation and role boundaries', () => {
  it('shows exactly 6 primary business sections to executive and hides operations/admin navigation', () => {
    stubFetch()
    render(
      <LocaleProvider>
        <Workspace session={makeSession('executive')} signOut={vi.fn()} />
      </LocaleProvider>,
    )
    const nav = screen.getByRole('navigation', { name: 'التنقل الرئيسي' })
    const buttons = within(nav).getAllByRole('button')
    expect(buttons.map(b => b.getAttribute('aria-label'))).toEqual([
      'الرئيسية',
      'الأنشطة الطبية',
      'الرعايات',
      'قوائم الانتظار',
      'الأجهزة والأعطال',
      'التقارير والمتابعة',
    ])
    expect(within(nav).queryByRole('button', { name: 'إدارة ومراجعة البيانات' })).toBeNull()
    expect(within(nav).queryByRole('button', { name: 'الإعدادات والصلاحيات' })).toBeNull()
    expect(within(nav).queryByRole('button', { name: 'مركز العمليات الذكية' })).toBeNull()
  })

  it('exposes Data Management to analyst and reserves Administration & Diagnostics strictly for admin', () => {
    stubFetch()
    const { rerender } = render(
      <LocaleProvider>
        <Workspace session={makeSession('analyst')} signOut={vi.fn()} />
      </LocaleProvider>,
    )
    const nav = screen.getByRole('navigation', { name: 'التنقل الرئيسي' })
    expect(within(nav).getByRole('button', { name: 'إدارة ومراجعة البيانات' })).toBeInTheDocument()
    expect(within(nav).queryByRole('button', { name: 'الإعدادات والصلاحيات' })).toBeNull()

    rerender(
      <LocaleProvider>
        <Workspace session={makeSession('admin')} signOut={vi.fn()} />
      </LocaleProvider>,
    )
    expect(within(nav).getByRole('button', { name: 'الإعدادات والصلاحيات' })).toBeInTheDocument()
  })

  it('provides contextual Copilot, executive presentation layout, and honest unavailable domain states', async () => {
    stubFetch()
    const user = userEvent.setup()
    render(
      <LocaleProvider>
        <Workspace session={makeSession('executive')} signOut={vi.fn()} />
      </LocaleProvider>,
    )

    // Switch to Critical Care and verify clinical-context mortality guardrail + honest C1 empty state
    await user.click(screen.getByRole('button', { name: 'الرعايات' }))
    expect(screen.getByRole('note')).toHaveTextContent('ضابط سياق إكلينيكي')
    expect(await screen.findByText('قطاع الرعايات · المرحلة C1')).toBeVisible()

    // Switch to Waiting Lists and verify honest unavailable state
    await user.click(screen.getByRole('button', { name: 'قوائم الانتظار' }))
    expect(screen.getByText(/لم يتم عرض أي بيانات افتراضية/)).toBeVisible()

    // Toggle Executive Presentation Mode
    await user.click(screen.getByRole('button', { name: 'وضع العرض' }))
    expect(screen.getByRole('region', { name: 'شريط وضع العرض' })).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'إنهاء وضع العرض' }))
    expect(screen.queryByRole('region', { name: 'شريط وضع العرض' })).toBeNull()

    // Open contextual Copilot from header and return cleanly
    await user.click(screen.getByRole('button', { name: 'المساعد الذكي' }))
    expect(screen.getByRole('heading', { name: 'المساعد الذكي المؤسسي' })).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'العودة إلى المساحة' }))
    expect(screen.getByRole('heading', { name: 'قوائم الانتظار' })).toBeVisible()

    // Switch to English LTR and verify navigation labels mirror cleanly
    await user.click(screen.getByRole('button', { name: 'English' }))
    expect(document.documentElement.getAttribute('dir')).toBe('ltr')
    expect(screen.getByRole('button', { name: 'Critical Care' })).toBeInTheDocument()
  })

  it('uses official Arabic & English Observations terminology and supports quick workspace search', async () => {
    stubFetch()
    const user = userEvent.setup()
    render(
      <LocaleProvider>
        <Workspace session={makeSession('executive')} signOut={vi.fn()} />
      </LocaleProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'التقارير والمتابعة' }))
    await user.click(screen.getByRole('button', { name: 'النتائج والمتابعة' }))
    expect(screen.getByText('الملاحظات الهامة والعاجلة')).toBeVisible()
    expect(screen.getByText('الملاحظات المزمنة')).toBeVisible()
    expect(screen.getByText('الملاحظات الهامة وغير العاجلة')).toBeVisible()
    expect(screen.getByText('الإيجابيات')).toBeVisible()
    expect(document.body.textContent).not.toContain('السلبيات')

    const search = screen.getByRole('searchbox', { name: 'بحث سريع في المساحات' })
    await user.type(search, 'الرعايات')
    await user.click(screen.getByRole('button', { name: 'الرعايات المركزة والمتوسطة' }))
    expect(screen.getByRole('heading', { level: 1, name: 'الرعايات' })).toBeVisible()
  })
})
