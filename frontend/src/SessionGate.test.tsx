import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from './App'
import { setCsrf } from './api'

afterEach(() => { vi.unstubAllGlobals(); setCsrf() })

it('authenticates through the login screen and limits an executive to published reports', async () => {
  const csrf = 'synthetic-test-session-proof'
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/v1/session') return new Response('{}', { status: 401 })
    if (path === '/v1/session/login') return Response.json({
      user: { id: 'example-executive', username: 'demo-viewer', role: 'executive', active: true }, csrf,
    })
    if (path.startsWith('/v1/reports?')) return Response.json([])
    if (path === '/v1/session/logout' && new Headers(init?.headers).get('x-gothi-csrf') === csrf) {
      return new Response(null, { status: 204 })
    }
    throw new Error('Unexpected route')
  })
  vi.stubGlobal('fetch', fetchMock)
  const user = userEvent.setup()
  render(<App/>)
  await user.type(await screen.findByLabelText('اسم المستخدم'), 'demo-viewer')
  await user.type(screen.getByLabelText('كلمة المرور'), 'synthetic input for mock')
  await user.click(screen.getByRole('button', { name: 'دخول' }))
  await user.click(await screen.findByRole('button',{name:'الرئيسية'}))
  expect(await screen.findByText('لا توجد تقارير معتمدة تجريبياً.')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'الإدارة والحوكمة' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'إدارة البيانات' })).not.toBeInTheDocument()
  expect(fetchMock.mock.calls.some(([path]) => path.startsWith('/v1/runs'))).toBe(false)
  await user.click(screen.getByText('demo-viewer'))
  await user.click(screen.getByRole('button', { name: 'خروج' }))
  expect(await screen.findByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible()
})
