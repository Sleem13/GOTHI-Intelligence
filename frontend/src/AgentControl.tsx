import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError, UNITS } from './api'
import type { Unit } from './api'
import { cancellableExecution, cancelExecution, getGrant, listAgents, listExecutions,
  saveGrant, stateLabels } from './copilotApi'
import type { Role, User } from './governanceApi'
import { getUsers } from './governanceApi'
import { ToolTrace } from './Copilot'
import { useLocale } from './i18n'
import { Failure, Icon, Status, Table } from './ui'
import { useResource } from './useResource'

function GrantEditor({ id }: { id: string }) {
  const { t } = useLocale()
  const load = useCallback((signal: AbortSignal) => getGrant(id, signal), [id])
  const grant = useResource(load)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string>()
  const [error, setError] = useState<string>()
  async function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const units = UNITS.filter(unit => fields.getAll('facility').includes(unit)) as Unit[]
    setBusy(true); setNotice(undefined); setError(undefined)
    try { await saveGrant(id, units); grant.retry(); setNotice(t('حُفظ نطاق الوحدات.', 'Facility grants saved.')) }
    catch (failure) { setError(explainError(failure)) }
    finally { setBusy(false) }
  }
  if (grant.loading) return <Status>{t('جارٍ تحميل النطاق…', 'Loading facility grants…')}</Status>
  if (grant.error) return <Failure retry={grant.retry}>{grant.error}</Failure>
  return <form key={grant.data?.facilities.join(',')} className="form-stack" onSubmit={event => void apply(event)}>
    <fieldset><legend>{t('الوحدات المصرح بها للمساعد', 'Authorized Facilities')}</legend>
      <div className="check-row">{UNITS.map(unit => <label key={unit}><input type="checkbox" name="facility" value={unit}
        defaultChecked={grant.data?.facilities.includes(unit)}/><bdi>{unit}</bdi></label>)}</div>
    </fieldset>
    <button className="button primary" disabled={busy}>{t('حفظ النطاق', 'Save Grants')}</button>
    {notice && <Status>{notice}</Status>}
    {error && <Failure>{error}</Failure>}
  </form>
}

function FacilityGrants() {
  const { t } = useLocale()
  const users = useResource(getUsers)
  const [actor, setActor] = useState('')
  return <section className="panel detail-panel form-stack"><h2>{t('نطاق الوحدات للحسابات', 'Account Facility Grants')}</h2>
    {users.loading && <Status>{t('جارٍ تحميل الحسابات…', 'Loading accounts…')}</Status>}
    {users.error && <Failure retry={users.retry}>{users.error}</Failure>}
    <label className="field">{t('الحساب المحلي', 'Local account')}<select value={actor} onChange={event => setActor(event.target.value)}>
      <option value="">{t('اختر حساباً', 'Select an account')}</option>
      {users.data?.filter((user: User) => user.active && user.role !== 'admin').map(user =>
        <option key={user.id} value={user.id}>{user.username}</option>)}
    </select></label>
    {actor && <GrantEditor key={actor} id={actor}/>}
  </section>
}

const capabilitiesAr: Record<string, string> = {
  analytics: 'تحليل المؤشرات', data_quality: 'جودة البيانات', diagnostic: 'المتابعة التشغيلية',
  reporting: 'التقارير', evidence_verification: 'التحقق من الأدلة',
  runs: 'مجموعات البيانات', kpis: 'تعريفات المؤشرات', capacity: 'السعة والإشغال', compare: 'مقارنة المنشآت',
  trend: 'الاتجاه اليومي', quality: 'نتائج التحقق', alerts: 'التنبيهات', diagnose: 'وصف التغير',
  reports: 'التقارير المعتمدة', report_status: 'حالة التقارير', draft: 'إعداد مسودة', evidence: 'سطور المصدر',
}
const capabilitiesEn: Record<string, string> = {
  analytics: 'KPI Analytics', data_quality: 'Data Quality', diagnostic: 'Operational Diagnostics',
  reporting: 'Reporting', evidence_verification: 'Evidence Verification',
  runs: 'Datasets', kpis: 'KPI Definitions', capacity: 'Capacity & Occupancy', compare: 'Facility Comparison',
  trend: 'Daily Trend', quality: 'Validation Results', alerts: 'Alerts', diagnose: 'Change Diagnostics',
  reports: 'Approved Reports', report_status: 'Report Status', draft: 'Draft Creation', evidence: 'Source Lines',
}
const verificationAr = { verified: 'تم التحقق', pending: 'قيد التحقق', rejected: 'تعذّر التحقق', not_applicable: 'لا ينطبق' }
const verificationEn = { verified: 'Verified', pending: 'Pending', rejected: 'Rejected', not_applicable: 'Not applicable' }

