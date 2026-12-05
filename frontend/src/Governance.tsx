import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError } from './api'
import { acknowledgeAlert, addUser, alertLabel, deactivateUser, getAlerts, getAudit, getPolicy, getRegistry,
  getUsers, roleLabel, savePolicy } from './governanceApi'
import type { BlockingCode, Policy, Role, User } from './governanceApi'
import { dateTime, Failure, n, Status, Table } from './ui'
import { useResource } from './useResource'

const ruleLabels: Record<BlockingCode, string> = {
  duplicate_unit_day: 'تكرار وحدة أو يوم', occupied_exceeds_capacity: 'الإشغال يتجاوز السعة',
  missing_unit_day: 'يوم وحدة مفقود', missing_value: 'قيمة مفقودة', unknown_unit: 'وحدة خارج النطاق',
  invalid_date: 'تاريخ غير صالح', date_out_of_scope: 'تاريخ خارج النطاق', invalid_integer: 'عدد غير صالح',
  negative_value: 'قيمة سالبة', value_too_large: 'قيمة تتجاوز الحد',
}

function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [saved, setSaved] = useState(false)
  async function perform(operation: () => Promise<unknown>, refresh: () => void) {
    setBusy(true); setError(undefined); setSaved(false)
    try {
      await operation(); refresh(); setSaved(true)
    } catch (failure) {
      setError(explainError(failure))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, saved, perform }
}

export function RegistryView() {
  const registry = useResource(getRegistry)
  if (registry.loading) return <Status>جارٍ تحميل التعريفات…</Status>
  if (registry.error) return <Failure retry={registry.retry}>{registry.error}</Failure>
  return <section className="panel detail-panel form-stack">
    <p className="muted">التعريفات والحدود تجريبية ومخصصة للبيانات الاصطناعية.</p>
    {registry.data?.definitions.map(definition => <details key={definition.id} className="definition-row">
      <summary>{definition.label_ar} · <bdi>{definition.version}</bdi></summary>
      <dl className="summary">
        {Object.entries({ 'المعرّف': definition.id, 'الاسم بالإنجليزية': definition.label_en,
          'الوصف': definition.description, 'البسط': definition.numerator, 'المقام': definition.denominator,
          'التجميع': definition.aggregation, 'الوحدة': definition.units, 'البيانات المفقودة': definition.missing,
          'المقام الصفري': definition.zero_denominator, 'حقول المصدر': definition.source_fields.join(', '),
          'التحقق': definition.validation, 'الحد التجريبي': definition.alert_threshold === null ? 'غير مفعّل' : String(definition.alert_threshold),
        }).map(([key, value]) => <div key={key}><dt>{key}</dt><dd><bdi>{value}</bdi></dd></div>)}
      </dl>
    </details>)}
  </section>
}

export function AlertsView() {
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => getAlerts(signal, offset), [offset])
  const alerts = useResource(load)
  const action = useAction()
  return <section className="panel detail-panel form-stack">
    <p className="muted">تنبيهات تشغيلية تجريبية تستند إلى قواعد محلية.</p>
    {alerts.loading && <Status>جارٍ تحميل التنبيهات…</Status>}
    {alerts.error && <Failure retry={alerts.retry}>{alerts.error}</Failure>}
    {action.error && <Failure>{action.error}</Failure>}
    {action.saved && <Status>حُفظ الإقرار بالتنبيه.</Status>}
    {alerts.data?.length === 0 && <Status>لا توجد تنبيهات محفوظة.</Status>}
    {!!alerts.data?.length && <Table label="التنبيهات" headers={['التنبيه', 'الشدة', 'الدليل', 'وقت الرصد', 'الحالة']}>
      {alerts.data.map(alert => <tr key={alert.id}><td>{alertLabel[alert.code]}</td>
        <td>{alert.severity === 'warning' ? 'تحذير' : 'معلومة'}</td>
        <td><details><summary>عرض دليل التشغيل</summary><bdi>{alert.run_id}</bdi>
          <p><bdi>{alert.evidence.unit} {alert.evidence.dates.join('، ')}</bdi></p>
          {!!alert.evidence.lines.length && <p>سطور المصدر <bdi>{alert.evidence.lines.join(', ')}</bdi></p>}
          {alert.evidence.observed !== null && <p>القيمة {n(alert.evidence.observed)} والحد {n(alert.evidence.threshold ?? 0)}</p>}
        </details></td><td>{dateTime(alert.created_at)}</td><td>{alert.acknowledgment
          ? <span>أُقرّ في {dateTime(alert.acknowledgment.at)} <bdi>{alert.acknowledgment.actor.slice(0, 8)}</bdi></span>
          : <button className="button secondary" disabled={action.busy}
            onClick={() => void action.perform(() => acknowledgeAlert(alert.id), alerts.retry)}>إقرار</button>}</td></tr>)}
    </Table>}
    <div className="actions"><button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>السابق</button>
      <button className="button secondary" disabled={(alerts.data?.length ?? 0) < 30} onClick={() => setOffset(offset + 30)}>التالي</button></div>
  </section>
}

