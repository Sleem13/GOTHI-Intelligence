import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App, Workspace } from './App'
import { OccupancyTrend } from './ReportCharts'

afterEach(() => vi.unstubAllGlobals())

it('toggles password visibility without submitting or losing the entered value', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 401 })))
  const user = userEvent.setup()
  render(<App/>)
  const password = await screen.findByLabelText('كلمة المرور')
  await user.type(password, 'synthetic example')
  await user.click(screen.getByRole('button', { name: 'إظهار كلمة المرور' }))
  expect(password).toHaveAttribute('type', 'text')
  await user.click(screen.getByRole('button', { name: 'إخفاء كلمة المرور' }))
  expect(password).toHaveAttribute('type', 'password')
  expect(password).toHaveValue('synthetic example')
  expect(fetch).toHaveBeenCalledTimes(1)
})

it('retains accessible navigation and role-limited profile controls in the compact rail', async () => {
  vi.stubGlobal('fetch', vi.fn(async (path: string) => Response.json(path === '/v1/command/catalog' ? { runs: [], reports: [], facilities: [] } : [])))
  const user = userEvent.setup()
  render(<Workspace session={{ csrf: 'test', user: { id: 'viewer', username: 'demo-executive', role: 'executive', active: true } }} signOut={vi.fn()}/>)
  await user.click(screen.getByRole('button', { name: 'طي القائمة' }))
  expect(screen.getByRole('button', { name: 'توسيع القائمة' })).toHaveAttribute('aria-expanded', 'false')
  expect(screen.getByRole('button', { name: 'التقارير والمتابعة' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'إدارة ومراجعة البيانات' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'الإعدادات والصلاحيات' })).toBeNull()
  await user.click(screen.getByRole('button', { name: /demo-executive/ }))
  expect(screen.getByRole('button', { name: 'خروج' })).toBeVisible()
})

it('distinguishes a zero observation from an undefined date and exposes keyboard-readable values', async () => {
  const user = userEvent.setup()
  render(<OccupancyTrend points={[{ day: '2026-04-01', rate: 0 }, { day: '2026-04-02', rate: null },
    { day: '2026-04-03', rate: 75 }]}/>)
  await user.click(screen.getByRole('button', { name: /2026-04-02/ }))
  expect(screen.getByRole('status')).toHaveTextContent('غير معرّفة')
  await user.click(screen.getByRole('button', { name: /2026-04-01/ }))
  expect(screen.getByRole('status')).toHaveTextContent('٠٪')
})
