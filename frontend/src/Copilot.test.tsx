import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { Copilot } from './Copilot'
import type { Execution, Reference } from './copilotApi'

const reference: Reference = {
  run_id: 'synthetic-run', start: '2026-02-01', end: '2026-02-04', facilities: ['DEMO-A', 'DEMO-B'],
  source: { kind: 'demo', sha256: null, generator_version: 'seed-v1', columns: null },
  report_id: null, report_version: null, snapshot_sha256: null, report_status: null,
}
const queued: Execution = {
  id: 'synthetic-execution', actor_id: 'synthetic-actor', correlation_id: 'synthetic-request',
  created_at: '2026-02-01T00:00:00Z', state: 'QUEUED', language: 'en', provider: 'deterministic',
  model: null, provider_error: null, intent: null, agent: null, agent_version: '1.0.0',
  verifier_version: '1.0.0', evidence: 'pending', tools: [], answer: null, error: null, duration_ms: null,
}

afterEach(() => vi.unstubAllGlobals())

it('submits a scoped English question and loads verified evidence through polling', async () => {
  const complete = { ...queued, state: 'SUCCEEDED', evidence: 'verified', intent: 'capacity',
    answer: { message: 'Capacity and coverage from validated unit-days.', facts: [{
      tool: 'capacity', references: [reference], definitions: [], groups: [], rows: [],
      alerts: [], gaps: [], issues: [], draft: null,
    }] } }
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/catalog')) return Response.json({ facilities: reference.facilities,
      runs: [reference], reports: [], provider: 'deterministic', model: null })
    if (path.endsWith('/runs') && init?.method === 'POST') return Response.json(queued, { status: 202 })
    if (path.endsWith('/synthetic-execution')) return Response.json(complete)
    throw Error('Unexpected request')
  })
  vi.stubGlobal('fetch', fetchMock)
  const user = userEvent.setup()
  render(<Copilot role="analyst"/>)
  await user.selectOptions(await screen.findByRole('combobox', { name: 'اللغة' }), 'en')
  await screen.findByRole('option', { name: /2026-02-01/ })
  await user.selectOptions(screen.getByRole('combobox', { name: 'Saved run or report version' }), 'synthetic-run')
  await user.click(screen.getByRole('checkbox', { name: 'DEMO-B' }))
  await user.click(screen.getByRole('button', { name: 'What is the weighted occupancy?' }))
  await user.click(screen.getByRole('button', { name: 'Send question' }))
  expect(await screen.findByText('Capacity and coverage from validated unit-days.')).toBeVisible()
  const result = within(screen.getByRole('region', { name: 'Conversation' }))
  const opener = result.getByRole('button', { name: 'Evidence references' })
  await user.click(opener)
  expect(result.getByRole('dialog', { name: 'Evidence references' })).toBeVisible()
  expect(result.getByRole('link', { name: 'Open technical evidence record (JSON, new window)' })).toHaveAttribute('href', '/v1/copilot/runs/synthetic-execution')
  await user.click(result.getByRole('button', { name: 'Close' }))
  expect(result.queryByRole('dialog')).toBeNull()
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')?.[1]
  expect(JSON.parse(String(post?.body))).toMatchObject({
    language: 'en', selection: { run_id: 'synthetic-run', facilities: ['DEMO-A'], start: '2026-02-01', end: '2026-02-04' },
  })
})

it('keeps the draft creation action behind an explicit confirmation', async () => {
  const proposed = { ...queued, language: 'ar', state: 'AWAITING_CONFIRMATION',
    answer: { message: 'راجع الأدلة ثم أكّد إنشاء المسودة.', facts: [] } }
  const confirmed = { ...queued, language: 'ar', state: 'SUCCEEDED',
    answer: { message: 'أُنشئت المسودة.', facts: [] } }
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/catalog')) return Response.json({ runs: [reference], reports: [], provider: 'deterministic' })
    if (path.endsWith('/runs') && init?.method === 'POST') return Response.json(queued, { status: 202 })
    if (path.endsWith('/confirm') && init?.method === 'POST') return Response.json(confirmed)
    if (path.endsWith('/synthetic-execution')) return Response.json(proposed)
    throw Error('Unexpected request')
  })
  vi.stubGlobal('fetch', fetchMock)
  const user = userEvent.setup()
  render(<Copilot role="admin"/>)
  await screen.findByRole('option', { name: /2026-02-01/ })
  await user.selectOptions(screen.getByRole('combobox', { name: 'التشغيل أو إصدار التقرير' }), 'synthetic-run')
  await user.click(screen.getByRole('button', { name: 'جهّز مسودة تقرير' }))
  await user.click(screen.getByRole('button', { name: 'إرسال السؤال' }))
  const confirm = await screen.findByRole('button', { name: 'تأكيد إنشاء المسودة' })
  expect(fetchMock.mock.calls.filter(([path]) => path.endsWith('/confirm'))).toHaveLength(0)
  await user.click(confirm)
  expect(await screen.findByText('أُنشئت المسودة.')).toBeVisible()
  const call = fetchMock.mock.calls.find(([path]) => path.endsWith('/confirm'))
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({ confirmed: true })
})

it('links an abstention to supported questions for the current role', async () => {
  const abstained = { ...queued, state: 'ABSTAINED', evidence: 'not_applicable', error: 'forecast_unsupported',
    answer: { message: 'Forecasts are unavailable.', facts: [] } }
  vi.stubGlobal('fetch', vi.fn(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/catalog')) return Response.json({ runs: [], reports: [], provider: 'deterministic' })
    if (path.endsWith('/runs') && init?.method === 'POST') return Response.json(queued, { status: 202 })
    if (path.endsWith('/synthetic-execution')) return Response.json(abstained)
    throw Error('Unexpected request')
  }))
  const user = userEvent.setup()
  render(<Copilot role="reviewer"/>)
  await user.selectOptions(await screen.findByRole('combobox', { name: 'اللغة' }), 'en')
  const suggestions = screen.getByRole('group', { name: 'Suggested questions' })
  expect(within(suggestions).getByRole('button', { name: 'What is the data completeness?' })).toBeVisible()
  expect(within(suggestions).queryByRole('button', { name: 'Prepare a report draft' })).not.toBeInTheDocument()
  await user.type(screen.getByRole('textbox', { name: 'Question' }), 'Forecast capacity')
  await user.click(screen.getByRole('button', { name: 'Send question' }))
  expect(await screen.findByText('Forecasts are unavailable.')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Choose a suggested question' })).toHaveAttribute('href', '#copilot-suggestions')
})
