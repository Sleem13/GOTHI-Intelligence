import { describe, expect, it } from 'vitest'
import { commandQuery } from './commandContext'
describe('command scope', () => {
  it('keeps a frozen version and facility on drill-down', () => {
    expect(commandQuery({source:'report:abc:2', facility:'DEMO-B', start:'2026-04-02', end:''}).toString()).toBe('report_id=abc&version=2&facility=DEMO-B&start=2026-04-02')
  })
  it('uses only the run when resetting filters', () => {
    expect(commandQuery({source:'run:abc',facility:'',start:'',end:''}).toString()).toBe('run_id=abc')
  })
})
