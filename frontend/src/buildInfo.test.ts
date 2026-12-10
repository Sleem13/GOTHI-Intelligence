import { describe, expect, it } from 'vitest'
import { evaluateCompatibility } from './buildInfo'
import type { BackendBuildIdentity, FrontendBuildIdentity } from './buildInfo'

const baseFe: FrontendBuildIdentity = {
  appVersion: '2.0.0-phase-c1',
  apiContractVersion: 'v1+v2',
  gitBranch: 'feature/critical-care-vertical-slice',
  gitCommit: '1111111222222233333334444444555555566666',
  gitCommitShort: '1111111',
  buildTimestamp: '2026-12-10T10:00:00Z',
  frontendBuildId: 'gothi-fe-1111111-abc123',
}

const baseBe: BackendBuildIdentity = {
  app_version: '2.0.0-phase-c1',
  api_contract_version: 'v1+v2',
  schema_version: 6,
  storage_backend: 'sqlite',
  git_branch: 'feature/critical-care-vertical-slice',
  git_commit: '1111111222222233333334444444555555566666',
  git_commit_short: '1111111',
  git_available: true,
  build_timestamp: '2026-12-10T10:00:00Z',
  backend_runtime_id: 'gothi-be-1111111-deadbeef',
  data_classification: 'synthetic_demonstration',
}

describe('buildInfo compatibility evaluation', () => {
  it('marks identical commit and API contract as compatible', () => {
    const res = evaluateCompatibility(baseFe, baseBe)
    expect(res.state).toBe('compatible')
  })

  it('flags mismatched commits as version mismatch', () => {
    const res = evaluateCompatibility(baseFe, {
      ...baseBe,
      git_commit: '9999999888888877777776666666555555544444',
      git_commit_short: '9999999',
    })
    expect(res.state).toBe('mismatch')
  })

  it('reports explicit unverified state when git metadata is unavailable', () => {
    const res = evaluateCompatibility(
      { ...baseFe, gitCommit: 'unavailable', gitCommitShort: 'unavailable' },
      baseBe,
    )
    expect(res.state).toBe('unverified')
  })
})
