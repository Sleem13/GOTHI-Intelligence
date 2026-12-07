import { useCallback, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { explainError, request } from './api'
import type { Report } from './governanceApi'
import { useLocale } from './i18n'
import type { Locale } from './i18n'
import { useResource } from './useResource'
import { Failure, Status } from './ui'
import './studio.css'

import { templateLabels, metricLabels, sectionLabels, presets, loadLayout, saveLayout } from './studioLayout'

type Job = { id: string; state: string; format: string; title: string; sha256?: string }
type Preview = {
  title: string; start: string; end: string; units: string[]
  kpis: Record<string, number | null>; source_note: string; evidence_sha256: string
  findings?: { severity: string; title: string; detail: string }[]
  tables: { key: string; title: string; headers: string[]; rows: (string | number | null)[][] }[]
}
const getHistory = (signal: AbortSignal) => request<Job[]>('/v1/studio/jobs', { signal })
function toggle(items: string[], key: string) {
  return items.includes(key) ? items.filter(x => x !== key) : [...items, key]
}

export function ReportingStudio({ report }: { report: Report }) {
  const { dir, t } = useLocale()
  const ref = useRef<HTMLDialogElement>(null)
  const [opened, open] = useState(false)
  return (
    <>
      <button type="button" className="button primary" onClick={() => { open(true); ref.current?.showModal() }}>
        {t('إعداد تقرير أو عرض تنفيذي', 'Create Executive Report or Deck')}
      </button>
      {createPortal(
        <dialog
          dir={dir}
          aria-label={t('مركز إعداد التقارير والعروض التنفيذية الذكية', 'Executive Reporting & Presentation Studio')}
          ref={ref}
          className="studio-dialog"
          onClose={() => open(false)}
        >
          <header>
            <h2>{t('مركز إعداد التقارير والعروض التنفيذية الذكية', 'Executive Reporting & Presentation Studio')}</h2>
            <button onClick={() => ref.current?.close()}>{t('إغلاق', 'Close')}</button>
          </header>
          {opened && <StudioForm key={report.report_id + '/' + report.version} report={report} />}
        </dialog>,
        document.body,
      )}
    </>
  )
}

function StudioForm({ report }: { report: Report }) {
  const { locale, t } = useLocale()
  const [initial] = useState(loadLayout)
  const [template, setTemplate] = useState(initial.template)
  const [format, setFormat] = useState(initial.format)
  const [exportLang, setExportLang] = useState<Locale>(initial.language ?? locale)
  const [chosen, setChosen] = useState(initial.metrics)
  const [parts, setParts] = useState(initial.sections)
  const [chart, setChart] = useState(initial.chart)
  const [landscape, setLandscape] = useState(initial.landscape)
  const [wide, setWide] = useState(initial.wide)
  const scope = report.snapshot.run.scope
  const [facility, setFacility] = useState('')
  const [start, setStart] = useState(scope.start)
  const [end, setEnd] = useState(scope.end)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  const [selection, setSelection] = useState<{ key: string; result: Preview }>()
  const guard = useRef(false)
  const history = useResource(getHistory)

  const tplMap = templateLabels(locale)
  const metMap = metricLabels(locale)
  const secMap = sectionLabels(locale)
  const states: Record<string, string> = {
    queued: t('في الانتظار', 'Queued'),
    generating: t('قيد الإنشاء', 'Generating'),
    completed: t('جاهز للتنزيل', 'Ready to download'),
    failed: t('تعذر الإنشاء', 'Failed'),
    cancelled: t('ملغى', 'Cancelled'),
  }

  const spec = JSON.stringify({
    report_id: report.report_id, version: report.version, template, format,
    language: exportLang, chart, wide, landscape, start, end,
    facility: facility || null, metrics: chosen, sections: parts,
  })
  const preview = selection?.key === spec ? selection.result : undefined
  const load = useCallback(
    () => request<Preview>('/v1/studio/preview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: spec }),
    [spec],
  )

  async function act(work: () => Promise<void>) {
    if (guard.current) return
    guard.current = true; setBusy(true); setError(''); setStatus('')
    try { await work() } catch (e) { setError(explainError(e)) } finally { guard.current = false; setBusy(false); history.retry() }
  }

  function savePreferences() {
    setError('')
    setStatus('')
    try {
      saveLayout({ template, format, language: exportLang, metrics: chosen, sections: parts, chart, landscape, wide })
      setStatus(t(
        'حُفظت إعدادات التنسيق والمؤشرات والأقسام على هذا الجهاز. يُحدَّد نطاق البيانات عند فتح التقرير.',
        'Layout, language, indicator, and section preferences saved locally. Data scope is bound when opening a report.',
      ))
    } catch {
      setError(t('تعذر حفظ التفضيلات.', 'Could not save preferences.'))
    }
  }

  async function generate(id: string) {
    setStatus(t('جارٍ إنشاء الملف من الأدلة المعتمدة…', 'Generating file from approved evidence…'))
    await request('/v1/studio/jobs/' + id + '/generate', { method: 'POST' })
    setStatus(t('الملف جاهز في مركز التنزيل.', 'File is ready in the download center.'))
  }

  return (
    <div className="studio-body">
      <p className="data-note">
        {t('بيانات اصطناعية · إصدار معتمد للعرض المحلي', 'Synthetic data · Approved local version')} ·{' '}
        <bdi>{report.report_id.slice(0, 8)} / {report.version}</bdi>
      </p>
      <fieldset disabled={busy}>
        <legend>{t('مكتبة القوالب', 'Template Library')}</legend>
        <label>
          {t('القالب', 'Template')}
          <select value={template} onChange={e => { setTemplate(e.target.value); setParts(presets[e.target.value]) }}>
            {Object.entries(tplMap).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>
          {t('صيغة التنزيل', 'Export format')}
          <select value={format} onChange={e => setFormat(e.target.value)}>
            {['xlsx', 'pptx', 'pdf', 'svg', 'png'].map(f => <option key={f} value={f}>{f.toUpperCase()}</option>)}
          </select>
        </label>
        <label>
          {t('لغة الملف', 'Export language')}
          <select value={exportLang} onChange={e => setExportLang(e.target.value as Locale)}>
            <option value="ar">العربية (RTL)</option>
            <option value="en">English (LTR)</option>
          </select>
        </label>
        <label>
          {t('المنشأة', 'Facility')}
          <select value={facility} onChange={e => setFacility(e.target.value)}>
            <option value="">{t('كامل نطاق التقرير', 'Full report scope')}</option>
            {scope.expected_units.map(u => <option key={u}>{u}</option>)}
          </select>
        </label>
        <label>{t('من', 'From')}<input type="date" min={scope.start} max={end} value={start} onChange={e => setStart(e.target.value)} /></label>
        <label>{t('إلى', 'To')}<input type="date" min={start} max={scope.end} value={end} onChange={e => setEnd(e.target.value)} /></label>
      </fieldset>

      <fieldset disabled={busy}>
        <legend>{t('المؤشرات والأقسام', 'Indicators & Sections')}</legend>
        {Object.entries(metMap).map(([k, v]) => (
          <label key={k}><input type="checkbox" checked={chosen.includes(k)} onChange={() => setChosen(toggle(chosen, k))} />{v}</label>
        ))}
        {Object.entries(secMap).map(([k, v]) => (
          <label key={k}><input type="checkbox" checked={parts.includes(k)} onChange={() => setParts(toggle(parts, k))} />{v}</label>
        ))}
      </fieldset>

      <fieldset disabled={busy}>
        <legend>{t('تنسيق العرض', 'Presentation Layout')}</legend>
        <label>
          {t('الرسم البياني', 'Chart style')}
          <select value={chart} onChange={e => setChart(e.target.value)}>
            <option value="bar">{t('أعمدة المقارنة', 'Comparison bars')}</option>
            <option value="line">{t('خط زمني', 'Time-series line')}</option>
            <option value="none">{t('جداول فقط', 'Tables only')}</option>
          </select>
        </label>
        {format === 'pdf' && (
          <label><input type="checkbox" checked={landscape} onChange={e => setLandscape(e.target.checked)} />{t('A4 أفقي', 'Landscape A4')}</label>
        )}
        {format === 'pptx' && (
          <label><input type="checkbox" checked={wide} onChange={e => setWide(e.target.checked)} />{t('شاشة عريضة 16:9', 'Widescreen 16:9')}</label>
        )}
        <button disabled={!chosen.length} onClick={savePreferences}>{t('حفظ تفضيلات العرض', 'Save layout preferences')}</button>
      </fieldset>

      <div className="actions">
        <button
          className="button secondary"
          disabled={busy || !chosen.length || !start || !end || start > end}
          onClick={() => void act(async () => { setSelection({ key: spec, result: await load() }) })}
        >
          {t('معاينة التقرير', 'Preview report')}
        </button>
        <button
          className="button primary"
          disabled={busy || !preview}
          onClick={() => void act(async () => {
            const j = await request<Job>('/v1/studio/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: spec })
            await generate(j.id)
          })}
        >
          {t('إنشاء الملف', 'Generate file')}
        </button>
      </div>

      {error && <Failure>{error}</Failure>}
      {status && <Status>{status}</Status>}

      {preview && (
        <section className="studio-preview">
          <h3>{preview.title}</h3>
          <p>{preview.start} — {preview.end} · {preview.units.join(' / ')}</p>
          <dl>
            {Object.entries(preview.kpis).map(([k, v]) => (
              <div key={k}><dt>{metricLabels(exportLang)[k] ?? k}</dt><dd>{v ?? t('غير متاح', 'Unavailable')}</dd></div>
            ))}
          </dl>
          {preview.tables.map(tbl => (
            <details key={tbl.key}>
              <summary>{tbl.title} · {tbl.rows.length}</summary>
              {tbl.rows.length ? (
                <table>
                  <thead><tr>{tbl.headers.map(h => <th key={h}>{h}</th>)}</tr></thead>
                  <tbody>
                    {tbl.rows.slice(0, 6).map((r, i) => (
                      <tr key={i}>{r.map((v, j) => <td key={j}>{v ?? t('غير متاح', 'Unavailable')}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p>{t('لا توجد نتائج متاحة لهذا القسم.', 'No rows available for this section.')}</p>
              )}
            </details>
          ))}
          <small>{preview.source_note}</small>
        </section>
      )}

      <section>
        <h3>{t('مركز التنزيل وسجل الإنشاء', 'Download Center & Generation History')}</h3>
        {history.error && <Failure retry={history.retry}>{history.error}</Failure>}
        {!history.loading && !history.error && !history.data?.length && (
          <p>{t('لا توجد ملفات محفوظة ضمن صلاحياتك.', 'No generated files are retained in your scope.')}</p>
        )}
        {history.data?.map(j => (
          <div key={j.id} className="studio-job">
            <span>{j.title} · {j.format.toUpperCase()} · {states[j.state]}</span>
            {j.state === 'completed' && <a href={'/v1/studio/jobs/' + j.id + '/download'} download>{t('تنزيل الملف', 'Download')}</a>}
            {j.state === 'queued' && <button disabled={busy} onClick={() => void act(() => generate(j.id))}>{t('بدء الإنشاء', 'Start generation')}</button>}
            {['queued', 'generating'].includes(j.state) && (
              <button onClick={() => void act(async () => { await request('/v1/studio/jobs/' + j.id + '/cancel', { method: 'POST' }) })}>
                {t('إلغاء المهمة', 'Cancel job')}
              </button>
            )}
          </div>
        ))}
      </section>
    </div>
  )
}
