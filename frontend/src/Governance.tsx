import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError } from './api'
import { acknowledgeAlert, addUser, alertLabel, deactivateUser, getAlerts, getAudit, getPolicy, getRegistry,
  getUsers, roleLabel, savePolicy } from './governanceApi'
import type { BlockingCode, Policy, Role, User } from './governanceApi'
import { useLocale } from './i18n'
import { Failure, Status, Table } from './ui'
import { useResource } from './useResource'

const ruleLabelsAr: Record<BlockingCode, string> = {
  duplicate_unit_day: 'تكرار وحدة أو يوم', occupied_exceeds_capacity: 'الإشغال يتجاوز السعة',
  missing_unit_day: 'يوم وحدة مفقود', missing_value: 'قيمة مفقودة', unknown_unit: 'وحدة خارج النطاق',
  invalid_date: 'تاريخ غير صالح', date_out_of_scope: 'تاريخ خارج النطاق', invalid_integer: 'عدد غير صالح',
  negative_value: 'قيمة سالبة', value_too_large: 'قيمة تتجاوز الحد',
}
const ruleLabelsEn: Record<BlockingCode, string> = {
  duplicate_unit_day: 'Duplicate unit/day', occupied_exceeds_capacity: 'Occupied exceeds capacity',
  missing_unit_day: 'Missing unit-day', missing_value: 'Missing value', unknown_unit: 'Unknown unit',
  invalid_date: 'Invalid date', date_out_of_scope: 'Date out of scope', invalid_integer: 'Invalid integer',
  negative_value: 'Negative value', value_too_large: 'Value too large',
}
const roleLabelEn: Record<Role, string> = {
  admin: 'Administrator', analyst: 'Analyst', reviewer: 'Reviewer', executive: 'Executive Viewer',
}
const alertLabelEn: Record<string, string> = {
  missing_submission: 'Missing unit submission',
  invalid_records: 'Quarantined invalid records',
  occupancy_threshold: 'Occupancy threshold exceeded',
  operational_change: 'Daily occupancy change',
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
  const { locale, t } = useLocale()
  const registry = useResource(getRegistry)
  if (registry.loading) return <Status>{t('جارٍ تحميل التعريفات…', 'Loading KPI definitions…')}</Status>
  if (registry.error) return <Failure retry={registry.retry}>{registry.error}</Failure>
  return <section className="panel detail-panel form-stack">
    <p className="muted">{t('التعريفات والحدود تجريبية ومخصصة للبيانات الاصطناعية.', 'KPI definitions and thresholds are provisional and scoped to synthetic demonstration data.')}</p>
    {registry.data?.definitions.map(definition => <details key={definition.id} className="definition-row">
      <summary>{locale === 'en' ? definition.label_en : definition.label_ar} · <bdi>{definition.version}</bdi></summary>
      <dl className="summary">
        {Object.entries(locale === 'en' ? {
          'Identifier': definition.id, 'Arabic Name': definition.label_ar,
          'Description': definition.description, 'Numerator': definition.numerator, 'Denominator': definition.denominator,
          'Aggregation': definition.aggregation, 'Units': definition.units, 'Missing Data': definition.missing,
          'Zero Denominator': definition.zero_denominator, 'Source Fields': definition.source_fields.join(', '),
          'Validation': definition.validation, 'Provisional Threshold': definition.alert_threshold === null ? 'Not configured' : String(definition.alert_threshold),
        } : {
          'المعرّف': definition.id, 'الاسم بالإنجليزية': definition.label_en,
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
  const { locale, t, num, dt } = useLocale()
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => getAlerts(signal, offset), [offset])
  const alerts = useResource(load)
  const action = useAction()
  const sep = locale === 'en' ? ', ' : '، '
  return <section className="panel detail-panel form-stack">
    <p className="muted">{t('تنبيهات تشغيلية تجريبية تستند إلى قواعد محلية.', 'Provisional operational alerts driven by local governance rules.')}</p>
    {alerts.loading && <Status>{t('جارٍ تحميل التنبيهات…', 'Loading alerts…')}</Status>}
    {alerts.error && <Failure retry={alerts.retry}>{alerts.error}</Failure>}
    {action.error && <Failure>{action.error}</Failure>}
    {action.saved && <Status>{t('حُفظ الإقرار بالتنبيه.', 'Alert acknowledgment saved.')}</Status>}
    {alerts.data?.length === 0 && <Status>{t('لا توجد تنبيهات محفوظة.', 'No recorded alerts.')}</Status>}
    {!!alerts.data?.length && <Table label={t('التنبيهات', 'Alerts')} headers={locale === 'en' ? ['Alert', 'Severity', 'Evidence', 'Detected At', 'Status'] : ['التنبيه', 'الشدة', 'الدليل', 'وقت الرصد', 'الحالة']}>
      {alerts.data.map(alert => <tr key={alert.id}><td>{locale === 'en' ? (alertLabelEn[alert.code] ?? alert.code) : alertLabel[alert.code]}</td>
        <td>{alert.severity === 'warning' ? t('تحذير', 'Warning') : t('معلومة', 'Info')}</td>
        <td><details><summary>{t('عرض دليل التشغيل', 'Inspect run evidence')}</summary><bdi>{alert.run_id}</bdi>
          <p><bdi>{alert.evidence.unit} {alert.evidence.dates.join(sep)}</bdi></p>
          {!!alert.evidence.lines.length && <p>{t('سطور المصدر', 'Source lines')} <bdi>{alert.evidence.lines.join(', ')}</bdi></p>}
          {alert.evidence.observed !== null && <p>{t('القيمة', 'Observed')} {num(alert.evidence.observed)} {t('والحد', 'vs threshold')} {num(alert.evidence.threshold ?? 0)}</p>}
        </details></td><td>{dt(alert.created_at)}</td><td>{alert.acknowledgment
          ? <span>{t('أُقرّ في', 'Acknowledged')} {dt(alert.acknowledgment.at)} <bdi>{alert.acknowledgment.actor.slice(0, 8)}</bdi></span>
          : <button className="button secondary" disabled={action.busy}
            onClick={() => void action.perform(() => acknowledgeAlert(alert.id), alerts.retry)}>{t('إقرار', 'Acknowledge')}</button>}</td></tr>)}
    </Table>}
    <div className="actions"><button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>{t('السابق', 'Previous')}</button>
      <button className="button secondary" disabled={(alerts.data?.length ?? 0) < 30} onClick={() => setOffset(offset + 30)}>{t('التالي', 'Next')}</button></div>
  </section>
}

export function AuditView() {
  const { locale, t, dt } = useLocale()
  const [offset, setOffset] = useState(0)
  const load = useCallback((signal: AbortSignal) => getAudit(signal, offset), [offset])
  const audit = useResource(load)
  return <section className="panel detail-panel form-stack">
    {audit.loading && <Status>{t('جارٍ تحميل سجل التدقيق…', 'Loading audit trail…')}</Status>}
    {audit.error && <Failure retry={audit.retry}>{audit.error}</Failure>}
    {audit.data?.length === 0 && <Status>{t('لا توجد أحداث في هذه الصفحة.', 'No audit events on this page.')}</Status>}
    {!!audit.data?.length && <Table label={t('سجل التدقيق', 'Audit Trail')} headers={locale === 'en' ? ['Timestamp', 'Action', 'Outcome', 'Actor', 'Reference'] : ['الوقت', 'الإجراء', 'النتيجة', 'الفاعل', 'مرجع العملية']}>
      {audit.data.map(event => <tr key={event.id}><td>{dt(event.at)}</td><td><bdi>{event.action}</bdi></td>
        <td><bdi>{event.outcome}</bdi></td><td><bdi>{event.actor ?? '—'}</bdi></td>
        <td><details><summary>{t('معرّف الترابط', 'Correlation ID')}</summary><bdi>{event.correlation_id}</bdi>
          <p><bdi>{event.object_id}</bdi></p><bdi>{JSON.stringify(event.metadata)}</bdi></details></td></tr>)}
    </Table>}
    <div className="actions"><button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - 30)}>{t('السابق', 'Previous')}</button>
      <button className="button secondary" disabled={(audit.data?.length ?? 0) < 30} onClick={() => setOffset(offset + 30)}>{t('التالي', 'Next')}</button></div>
  </section>
}

function PolicyForm({ policy, refresh }: { policy: Policy; refresh: () => void }) {
  const { locale, t } = useLocale()
  const rules = locale === 'en' ? ruleLabelsEn : ruleLabelsAr
  const action = useAction()
  function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const threshold = (key: string) => String(data.get(key)).trim() ? Number(data.get(key)) : null
    void action.perform(() => savePolicy({ occupancy_threshold: threshold('occupancy'),
      change_threshold: threshold('change'), blocking_codes: data.getAll('blocking') as BlockingCode[] }), refresh)
  }
  return <form className="panel detail-panel form-stack" onSubmit={update}>
    <h2>{t('السياسة التجريبية', 'Provisional Policy')}</h2>
    <p className="muted">{t('اترك الحد فارغاً لإيقاف التنبيه. تطبّق حدود التنبيه على التشغيلات الجديدة.', 'Leave a threshold blank to disable it. Thresholds apply to newly evaluated runs and projections.')}</p>
    <div className="form-grid">
      <label className="field">{t('حد الإشغال ٪', 'Occupancy threshold (%)')}<input name="occupancy" type="number" min="0" max="100" step="0.01"
        defaultValue={policy.occupancy_threshold ?? ''}/></label>
      <label className="field">{t('حد التغير بالنقاط المئوية', 'Daily change threshold (pp)')}<input name="change" type="number" min="0.01" max="100" step="0.01"
        defaultValue={policy.change_threshold ?? ''}/></label>
    </div>
    <fieldset><legend>{t('القواعد المانعة للاعتماد', 'Approval-Blocking Quality Rules')}</legend><div className="check-row">
      {(Object.keys(rules) as BlockingCode[]).map(code => <label key={code}>
        <input name="blocking" value={code} type="checkbox" defaultChecked={policy.blocking_codes.includes(code)}/>{rules[code]}
      </label>)}</div></fieldset>
    {action.error && <Failure>{action.error}</Failure>}
    <button className="button primary" disabled={action.busy}>{t('حفظ السياسة', 'Save Policy')}</button>
  </form>
}

export function Administration({ user }: { user: User }) {
  const { locale, t } = useLocale()
  const roles = locale === 'en' ? roleLabelEn : roleLabel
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
    {policy.loading && <Status>{t('جارٍ تحميل السياسة…', 'Loading policy…')}</Status>}
    {policy.error && <Failure retry={policy.retry}>{policy.error}</Failure>}
    {policy.data && <PolicyForm policy={policy.data} refresh={policy.retry}/>}
    <section className="panel detail-panel form-stack">
      <h2>{t('حسابات العرض المحلي', 'Local Demo Accounts')}</h2>
      <form className="form-stack" onSubmit={provision}>
        <div className="form-grid"><label className="field">{t('اسم الحساب الاصطناعي', 'Synthetic account username')}<input required name="username" dir="ltr" maxLength={40}/></label>
          <label className="field">{t('كلمة مرور الحساب', 'Account password')}<input required name="password" type="password" dir="ltr"
            autoComplete="new-password" minLength={14} maxLength={128}/></label>
          <label className="field">{t('الدور', 'Role')}<select name="role" defaultValue="analyst">{(Object.keys(roles) as Role[]).map(role =>
            <option key={role} value={role}>{roles[role]}</option>)}</select></label></div>
        <button className="button primary" disabled={action.busy}>{t('إضافة حساب', 'Add Account')}</button>
      </form>
      {action.error && <Failure>{action.error}</Failure>}
      {action.saved && <Status>{t('حُفظ الإجراء الإداري.', 'Administrative action saved.')}</Status>}
      {users.loading && <Status>{t('جارٍ تحميل الحسابات…', 'Loading accounts…')}</Status>}
      {users.error && <Failure retry={users.retry}>{users.error}</Failure>}
      {!!users.data?.length && <Table label={t('الحسابات', 'Accounts')} headers={locale === 'en' ? ['Username', 'Role', 'Status', 'Action'] : ['الاسم', 'الدور', 'الحالة', 'الإجراء']}>
        {users.data.map(account => <tr key={account.id}><td><bdi>{account.username}</bdi></td><td>{roles[account.role]}</td>
          <td>{account.active ? t('نشط', 'Active') : t('معطّل', 'Inactive')}</td>
          <td>{account.active && account.id !== user.id && <button className="button secondary" disabled={action.busy}
            onClick={() => void action.perform(() => deactivateUser(account.id), users.retry)}>{t('تعطيل', 'Deactivate')}</button>}</td></tr>)}
      </Table>}
    </section>
  </>
}
