import { request } from './api'
import type { EvidenceRow, Gap, Issue, RunSummary, Unit } from './api'
import type { Alert, BlockingCode, Definition, Group, ReportState, Version } from './governanceApi'

export type Language = 'ar' | 'en'
export type Provider = 'deterministic' | 'local' | 'external'
export type ExecutionState = 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'ABSTAINED' | 'REFUSED' | 'FAILED'
  | 'CANCELLED' | 'AWAITING_CONFIRMATION'

export interface ScopeSelection {
  run_id?: string; facilities?: Unit[]; start?: string; end?: string; report_id?: string; report_version?: number
}
export interface Reference {
  run_id: string; source: RunSummary['source']; start: string; end: string; facilities: Unit[]
  report_id: string | null; report_version: number | null; snapshot_sha256: string | null; report_status: ReportState | null
}
export interface ToolSummary {
  name: string; version: string; access: 'read' | 'write'; outcome: string; duration_ms: number
}
export interface Fact {
  tool: string; references: Reference[]; definitions: Definition[]; groups: Group[]; rows: EvidenceRow[]
  issues: Issue[]; gaps: Gap[]; alerts: Omit<Alert, 'run_id' | 'acknowledgment'>[]; draft: Version | null
  blocking_rules: BlockingCode[]
  truncated: boolean
}
export interface Execution {
  id: string; actor_id: string; correlation_id: string; created_at: string; state: ExecutionState
  intent: string | null; agent: string | null; agent_version: string; verifier_version: string; language: Language
  provider: Provider; model: string | null; provider_error: string | null
  evidence: 'pending' | 'verified' | 'rejected' | 'not_applicable'; tools: ToolSummary[]
  error: string | null; duration_ms: number | null; answer: {message: string; facts: Fact[]} | null
}
export interface Catalog {
  facilities: Unit[]; runs: Reference[]; reports: Reference[]; provider: Provider; model: string | null
}
export interface AgentCatalog {
  agents: { name: string; version: string; capabilities: string[] }[]
  tools: { name: string; version: string; access: string; timeout_seconds: number }[]
}
export const activeExecution = (state: ExecutionState) => state === 'QUEUED' || state === 'RUNNING'
export const cancellableExecution = (state: ExecutionState) => activeExecution(state) || state === 'AWAITING_CONFIRMATION'

const path = '/v1/copilot'
export const executionPath = (id: string) => path + '/runs/' + encodeURIComponent(id)
const grantPath = (id: string) => path + '/facilities/' + encodeURIComponent(id)
function write<T>(url: string, method: 'POST' | 'PUT', body?: unknown) {
  return request<T>(url, body === undefined ? { method } : {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
}
export const getCatalog = (signal: AbortSignal) => request<Catalog>(path + '/catalog', { signal })
export const submitQuestion = (question: string, language: Language, selection: ScopeSelection) =>
  write<Execution>(path + '/runs', 'POST', { question, language, selection })
export const getExecution = (id: string, signal?: AbortSignal) => request<Execution>(executionPath(id), { signal })
export const cancelExecution = (id: string) => write<Execution>(executionPath(id) + '/cancel', 'POST')
export const confirmDraft = (id: string) => write<Execution>(executionPath(id) + '/confirm', 'POST', { confirmed: true })
export const listExecutions = (offset: number, all: boolean, signal: AbortSignal) =>
  request<Execution[]>(path + '/runs?offset=' + offset + '&all_actors=' + all, { signal })
export const listAgents = (signal: AbortSignal) => request<AgentCatalog>(path + '/agents', { signal })
export const getGrant = (id: string, signal: AbortSignal) => request<{ facilities: Unit[] }>(grantPath(id), { signal })
export const saveGrant = (id: string, facilities: Unit[]) =>
  write<{ facilities: Unit[] }>(grantPath(id), 'PUT', { facilities })

export const stateLabels: Record<ExecutionState, [string, string]> = {
  QUEUED: ['في قائمة الانتظار', 'Queued'], RUNNING: ['جارٍ تنفيذ الطلب', 'Running'],
  SUCCEEDED: ['اكتمل', 'Completed'], ABSTAINED: ['تعذّر تقديم إجابة', 'Abstained'],
  REFUSED: ['الطلب مرفوض', 'Request refused'], FAILED: ['تعذّر التنفيذ', 'Failed'],
  CANCELLED: ['أُلغي', 'Cancelled'], AWAITING_CONFIRMATION: ['بانتظار التأكيد', 'Awaiting confirmation'],
}