export function AgentControl({ role }: { role: Role }) {
  const { locale, t, num, dt } = useLocale()
  const capMap = locale === 'en' ? capabilitiesEn : capabilitiesAr
  const verMap = locale === 'en' ? verificationEn : verificationAr
  const sep = locale === 'en' ? ', ' : '، '
  const stateIdx = locale === 'en' ? 1 : 0

  const known = useResource(listAgents)
  const [offset, setOffset] = useState(0)
  const [busy, setBusy] = useState<string>()
  const [error, setError] = useState<string>()
  const [notice, setNotice] = useState<string>()
  const load = useCallback((signal: AbortSignal) => listExecutions(offset, role === 'admin', signal), [offset, role])
  const history = useResource(load)
  const visibleRuns = history.data ?? []
  async function cancel(id: string) {
    setBusy(id); setError(undefined); setNotice(undefined)
    try { await cancelExecution(id); history.retry(); setNotice(t('أُلغي التنفيذ.', 'Execution cancelled.')) }
    catch (failure) { setError(explainError(failure)) }
    finally { setBusy(undefined) }
  }
  return <div className="form-stack">
    <section className="panel detail-panel form-stack"><h2>{t('القدرات التحليلية المتاحة', 'Registered Analytical Capabilities')}</h2>
      {known.loading && <Status>{t('جارٍ تحميل القدرات…', 'Loading capabilities…')}</Status>}
      {known.error && <Failure retry={known.retry}>{known.error}</Failure>}
      {known.data && <>
        <ul className="capability-list">{known.data.agents.map(agent => <li key={agent.name}><Icon name="operations"/>
          <div><strong>{capMap[agent.name] ?? agent.name}</strong><p>{agent.capabilities.map(code => capMap[code] ?? code).join(sep)}</p></div>
          <small><bdi>v{agent.version}</bdi></small></li>)}</ul>
        <details className="copilot-evidence"><summary>{t('الأدوات وحدود التنفيذ', 'Registered Tools & Execution Bounds')}</summary>
          <Table label={t('الأدوات', 'Tools')} headers={locale === 'en' ? ['Tool', 'Version', 'Access', 'Timeout (s)'] : ['الأداة', 'الإصدار', 'الوصول', 'المهلة بالثواني']}>
            {known.data.tools.map(tool => <tr key={tool.name}><td><bdi>{tool.name}</bdi></td>
              <td><bdi>{tool.version}</bdi></td><td><bdi>{tool.access}</bdi></td><td>{tool.timeout_seconds}</td></tr>)}
          </Table>
        </details>
      </>}
    </section>
    <section className="panel detail-panel form-stack"><div className="report-heading"><h2>{t('سجل التنفيذ', 'Execution History')}</h2>
      <button className="button secondary" onClick={history.retry}>{t('تحديث السجل', 'Refresh')}</button></div>
      {history.loading && <Status>{t('جارٍ تحميل التنفيذات…', 'Loading executions…')}</Status>}
      {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
      {error && <Failure>{error}</Failure>}
      {notice && <p className="notice success" role="status">{notice}</p>}
      {history.data?.length === 0 && <Status>{t('لا توجد تنفيذات في هذه الصفحة.', 'No executions on this page.')}</Status>}
      {!!history.data?.length && <section className="ops-outcome"><h3>{t('نتائج التنفيذ في الصفحة الحالية', 'Execution Outcomes (Current Page)')}</h3>
        {Object.entries(stateLabels).map(([state, labels]) => {
          const count = visibleRuns.filter(run => run.state === state).length
          return count > 0 && <div key={state}><span>{labels[stateIdx]}</span><meter min={0} max={visibleRuns.length} value={count} aria-label={labels[stateIdx]}/><b>{num(count)}</b></div>
        })}</section>}
      {!!history.data?.length && <Table label={t('سجل التنفيذ', 'Execution History')} headers={locale === 'en' ? ['Timestamp', 'Status', 'Duration', 'Evidence & Details', 'Action'] : ['وقت التنفيذ', 'الحالة', 'مدة التنفيذ', 'الأدلة والتفاصيل', 'الإجراء']}>
        {history.data.map(run => <tr key={run.id}><td>{dt(run.created_at)}<div><bdi>{run.id.slice(0, 8)}</bdi></div></td>
          <td><span className="state-badge" data-state={run.state}>{stateLabels[run.state][stateIdx]}</span></td>
          <td>{run.duration_ms === null ? '—' : num(run.duration_ms) + t(' مللي ثانية', ' ms')}</td>
          <td>{verMap[run.evidence]}{run.error && <div><bdi>{run.error}</bdi></div>}<ToolTrace run={run}/></td>
          <td>{cancellableExecution(run.state) && <button className="button secondary" disabled={busy !== undefined}
            onClick={() => void cancel(run.id)}>{t('إلغاء', 'Cancel')}</button>}</td></tr>)}
      </Table>}
      {history.data && (offset > 0 || history.data.length >= 20) && <div className="actions">
        <button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 20)}>{t('السابق', 'Previous')}</button>
        <button className="button secondary" disabled={history.data.length < 20} onClick={() => setOffset(offset + 20)}>{t('التالي', 'Next')}</button>
      </div>}
    </section>
    {role === 'admin' && <FacilityGrants/>}
  </div>
}
