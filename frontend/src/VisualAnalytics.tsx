import { useEffect, useId, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { CommandData } from './commandContext'
import { useLocale } from './i18n'
import { capacitySegments, scenarioRate } from './visualMetrics'
import './visualAnalytics.css'

type Lens = 'capacity' | 'performance' | 'quality'
const lenses: Lens[] = ['capacity', 'performance', 'quality']
interface Props {
  data: CommandData; lens: Lens; sourceLabel: string; period: string; scopeLabel: string
  filter: (day: string) => void; open: (id: string) => void; inspect: (lines: number[]) => void
}
function Panel({ name, insight, children }: { name: string; insight?: string; children: ReactNode }) {
  return <section className="va-panel"><header><h3>{name}</h3>{insight && <small>{insight}</small>}</header>{children}</section>
}
function Capacity({ data, filter, inspect }: Props) {
  const { t, num, pct, val } = useLocale()
  const m = data.metrics
  const beds = m?.period.bed_days ?? null
  const occupied = m?.period.occupied_bed_days ?? null
  const cap = capacitySegments(beds, occupied)
  const [delta, setDelta] = useState('0')
  const validDelta = /^-?\d{1,9}$/.test(delta)
  const hypothetical = validDelta ? scenarioRate(beds, occupied, Number(delta)) : null
  const previous = data.briefing.previous
  const current = m?.period.occupancy_pct ?? null
  const prior = current !== null && previous ? Math.round((current - previous.points) * 100) / 100 : null
  return <div className="va-grid">
    <Panel name={t('توزيع أيام الأسرة', 'Bed-Day Distribution')} insight={t('أيام الأسرة المشغولة والمتبقية', 'Occupied vs available remaining bed-days')}>
      <div className="va-donut-line"><div aria-hidden="true" className="va-donut" style={{ '--rate': (cap?.rate ?? 0) + '%' } as CSSProperties}><span>{pct(cap?.rate ?? null)}</span></div>
        <dl><dt>{t('مشغولة', 'Occupied')}</dt><dd>{val(cap?.occupied ?? null)}</dd><dt>{t('متبقية', 'Remaining')}</dt><dd>{val(cap?.free ?? null)}</dd></dl></div>
      <button className="text-button" onClick={() => inspect(data.source_lines)}>{t('دليل السعة', 'Capacity evidence')}</button>
    </Panel>
    <Panel name={t('مقارنة الإشغال', 'Occupancy Comparison')} insight={t('فترتان مكتملتان ومتساويتان', 'Two complete equal-length periods')}>
      <div className="va-bars">{[[t('الفترة المختارة', 'Selected period'), current], [t('الفترة السابقة', 'Prior period'), prior]].map(([label, v]) => <div key={String(label)}><span>{label}</span><i aria-hidden="true"><b style={{ width: (v ?? 0) + '%' }} /></i><strong>{pct(typeof v === 'number' ? v : null)}</strong></div>)}</div>
      {previous ? <button className="text-button" onClick={() => inspect(previous.source_lines)}>{previous.start} — {previous.end} · {num(previous.points)} {t('نقطة مئوية', 'pp')}</button> : <p>{t('لا توجد فترة سابقة قابلة للمقارنة.', 'No comparable prior period available.')}</p>}
    </Panel>
    <Panel name={t('تقويم الإشغال', 'Occupancy Calendar')} insight={t('اختر يومًا لتصفية نطاق التحليل', 'Select any day to filter scope')}>
      <div className="va-heat">{data.trend.map(item => <button key={item.day} className={'va-heat-' + (item.metrics?.period.occupancy_pct == null ? 'na' : Math.min(3, Math.floor(item.metrics.period.occupancy_pct / 25)))} onClick={() => filter(item.day)} title={item.day + ' · ' + pct(item.metrics?.period.occupancy_pct ?? null)} aria-label={item.day + ' · ' + pct(item.metrics?.period.occupancy_pct ?? null)}>
        <time>{item.day.slice(5)}</time><b>{pct(item.metrics?.period.occupancy_pct ?? null)}</b></button>)}</div>
      {!data.trend.length && <p>{t('لا تتوفر أيام متاحة في هذا الإصدار.', 'No daily trend points available in this version.')}</p>}
    </Panel>
    <Panel name={t('محاكاة السعة', 'Capacity Simulation')} insight={t('سيناريو محلي مستقل عن التقرير', 'Local what-if scenario separate from report')}>
      <label className="field">{t('تعديل أيام الأسرة المتاحة', 'Adjust available bed-days')}<input type="number" step="1" min={beds === null ? undefined : -beds} max="999999999" value={delta} onChange={e => setDelta(e.target.value)} /></label>
      <p className="va-print-note">{t('تعديل أيام الأسرة المتاحة', 'Adjust available bed-days')} · {validDelta ? num(Number(delta)) : t('غير متاح', 'Unavailable')}</p>
      <p aria-live="polite">{t('الإشغال الافتراضي', 'Hypothetical occupancy')} <strong>{pct(hypothetical)}</strong></p>
      {hypothetical === null && <small>{t('يلزم عدد صحيح وسعة موجبة تغطي الإشغال المسجل.', 'Requires an integer adjustment with positive capacity covering recorded occupancy.')}</small>}
    </Panel>
  </div>
}
function Performance({ data, open }: Props) {
  const { t, pct, val } = useLocale()
  const id = useId()
  const max = Math.max(1, ...data.facilities.map(f => f.metrics?.period.bed_days ?? 0))
  return <div className="va-grid"><Panel name={t('السعة حسب المنشأة', 'Capacity by Facility')} insight={t('تدرّج مشترك لأيام الأسرة', 'Shared bed-day scale')}>
    <div className="va-compare">{data.facilities.map(f => {
      const p = f.metrics?.period
      const cap = capacitySegments(p?.bed_days ?? null, p?.occupied_bed_days ?? null)
      return <button key={f.id} onClick={() => open(f.id)}><span><bdi>{f.id}</bdi><strong>{pct(cap?.rate ?? null)}</strong></span>
        <i className="va-stack" aria-hidden="true"><b style={{ width: 100 * (cap?.occupied ?? 0) / max + '%' }} /><em style={{ width: 100 * (cap?.free ?? 0) / max + '%' }} /></i>
        <small>{t('مشغولة', 'Occupied')} {val(cap?.occupied ?? null)} · {t('متبقية', 'Remaining')} {val(cap?.free ?? null)}</small></button>
    })}</div></Panel>
    <Panel name={t('السعة والإشغال', 'Capacity vs Occupancy')} insight={t('كل نقطة تمثل منشأة', 'Each marker represents a facility')}>
      <svg viewBox="0 0 320 154" className="va-scatter" role="img" aria-labelledby={id}><title id={id}>{t('الإشغال مقابل أيام الأسرة. القيم والأدلة في قائمة المنشآت.', 'Occupancy vs available bed-days. Exact values and evidence appear in the facility list.')}</title>
        {[0, 50, 100].map(v => <g key={v}><line x1="32" x2="304" y1={130 - v} y2={130 - v} /><text x="28" y={133 - v} textAnchor="end">{v}%</text></g>)}
        {data.facilities.map(f => {
          const p = f.metrics?.period; if (!p || p.occupancy_pct === null || p.bed_days === null) return null
          return <circle key={f.id} cx={34 + 262 * p.bed_days / max} cy={130 - p.occupancy_pct} r="6"><title>{f.id} · {pct(p.occupancy_pct)}</title></circle>
        })}
        <text x="32" y="150">0</text><text x="304" y="150" textAnchor="end">{max}</text>
      </svg><small>{t('الأفقي · أيام الأسرة المتاحة · الرأسي · نسبة الإشغال', 'Horizontal · Available bed-days · Vertical · Occupancy %')}</small></Panel></div>
}
function Quality({ data, open }: Props) {
  const { locale, t, num, pct, val } = useLocale()
  const headers = locale === 'ar'
    ? ['المنشأة', 'صالحة', 'متوقعة', 'مفقودة', 'غير صالحة', 'الاكتمال']
    : ['Facility', 'Valid', 'Expected', 'Missing', 'Invalid', 'Completeness']
  return <Panel name={t('مصفوفة جودة التغطية', 'Coverage Quality Matrix')} insight={t('أيام المنشأة ضمن الفترة', 'Facility unit-days within selected period')}>
    <div className="table-scroll"><table className="va-matrix"><thead><tr>{headers.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
      <tbody>{data.facilities.map(f => <tr key={f.id}><th scope="row"><button className="text-button" onClick={() => open(f.id)}>{f.id}</button></th>
        <td>{val(f.metrics?.valid_unit_days ?? null)}</td><td>{val(f.metrics?.expected_unit_days ?? null)}</td>
        {(['missing', 'invalid'] as const).map(status => <td key={status}>{num(data.gaps.filter(g => g.unit === f.id && g.status === status).length)}</td>)}<td>{pct(f.metrics?.completeness_pct ?? null)}</td></tr>)}</tbody></table></div>
    <small>{data.issues_available ? t('ملاحظات سطور المصدر · ', 'Source validation issues · ') + num(data.issues.length) : t('تفاصيل الملاحظات غير متاحة لهذا النطاق.', 'File-level issue details are unavailable for this sub-scope.')}</small></Panel>
}
function Charts(props: Props) {
  return props.lens === 'capacity' ? <Capacity {...props} /> : props.lens === 'performance' ? <Performance {...props} /> : <Quality {...props} />
}
function initialCompact() { try { return localStorage.getItem('gothi.visual.compact') === '1' } catch { return false } }
export function VisualAnalytics(props: Props) {
  const { locale, t, num } = useLocale()
  const titles: Record<Lens, string> = {
    capacity: t('تحليل السعة', 'Capacity Analysis'),
    performance: t('أداء المنشآت', 'Facility Performance'),
    quality: t('جودة التغطية', 'Coverage Quality'),
  }
  const [compact, setCompact] = useState(initialCompact)
  const [slide, setSlide] = useState<Lens>(props.lens)
  const [note, setNote] = useState(false)
  const dlg = useRef<HTMLDialogElement>(null)
  const [presentation, setPresentation] = useState(false)
  function leaveFullscreen() {
    if (document.fullscreenElement === document.documentElement) void document.exitFullscreen().catch(() => { })
  }
  function close() { dlg.current?.close(); setPresentation(false); leaveFullscreen() }
  useEffect(() => {
    if (!presentation) return
    const node = dlg.current
    function exited() { if (!document.fullscreenElement && node?.open) { node.close(); setPresentation(false) } }
    document.addEventListener('fullscreenchange', exited)
    return () => document.removeEventListener('fullscreenchange', exited)
  }, [presentation])
  function step(delta: number) { setSlide(prev => lenses[(lenses.indexOf(prev) + delta + lenses.length) % lenses.length]) }
  function present() {
    setSlide(props.lens); setNote(false); setPresentation(true)
    dlg.current?.showModal()
    void document.documentElement.requestFullscreen?.().catch(() => { /* Native dialog remains available. */ })
  }
  function toggle() { setCompact(v => !v); try { localStorage.setItem('gothi.visual.compact', compact ? '0' : '1') } catch { /* Session-only preference. */ } }
  const presented = { ...props, lens: slide, filter: (day: string) => { close(); props.filter(day) }, open: (id: string) => { close(); props.open(id) }, inspect: (lines: number[]) => { close(); props.inspect(lines) } }
  return <div className="va-shell" data-compact={compact}>
    <header className="va-head"><h2>{titles[props.lens]}</h2><div>
      <button onClick={toggle} aria-pressed={compact}>{t('عرض مكثّف', 'Compact view')}</button>
      <button onClick={() => window.print()}>{t('طباعة اللوحة', 'Print view')}</button>
      <button onClick={present}>{t('عرض تقديمي', 'Present')}</button>
    </div></header>
    <p className="va-print-note">{t('مصدر البيانات · مجموعة توضيحية لأغراض العرض', 'Data source · Synthetic demonstration dataset')}</p>
    <Charts {...props} />
    <dialog ref={dlg} className="va-deck" aria-label={t('العرض التقديمي', 'Executive Presentation Mode')} onClose={() => { setPresentation(false); leaveFullscreen() }}
      onKeyDown={e => {
        if ((e.target as HTMLElement).matches('input,select,textarea')) return
        if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
          e.preventDefault()
          step((locale === 'ar' ? e.key === 'ArrowLeft' : e.key === 'ArrowRight') ? 1 : -1)
        }
      }}>
      {presentation && <><header className="va-head"><h2>{titles[slide]}</h2><button onClick={close}>{t('إنهاء العرض', 'Exit presentation')}</button></header>
        <div className="va-scope">{props.sourceLabel} · {props.period} · {props.scopeLabel}<p className="data-note">{t('مصدر البيانات · مجموعة توضيحية لأغراض العرض', 'Data source · Synthetic demonstration dataset')}</p></div>
        <Charts {...presented} />
        <footer><button onClick={() => step(-1)}>{t('السابق', 'Previous')}</button><span>{num(lenses.indexOf(slide) + 1)} / {num(lenses.length)}</span><button onClick={() => step(1)}>{t('التالي', 'Next')}</button>
          <button aria-pressed={note} onClick={() => setNote(v => !v)}>{t('ملاحظات المتحدث', 'Speaker notes')}</button></footer>
        {note && <p>{locale === 'ar' ? props.data.briefing.follow_up : 'Review coverage and evidence before taking administrative action.'}</p>}</>}
    </dialog>
  </div>
}
