import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError, UNITS } from './api'
import type { Unit } from './api'
import { cancellableExecution, cancelExecution, getGrant, listAgents, listExecutions,
  saveGrant, stateLabels } from './copilotApi'
import type { Role, User } from './governanceApi'
import { getUsers } from './governanceApi'
import { ToolTrace } from './Copilot'
import { dateTime, Failure, Icon, n, Status, Table } from './ui'
import { useResource } from './useResource'

function GrantEditor({ id }: { id: string }) {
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
    try { await saveGrant(id, units); grant.retry(); setNotice('حُفظ نطاق الوحدات.') }
    catch (failure) { setError(explainError(failure)) }
    finally { setBusy(false) }
  }
  if (grant.loading) return <Status>جارٍ تحميل النطاق…</Status>
  if (grant.error) return <Failure retry={grant.retry}>{grant.error}</Failure>
  return <form key={grant.data?.facilities.join(',')} className="form-stack" onSubmit={event => void apply(event)}>
    <fieldset><legend>الوحدات المصرح بها للمساعد</legend>
      <div className="check-row">{UNITS.map(unit => <label key={unit}><input type="checkbox" name="facility" value={unit}
        defaultChecked={grant.data?.facilities.includes(unit)}/><bdi>{unit}</bdi></label>)}</div>
    </fieldset>
    <button className="button primary" disabled={busy}>حفظ النطاق</button>
    {notice && <Status>{notice}</Status>}
    {error && <Failure>{error}</Failure>}
  </form>
}

function FacilityGrants() {
  const users = useResource(getUsers)
  const [actor, setActor] = useState('')
  return <section className="panel detail-panel form-stack"><h2>نطاق الوحدات للحسابات</h2>
    {users.loading && <Status>جارٍ تحميل الحسابات…</Status>}
    {users.error && <Failure retry={users.retry}>{users.error}</Failure>}
    <label className="field">الحساب المحلي<select value={actor} onChange={event => setActor(event.target.value)}>
      <option value="">اختر حساباً</option>
      {users.data?.filter((user: User) => user.active && user.role !== 'admin').map(user =>
        <option key={user.id} value={user.id}>{user.username}</option>)}
    </select></label>
    {actor && <GrantEditor key={actor} id={actor}/>}
  </section>
}

const capabilities: Record<string, string> = {
  analytics: 'تحليل المؤشرات', data_quality: 'جودة البيانات', diagnostic: 'المتابعة التشغيلية',
  reporting: 'التقارير', evidence_verification: 'التحقق من الأدلة',
  runs: 'مجموعات البيانات', kpis: 'تعريفات المؤشرات', capacity: 'السعة والإشغال', compare: 'مقارنة المنشآت',
  trend: 'الاتجاه اليومي', quality: 'نتائج التحقق', alerts: 'التنبيهات', diagnose: 'وصف التغير',
  reports: 'التقارير المعتمدة', report_status: 'حالة التقارير', draft: 'إعداد مسودة', evidence: 'سطور المصدر',
}
const verification = { verified: 'تم التحقق', pending: 'قيد التحقق', rejected: 'تعذّر التحقق', not_applicable: 'لا ينطبق' }

export function AgentControl({ role }: { role: Role }) {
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
    try { await cancelExecution(id); history.retry(); setNotice('أُلغي التنفيذ.') }
    catch (failure) { setError(explainError(failure)) }
    finally { setBusy(undefined) }
  }
  return <div className="form-stack">
    <section className="panel detail-panel form-stack"><h2>القدرات التحليلية المتاحة</h2>
      {known.loading && <Status>جارٍ تحميل القدرات…</Status>}
      {known.error && <Failure retry={known.retry}>{known.error}</Failure>}
      {known.data && <>
        <ul className="capability-list">{known.data.agents.map(agent => <li key={agent.name}><Icon name="operations"/>
          <div><strong>{capabilities[agent.name] ?? agent.name}</strong><p>{agent.capabilities.map(code => capabilities[code] ?? code).join('، ')}</p></div>
          <small><bdi>v{agent.version}</bdi></small></li>)}</ul>
        <details className="copilot-evidence"><summary>الأدوات وحدود التنفيذ</summary>
          <Table label="الأدوات" headers={['الأداة', 'الإصدار', 'الوصول', 'المهلة بالثواني']}>
            {known.data.tools.map(tool => <tr key={tool.name}><td><bdi>{tool.name}</bdi></td>
              <td><bdi>{tool.version}</bdi></td><td><bdi>{tool.access}</bdi></td><td>{tool.timeout_seconds}</td></tr>)}
          </Table>
        </details>
      </>}
    </section>
    <section className="panel detail-panel form-stack"><div className="report-heading"><h2>سجل التنفيذ</h2>
      <button className="button secondary" onClick={history.retry}>تحديث السجل</button></div>
      {history.loading && <Status>جارٍ تحميل التنفيذات…</Status>}
      {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
      {error && <Failure>{error}</Failure>}
      {notice && <p className="notice success" role="status">{notice}</p>}
      {history.data?.length === 0 && <Status>لا توجد تنفيذات في هذه الصفحة.</Status>}
      {!!history.data?.length && <section className="ops-outcome"><h3>نتائج التنفيذ في الصفحة الحالية</h3>
        {Object.entries(stateLabels).map(([state,labels])=>{
          const count=visibleRuns.filter(run=>run.state===state).length
          return count>0&&<div key={state}><span>{labels[0]}</span><meter min={0} max={visibleRuns.length} value={count} aria-label={labels[0]}/><b>{n(count)}</b></div>
        })}</section>}
      {!!history.data?.length && <Table label="سجل التنفيذ" headers={['وقت التنفيذ', 'الحالة', 'مدة التنفيذ', 'الأدلة والتفاصيل', 'الإجراء']}>
        {history.data.map(run => <tr key={run.id}><td>{dateTime(run.created_at)}<div><bdi>{run.id.slice(0, 8)}</bdi></div></td>
          <td><span className="state-badge" data-state={run.state}>{stateLabels[run.state][0]}</span></td>
          <td>{run.duration_ms === null ? '—' : n(run.duration_ms) + ' مللي ثانية'}</td>
          <td>{verification[run.evidence]}{run.error && <div><bdi>{run.error}</bdi></div>}<ToolTrace run={run}/></td>
          <td>{cancellableExecution(run.state) && <button className="button secondary" disabled={busy !== undefined}
            onClick={() => void cancel(run.id)}>إلغاء</button>}</td></tr>)}
      </Table>}
      {history.data && (offset > 0 || history.data.length >= 20) && <div className="actions">
        <button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 20)}>السابق</button>
        <button className="button secondary" disabled={history.data.length < 20} onClick={() => setOffset(offset + 20)}>التالي</button>
      </div>}
    </section>
    {role === 'admin' && <FacilityGrants/>}
  </div>
}
