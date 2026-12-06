import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { explainError } from './api'
import type { Unit } from './api'
import { alertLabel, stateLabel } from './governanceApi'
import type { Role } from './governanceApi'
import { activeExecution, cancelExecution, confirmDraft, executionPath, getCatalog, getExecution,
  stateLabels, submitQuestion } from './copilotApi'
import type { Execution, Fact, Language, Reference, ScopeSelection } from './copilotApi'
import { EvidenceDrawer } from './EvidenceDrawer'
import { Icon, Failure, IssueTable, Status, Table } from './ui'
import { useResource } from './useResource'

import type { CommandContext } from './commandContext'
type Turn = { question: string; run: Execution }
const labels = (language: Language) => (ar: string, en: string) => language === 'ar' ? ar : en
const refKey = (ref: Reference) => ref.report_id ? ref.report_id + '/' + ref.report_version : ref.run_id
const suggestions = [
  ['ما نسبة الإشغال المرجّح؟', 'What is the weighted occupancy?', 'run'],
  ['ما نسبة اكتمال البيانات؟', 'What is the data completeness?', 'run'],
  ['قارن الوحدات', 'Compare facilities', 'run'],
  ['اعرض مشاكل جودة البيانات', 'Show data quality issues', 'run'],
  ['اعرض حالة التقرير', 'Show report status', 'status'],
  ['جهّز مسودة تقرير', 'Prepare a report draft', 'draft'],
  ['اعرض التقارير المعتمدة', 'Show released reports', 'approved'],
] as const

export function ToolTrace({ run, language = 'ar' }: { run: Execution; language?: Language }) {
  const t = labels(language)
  if (!run.tools.length) return null
  return <details className="copilot-evidence"><summary>{t('ملخص التنفيذ والتحقق', 'Execution and evidence verification')}</summary>
    <p><bdi>{run.agent} · {run.agent_version}</bdi> · {t('التحقق', 'Evidence')} <bdi>{run.evidence}</bdi></p>
    <ul>{run.tools.map((tool, index) => <li key={tool.name + index}>
      <bdi>{tool.name} {tool.version} · {tool.access} · {tool.outcome} · {tool.duration_ms} ms</bdi>
    </li>)}</ul>
  </details>
}