export function AuditView() {
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => getAudit(signal, offset), [offset])
  const audit = useResource(load)
  return <section className="panel detail-panel form-stack">
    {audit.loading && <Status>جارٍ تحميل سجل التدقيق…</Status>}
    {audit.error && <Failure retry={audit.retry}>{audit.error}</Failure>}
    {audit.data?.length === 0 && <Status>لا توجد أحداث في هذه الصفحة.</Status>}
    {!!audit.data?.length && <Table label="سجل التدقيق" headers={['الوقت', 'الإجراء', 'النتيجة', 'الفاعل', 'مرجع العملية']}>
      {audit.data.map(event => <tr key={event.id}><td>{dateTime(event.at)}</td><td><bdi>{event.action}</bdi></td>
        <td><bdi>{event.outcome}</bdi></td><td><bdi>{event.actor ?? '—'}</bdi></td>
        <td><details><summary>معرّف الترابط</summary><bdi>{event.correlation_id}</bdi>
          <p><bdi>{event.object_id}</bdi></p><bdi>{JSON.stringify(event.metadata)}</bdi></details></td></tr>)}
    </Table>}
    <div className="actions"><button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>السابق</button>
      <button className="button secondary" disabled={(audit.data?.length ?? 0) < 30} onClick={() => setOffset(offset + 30)}>التالي</button></div>
  </section>
}

function PolicyForm({ policy, refresh }: { policy: Policy; refresh: () => void }) {
  const action = useAction()
  function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const threshold = (key: string) => String(data.get(key)).trim() ? Number(data.get(key)) : null
    void action.perform(() => savePolicy({ occupancy_threshold: threshold('occupancy'),
      change_threshold: threshold('change'), blocking_codes: data.getAll('blocking') as BlockingCode[] }), refresh)
  }
  return <form className="panel detail-panel form-stack" onSubmit={update}>
    <h2>السياسة التجريبية</h2><p className="muted">اترك الحد فارغاً لإيقاف التنبيه. تطبّق حدود التنبيه على التشغيلات الجديدة.</p>
    <div className="form-grid">
      <label className="field">حد الإشغال ٪<input name="occupancy" type="number" min="0" max="100" step="0.01"
        defaultValue={policy.occupancy_threshold ?? ''}/></label>
      <label className="field">حد التغير بالنقاط المئوية<input name="change" type="number" min="0.01" max="100" step="0.01"
        defaultValue={policy.change_threshold ?? ''}/></label>
    </div>
    <fieldset><legend>القواعد المانعة للاعتماد</legend><div className="check-row">
      {(Object.keys(ruleLabels) as BlockingCode[]).map(code => <label key={code}>
        <input name="blocking" value={code} type="checkbox" defaultChecked={policy.blocking_codes.includes(code)}/>{ruleLabels[code]}
      </label>)}</div></fieldset>
    {action.error && <Failure>{action.error}</Failure>}
    <button className="button primary" disabled={action.busy}>حفظ السياسة</button>
  </form>
}

export function Administration({ user }: { user: User }) {
  const policy = useResource(getPolicy)
  const users = useResource(getUsers)
  const action = useAction()
  function provision(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    void action.perform(async () => {
      await addUser(String(data.get('username')), String(data.get('password')), data.get('role') as Role)
      form.reset()
    }, users.retry)
  }
  return <>
    {policy.loading && <Status>جارٍ تحميل السياسة…</Status>}
    {policy.error && <Failure retry={policy.retry}>{policy.error}</Failure>}
    {policy.data && <PolicyForm policy={policy.data} refresh={policy.retry}/>}
    <section className="panel detail-panel form-stack">
      <h2>حسابات العرض المحلي</h2>
      <form className="form-stack" onSubmit={provision}>
        <div className="form-grid"><label className="field">اسم الحساب الاصطناعي<input required name="username" dir="ltr" maxLength={40}/></label>
          <label className="field">كلمة مرور الحساب<input required name="password" type="password" dir="ltr"
            autoComplete="new-password" minLength={14} maxLength={128}/></label>
          <label className="field">الدور<select name="role" defaultValue="analyst">{(Object.keys(roleLabel) as Role[]).map(role =>
            <option key={role} value={role}>{roleLabel[role]}</option>)}</select></label></div>
        <button className="button primary" disabled={action.busy}>إضافة حساب</button>
      </form>
      {action.error && <Failure>{action.error}</Failure>}
      {action.saved && <Status>حُفظ الإجراء الإداري.</Status>}
      {users.loading && <Status>جارٍ تحميل الحسابات…</Status>}
      {users.error && <Failure retry={users.retry}>{users.error}</Failure>}
      {!!users.data?.length && <Table label="الحسابات" headers={['الاسم', 'الدور', 'الحالة', 'الإجراء']}>
        {users.data.map(account => <tr key={account.id}><td><bdi>{account.username}</bdi></td><td>{roleLabel[account.role]}</td>
          <td>{account.active ? 'نشط' : 'معطّل'}</td>
          <td>{account.active && account.id !== user.id && <button className="button secondary" disabled={action.busy}
            onClick={() => void action.perform(() => deactivateUser(account.id), users.retry)}>تعطيل</button>}</td></tr>)}
      </Table>}
    </section>
  </>
}
