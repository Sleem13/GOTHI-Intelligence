import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  document.documentElement.lang = 'ar'
  document.documentElement.dir = 'rtl'
})

describe('Bilingual Arabic/English localization and RTL/LTR switching', () => {
  it('defaults to Arabic RTL and toggles cleanly to English LTR and back on login screen', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 401 })))
    const user = userEvent.setup()
    render(<App />)

    expect(await screen.findByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible()
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')

    await user.click(screen.getByRole('button', { name: 'التبديل إلى اللغة الإنجليزية' }))
    expect(screen.getByRole('heading', { name: 'Sign In' })).toBeVisible()
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')
    expect(localStorage.getItem('gothi.ui.locale.v1')).toBe('en')

    await user.click(screen.getByRole('button', { name: 'Switch interface to Arabic' }))
    expect(screen.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible()
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
  })
})