function Evidence({ fact, execution, language }: { fact: Fact; execution: string; language: Language }) {
  const t = labels(language)
  const format = new Intl.NumberFormat(language === 'ar' ? 'ar-EG' : 'en', { maximumFractionDigits: 2 })
  const number = (value: number | null) => value === null ? t('غير متاح', 'Unavailable') : format.format(value)
  return <div className="copilot-fact">
    {fact.truncated && <p className="muted">{t('يعرض كل قسم أول ٤٠ نتيجة.', 'Each section shows its first 40 results.')}</p>}
    {fact.tool === 'report_status' && <Table label={t('حالة التقارير', 'Report status')}
      headers={[t('التقرير', 'Report'), t('الإصدار', 'Version'), t('الحالة', 'Status')]}>
      {fact.references.map(ref => <tr key={refKey(ref)}><td><bdi>{ref.report_id}</bdi></td>
        <td>{ref.report_version}</td><td>{ref.report_status &&
          (language === 'ar' ? stateLabel[ref.report_status] : ref.report_status)}</td></tr>)}
    </Table>}
    {fact.groups.length > 0 && <Table label={t('المؤشرات المتحققة', 'Verified indicators')}
      headers={[t('المجموعة', 'Group'), t('أيام الأسرة', 'Bed-days'), t('الأيام المشغولة', 'Occupied'),
        t('الإشغال %', 'Occupancy %'), t('الاكتمال %', 'Coverage %'), t('الأدلة', 'Evidence')]}>
      {fact.groups.map(item => <tr key={item.key}><td><bdi>{item.key === 'period' ? t('الفترة', 'Period') : item.key}</bdi></td>
        <td>{number(item.metrics.period.bed_days)}</td><td>{number(item.metrics.period.occupied_bed_days)}</td>
        <td>{number(item.metrics.period.occupancy_pct)}</td><td>{number(item.metrics.completeness_pct)}</td>
        <td><details><summary>{t('سطور المصدر', 'Source lines')}</summary>
          <bdi>{item.source_lines.join(', ') || '—'}</bdi></details></td></tr>)}
    </Table>}
    {fact.tool === 'quality' && <div className="form-stack">
      <p className="copilot-warning">{t('راجع سجلات الجودة وأيام الوحدات المتأثرة.', 'Review quality findings and affected facility-days.')}</p>
      {!!fact.blocking_rules.length && <p>{t('قواعد منع الاعتماد النشطة', 'Active approval-blocking rules')} ·
        {' '}<bdi>{fact.blocking_rules.join(', ')}</bdi></p>}
      {language === 'ar' ? <IssueTable items={fact.issues}/> : <Table label="Data quality" headers={['Source line', 'Rule', 'Field']}>
        {fact.issues.map(item => <tr key={item.line + item.code}><td>{item.line}</td><td>{item.code}</td><td>{item.field ?? '—'}</td></tr>)}
      </Table>}
      {!!fact.gaps.length && <ul>{fact.gaps.map(gap => <li key={gap.unit + gap.day}>
        <bdi>{gap.unit} · {gap.day}</bdi> · {gap.status === 'missing' ? t('مفقود', 'Missing') : t('غير صالح', 'Invalid')}
      </li>)}</ul>}
    </div>}
    {!!fact.rows.length && <Table label={t('سطور الأدلة', 'Evidence rows')}
      headers={[t('السطر', 'Line'), t('الوحدة', 'Facility'), t('التاريخ', 'Date'), t('الأسرة', 'Beds'), t('المشغولة', 'Occupied')]}>
      {fact.rows.map(row => <tr key={row.line}><td>{number(row.line)}</td><td><bdi>{row.unit}</bdi></td>
        <td><bdi>{row.day}</bdi></td><td>{number(row.beds)}</td><td>{number(row.occupied)}</td></tr>)}
    </Table>}
    {fact.tool === 'alerts' && <ul>{fact.alerts.map(alert => <li key={alert.id}>
      {language === 'ar' ? alertLabel[alert.code] : alert.code.replaceAll('_', ' ')} · <bdi>{alert.evidence.dates.join(' / ')}</bdi>
      {alert.evidence.observed !== null && <span> · {t('القيمة', 'Observed')} {number(alert.evidence.observed)}
        {' · '}{t('الحد', 'Threshold')} {number(alert.evidence.threshold)}</span>}
    </li>)}</ul>}
    {!!fact.definitions.length && <details className="copilot-evidence"><summary>{t('تعريفات المؤشرات', 'KPI definitions')}</summary>
      <ul>{fact.definitions.map(definition => <li key={definition.id}>
        {language === 'ar' ? definition.label_ar : definition.label_en} · <bdi>{definition.id} {definition.version}</bdi>
        <div lang="en" dir="ltr">{definition.description} {definition.missing} {definition.zero_denominator}</div>
      </li>)}</ul></details>}
    {!!fact.references.length && <EvidenceDrawer label={t('مرجع الأدلة', 'Evidence references')} close={t('إغلاق', 'Close')}
      source={t('مصدر البيانات · مجموعة توضيحية لأغراض العرض', 'Data source · synthetic demonstration dataset')}>
      {fact.references.map(ref => <dl className="source-details" key={refKey(ref)}>
        <div><dt>{t('مجموعة البيانات', 'Dataset ID')}</dt><dd><bdi>{ref.run_id}</bdi></dd></div>
        <div><dt>{t('الفترة', 'Reporting period')}</dt><dd><bdi>{ref.start} / {ref.end}</bdi></dd></div>
        <div><dt>{t('المنشآت', 'Facilities')}</dt><dd><bdi>{ref.facilities.join(' · ')}</bdi></dd></div>
        <div><dt>{t('نوع المصدر', 'Source type')}</dt><dd><bdi>{ref.source.kind.toUpperCase()}</bdi></dd></div>
        <div><dt>{ref.source.sha256 ? t('بصمة الملف', 'File digest') : t('إصدار المولد', 'Generator version')}</dt>
          <dd><bdi>{ref.source.sha256 ?? ref.source.generator_version}</bdi></dd></div>
        {ref.report_id && <><div><dt>{t('إصدار التقرير', 'Report version')}</dt><dd><bdi>{ref.report_id} / v{ref.report_version}</bdi></dd></div>
          <div><dt>{t('بصمة لقطة الأدلة', 'Snapshot digest')}</dt><dd><bdi>{ref.snapshot_sha256}</bdi></dd></div></>}
        {ref.report_status && <div><dt>{t('حالة التقرير', 'Report status')}</dt><dd>{language === 'ar' ? stateLabel[ref.report_status] : ref.report_status}</dd></div>}
      </dl>)}
      <a href={executionPath(execution)} target="_blank" rel="noreferrer">{t('فتح سجل الأدلة التقني (JSON، نافذة جديدة)', 'Open technical evidence record (JSON, new window)')}</a>
    </EvidenceDrawer>}
    {fact.draft && <p>{t('معرّف المسودة', 'Draft ID')} <bdi>{fact.draft.report_id} / v{fact.draft.version}</bdi></p>}
  </div>
}

