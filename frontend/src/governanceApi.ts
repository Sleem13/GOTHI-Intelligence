import { request } from './api'
import type { Gap, Issue, IssueCode, Run, RunSummary } from './api'

export type Role = 'admin' | 'analyst' | 'reviewer' | 'executive'
export type ReportState = 'DRAFT' | 'SUBMITTED' | 'CHANGES_REQUESTED' | 'APPROVED' | 'SUPERSEDED'
export type BlockingCode = IssueCode | 'missing_unit_day'

export interface User { id: string; username: string; role: Role; active: boolean }
export interface Session { user: User; csrf: string }
export interface Policy { occupancy_threshold: number | null; change_threshold: number | null; blocking_codes: BlockingCode[] }
export interface Definition {
  id: string; label_ar: string; label_en: string; description: string; numerator: string; denominator: string
  aggregation: string; units: string; missing: string; zero_denominator: string; source_fields: string[]
  validation: string; alert_threshold: number | null; version: string
}
export interface Version { report_id: string; version: number; author_id: string; run_id: string; created_at: string; status: ReportState }
export interface Group { key: string; start: string; end: string; unit: string | null; metrics: Run['metrics']; source_lines: number[] }
export interface Alert {
  id: string; run_id: string; code: 'missing_submission' | 'invalid_records' | 'occupancy_threshold' | 'operational_change'
  severity: 'info' | 'warning'; created_at: string; status: 'ACKNOWLEDGED' | 'OPEN'
  evidence: { dates: string[]; unit: string | null; lines: number[]; observed: number | null; threshold: number | null }
  acknowledgment: { actor: string; at: string } | null
}
export interface Report extends Version {
  snapshot: { run: RunSummary; definitions: Definition[]; period: Group; facilities: Group[]; trend: Group[];
    issues: Issue[]; gaps: Gap[]; alerts: Alert[]; policy: Policy; limitations: string[]; follow_up: string[] }
  evidence_sha256: string
  blocking: Partial<Record<BlockingCode, number>>
  decisions: { actor: string; at: string; status: ReportState; comment: string | null }[]
}
export interface Audit { id: number; actor: string | null; at: string; action: string; outcome: string; object_id: string | null;
  correlation_id: string; metadata: Record<string, number | string> }

export const roleLabel: Record<Role, string> = {
  admin: 'مدير النظام', analyst: 'محلل', reviewer: 'مراجع', executive: 'قارئ تنفيذي',
}
export const stateLabel: Record<ReportState, string> = {
  DRAFT: 'مسودة', SUBMITTED: 'قيد المراجعة', CHANGES_REQUESTED: 'تعديلات مطلوبة',
  APPROVED: 'معتمد للعرض', SUPERSEDED: 'نسخة مستبدلة',
}
export const alertLabel: Record<Alert['code'], string> = {
  missing_submission: 'تسليم الوحدة مفقود', invalid_records: 'سجلات غير صالحة',
  occupancy_threshold: 'حد الإشغال التجريبي', operational_change: 'تغيّر يومي في الإشغال',
}

function write<T>(path: string, body?: unknown, method = 'POST') {
  return request<T>(path, body === undefined ? { method } : {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
}
export const getSession = (signal: AbortSignal) => request<Session>('/v1/session', { signal })
export const login = (username: string, password: string) => write<Session>('/v1/session/login', { username, password })
export const logout = () => write<void>('/v1/session/logout')
export const getRegistry = (signal: AbortSignal) => request<{ provisional: true; definitions: Definition[] }>('/v1/kpis', { signal })
export const listReports = (signal: AbortSignal, status?: ReportState, offset = 0) =>
  request<Version[]>(`/v1/reports?offset=${offset}` + (status ? `&status=${status}` : ''), { signal })
export const reportPath = (version: Pick<Version,"report_id"|"version">) => `/v1/reports/${encodeURIComponent(version.report_id)}/${version.version}`
export const getReport = (version: Pick<Version,"report_id"|"version">, signal: AbortSignal) => request<Report>(reportPath(version), { signal })
export const createReport = (run_id: string, from?: Version) =>
  write<Version>(from ? reportPath(from) + '/revise' : '/v1/reports', { run_id })
export const submitReport = (version: Version) => write<Version>(reportPath(version) + '/submit')
export const reviewReport = (version: Version, decision: 'approve' | 'changes', comment: string) =>
  write<Version>(reportPath(version) + '/review/' + decision, { comment })
export const getAlerts = (signal: AbortSignal, offset: number) => request<Alert[]>(`/v1/alerts?offset=${offset}`, { signal })
export const acknowledgeAlert = (id: string) => write<void>('/v1/alerts/' + encodeURIComponent(id) + '/acknowledge')
export const getAudit = (signal: AbortSignal, offset: number) => request<Audit[]>(`/v1/governance/audit?offset=${offset}`, { signal })
export const getPolicy = (signal: AbortSignal) => request<Policy>('/v1/governance/policy', { signal })
export const getUsers = (signal: AbortSignal) => request<User[]>('/v1/governance/users', { signal })
export const addUser = (username: string, password: string, role: Role) =>
  write<User>('/v1/governance/users', { username, password, role })
export const deactivateUser = (id: string) => write<void>('/v1/governance/users/' + encodeURIComponent(id) + '/deactivate')
export const savePolicy = (policy: Policy) => write<Policy>('/v1/governance/policy', policy, 'PUT')