export function Copilot({ role, initialQuestion = '', initialRun, context }: { role: Role; initialQuestion?: string; initialRun?: string; context?: CommandContext }) {
  const catalog = useResource(getCatalog)
  if (catalog.loading) return <Status>جارٍ تحميل النطاق المصرح به…</Status>
  if (catalog.error) return <Failure retry={catalog.retry}>{catalog.error}</Failure>
  const runs = catalog.data?.runs ?? []
  const options=[...runs,...(catalog.data?.reports??[])]
  const initial=context?options.find(r=>(r.report_id?'report:'+r.report_id+':'+r.report_version:'run:'+r.run_id)===context.source):runs.find(run=>run.run_id===initialRun)
  if(context && (!initial || (context.facility && !initial.facilities.some(f=>f===context.facility))))return <Status>النطاق المحدد غير متاح للمساعد.</Status>
  return <Conversation context={context} role={role} initialQuestion={initialQuestion} options={[...runs, ...(catalog.data?.reports ?? [])]}
    initial={initial}/>
}

function Conversation({ role, initialQuestion, options, initial, context }: {
  role: Role; initialQuestion: string; options: Reference[]; initial?: Reference; context?: CommandContext
}) {
  const [language, setLanguage] = useState<Language>('ar')
  const [question, setQuestion] = useState(initialQuestion)
  const [selected, setSelected] = useState(initial ? refKey(initial) : '')
  const [facilities, setFacilities] = useState<Unit[]>(context?.facility ? (initial?.facilities??[]).filter(f=>f===context.facility) : initial?.facilities ?? [])
  const [start, setStart] = useState(context?.start || initial?.start || '')
  const [end, setEnd] = useState(context?.end || initial?.end || '')
  const [turns, setTurns] = useState<Turn[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [pollRetry, setPollRetry] = useState(0)
  const action = useRef(false)
  const field = useRef<HTMLTextAreaElement>(null)
  const t = labels(language)
  const source = options.find(item => refKey(item) === selected)
  const current = turns.at(-1)?.run
  const runningId = current && activeExecution(current.state) ? current.id : undefined

  function update(run: Execution) {
    setTurns(previous => previous.map(turn => turn.run.id === run.id &&
      (!activeExecution(run.state) || activeExecution(turn.run.state)) ? { ...turn, run } : turn))
  }

  useEffect(() => {
    if (!runningId) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      try {
        const run = await getExecution(runningId, controller.signal)
        if (controller.signal.aborted) return
        update(run)
        if (activeExecution(run.state)) timer = setTimeout(() => void poll(), 450)
      } catch (failure) {
        if (!controller.signal.aborted) setError(explainError(failure))
      }
    }
    timer = setTimeout(() => void poll(), 200)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [runningId, pollRetry])

  function pick(key: string) {
    const item = options.find(choice => refKey(choice) === key)
    setSelected(key)
    setFacilities(item?.facilities ?? [])
    setStart(item?.start ?? '')
    setEnd(item?.end ?? '')
  }

  async function perform(work: () => Promise<void>) {
    if (action.current) return
    action.current = true
    setBusy(true)
    setError(undefined)
    try { await work() } catch (failure) { setError(explainError(failure)) }
    finally { action.current = false; setBusy(false) }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const prompt = question.trim()
    if (!prompt || runningId) return
    const selection: ScopeSelection = source?.report_id && source.report_version !== null
      ? { report_id: source.report_id, report_version: source.report_version, facilities: source.facilities }
      : source ? { run_id: source.run_id, start, end, facilities } : {}
    void perform(async () => {
      const run = await submitQuestion(prompt, language, selection)
      setTurns(previous => [...previous.slice(-9), { question: prompt, run }])
      setQuestion('')
    })
  }

  return <div className="copilot-layout" lang={language} dir={language === 'ar' ? 'rtl' : 'ltr'}>
    <section className="panel detail-panel form-stack">
      <div className="report-heading"><h2>{t('اسأل عن بيانات التشغيل', 'Ask about operational data')}</h2>
        <label className="field">{t('اللغة', 'Language')} <select value={language}
          onChange={event => setLanguage(event.target.value as Language)}>
          <option value="ar">العربية</option><option value="en">English</option>
        </select></label></div>
      <form onSubmit={submit} className="form-stack">
        <p className="muted">{t('اختر سؤالاً مدعوماً ثم راجع نطاق الإجابة قبل الإرسال.', 'Choose a supported question and review its scope before sending.')}</p>
        <div className="actions" id="copilot-suggestions" role="group" tabIndex={-1}
          aria-label={t('أسئلة مقترحة', 'Suggested questions')}>
          {suggestions.filter(([, , kind]) => role === 'executive' ? kind === 'status' || kind === 'approved'
            : kind !== 'approved' && (kind !== 'draft' || role !== 'reviewer'))
            .map(([ar, en]) => <button type="button" className="button secondary" key={en}
              onClick={() => { setQuestion(t(ar, en)); field.current?.focus() }}><Icon name="copilot"/>{t(ar, en)}</button>)}
        </div>

        <label className="field">{t('التشغيل أو إصدار التقرير', 'Saved run or report version')}
          <select value={selected} onChange={event => pick(event.target.value)}>
            <option value="">{t('بلا تحديد', 'None selected')}</option>
            {options.map(item => <option key={refKey(item)} value={refKey(item)}>
              {item.report_id ? t('تقرير', 'Report') : t('تشغيل', 'Run')} · {String.fromCodePoint(0x2066) + item.start + ' / ' + item.end + ' · ' + refKey(item).slice(0, 8) + String.fromCodePoint(0x2069)}
              {item.report_status ? ' · ' + (language === 'ar' ? stateLabel[item.report_status] : item.report_status) : ''}
            </option>)}</select></label>
        {source && !source.report_id && <fieldset><legend>{t('نطاق التشغيل', 'Run scope')}</legend>
          <div className="form-grid">
            <label className="field">{t('بداية الفترة', 'Period start')}<input type="date" required value={start}
              min={source.start} max={end || source.end} onChange={event => setStart(event.target.value)}/></label>
            <label className="field">{t('نهاية الفترة', 'Period end')}<input type="date" required value={end}
              min={start || source.start} max={source.end} onChange={event => setEnd(event.target.value)}/></label>
          </div>
          <div className="check-row">{source.facilities.map(unit => <label key={unit}><input type="checkbox"
            checked={facilities.includes(unit)} onChange={event => setFacilities(previous =>
              event.target.checked ? [...previous, unit] : previous.filter(item => item !== unit))}/><bdi>{unit}</bdi></label>)}</div>
        </fieldset>}
        <label className="field">{t('السؤال', 'Question')}<textarea ref={field} dir="auto" rows={3} maxLength={480}
          value={question} onChange={event => setQuestion(event.target.value)} required/></label>
        <div className="actions"><button className="button primary" disabled={busy || Boolean(runningId) || !question.trim()
          || Boolean(source && !source.report_id && !facilities.length)}>{t('إرسال السؤال', 'Send question')}</button>
          {current && activeExecution(current.state) && <button type="button" className="button secondary" disabled={busy}
            onClick={() => void perform(async () => update(await cancelExecution(current.id)))}>{t('إلغاء التنفيذ', 'Cancel execution')}</button>}
        </div>
      </form>
      {error && <Failure retry={runningId ? () => { setError(undefined); setPollRetry(value => value + 1) } : undefined}>{error}</Failure>}
    </section>
    <section className="copilot-history" aria-label={t('المحادثة', 'Conversation')} aria-live="polite" aria-relevant="additions text">
      {!turns.length && <div className="conversation-start"><span className="icon-box"><Icon name="copilot"/></span>
        <h2>{t('مساحة الإجابة', 'Answer workspace')}</h2>
        <p>{t('تظهر هنا الإجابة ومراجع الأدلة بعد إرسال السؤال.', 'Send a question to see its answer and source evidence here.')}</p></div>}
      {turns.map(({ question: prompt, run }) => <article className="panel detail-panel form-stack conversation-turn" key={run.id}>
        <p className="copilot-question" dir="auto">{prompt}</p>
        <p className="answer-status">{t(...stateLabels[run.state])} · {run.provider === 'deterministic'
          ? t('إجابة حتمية', 'Deterministic answer') : t('تصنيف بمساعدة نموذج', 'Model-assisted routing')}</p>
        {run.provider_error && <p className="copilot-warning">{t('تعذّر التصنيف بالنموذج. استُخدم المسار الحتمي.',
          'Model routing was unavailable. Deterministic fallback applied.')}</p>}
        {run.answer && <div lang={run.language} dir={run.language === 'ar' ? 'rtl' : 'ltr'}>
          <p>{run.answer.message}</p>
          {run.state === 'ABSTAINED' && <a href="#copilot-suggestions">
            {labels(run.language)('اختر سؤالاً مقترحاً', 'Choose a suggested question')}
          </a>}
          {run.answer.facts.map(fact => <Evidence key={fact.tool} fact={fact} execution={run.id} language={run.language}/>)}
        </div>}
        <ToolTrace run={run} language={language}/>
        {run.state === 'AWAITING_CONFIRMATION' && <div className="actions">
          <button className="button primary" disabled={busy}
            onClick={() => void perform(async () => update(await confirmDraft(run.id)))}>{t('تأكيد إنشاء المسودة', 'Confirm draft creation')}</button>
          <button className="button secondary" disabled={busy}
            onClick={() => void perform(async () => update(await cancelExecution(run.id)))}>{t('إلغاء المسودة', 'Cancel proposal')}</button>
        </div>}
      </article>)}
    </section>
  </div>
}
