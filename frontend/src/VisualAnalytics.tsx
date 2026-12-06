import { useEffect, useId, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { CommandData } from './commandContext'
import { n, pct, valueText } from './ui'
import { capacitySegments, scenarioRate } from './visualMetrics'
import './visualAnalytics.css'

type Lens = 'capacity'|'performance'|'quality'
const titles:Record<Lens,string> = {capacity:'تحليل السعة',performance:'أداء المنشآت',quality:'جودة التغطية'}
const lenses:Lens[] = ['capacity','performance','quality']
interface Props {
  data: CommandData; lens: Lens; sourceLabel:string; period:string; scopeLabel:string
  filter:(day:string)=>void; open:(id:string)=>void; inspect:(lines:number[])=>void
}
function Panel({name, insight, children}:{name:string;insight?:string;children:ReactNode}){
  return <section className="va-panel"><header><h3>{name}</h3>{insight&&<small>{insight}</small>}</header>{children}</section>
}
function Capacity({data,filter,inspect}:Props) {
  const m=data.metrics
  const beds=m?.period.bed_days??null
  const occupied=m?.period.occupied_bed_days??null
  const cap=capacitySegments(beds,occupied)
  const [delta,setDelta]=useState('0')
  const validDelta=/^-?\d{1,9}$/.test(delta)
  const hypothetical=validDelta?scenarioRate(beds,occupied,Number(delta)):null
  const previous=data.briefing.previous
  const current=m?.period.occupancy_pct??null
  const prior=current!==null&&previous?Math.round((current-previous.points)*100)/100:null
  return <div className="va-grid">
    <Panel name="توزيع أيام الأسرة" insight="أيام الأسرة المشغولة والمتبقية">
      <div className="va-donut-line"><div aria-hidden="true" className="va-donut" style={{'--rate':(cap?.rate??0)+'%'} as CSSProperties}><span>{pct(cap?.rate??null)}</span></div>
        <dl><dt>مشغولة</dt><dd>{valueText(cap?.occupied??null)}</dd><dt>متبقية</dt><dd>{valueText(cap?.free??null)}</dd></dl></div>
      <button className="text-button" onClick={()=>inspect(data.source_lines)}>دليل السعة</button>
    </Panel>
    <Panel name="مقارنة الإشغال" insight="فترتان مكتملتان ومتساويتان">
      <div className="va-bars">{[['الفترة المختارة',current],['الفترة السابقة',prior]].map(([label,v])=><div key={String(label)}><span>{label}</span><i aria-hidden="true"><b style={{width:(v??0)+'%'}}/></i><strong>{pct(typeof v==='number'?v:null)}</strong></div>)}</div>
      {previous?<button className="text-button" onClick={()=>inspect(previous.source_lines)}>{previous.start} — {previous.end} · {n(previous.points)} نقطة مئوية</button>:<p>لا توجد فترة سابقة قابلة للمقارنة.</p>}
    </Panel>
    <Panel name="تقويم الإشغال" insight="اختر يومًا لتصفية نطاق التحليل">
      <div className="va-heat">{data.trend.map(t=><button key={t.day} className={'va-heat-'+(t.metrics?.period.occupancy_pct==null?'na':Math.min(3,Math.floor(t.metrics.period.occupancy_pct/25)))} onClick={()=>filter(t.day)} title={t.day+' · '+pct(t.metrics?.period.occupancy_pct??null)} aria-label={t.day+' · '+pct(t.metrics?.period.occupancy_pct??null)}>
        <time>{t.day.slice(5)}</time><b>{pct(t.metrics?.period.occupancy_pct??null)}</b></button>)}</div>
      {!data.trend.length&&<p>لا تتوفر أيام متاحة في هذا الإصدار.</p>}
    </Panel>
    <Panel name="محاكاة السعة" insight="سيناريو محلي مستقل عن التقرير">
      <label className="field">تعديل أيام الأسرة المتاحة<input type="number" step="1" min={beds===null?undefined:-beds} max="999999999" value={delta} onChange={e=>setDelta(e.target.value)}/></label>
      <p className="va-print-note">تعديل أيام الأسرة المتاحة · {validDelta?n(Number(delta)):'غير متاح'}</p>
      <p aria-live="polite">الإشغال الافتراضي <strong>{pct(hypothetical)}</strong></p>
      {hypothetical===null&&<small>يلزم عدد صحيح وسعة موجبة تغطي الإشغال المسجل.</small>}
    </Panel>
  </div>
}
function Performance({data,open}:Props) {
  const id=useId()
  const max=Math.max(1,...data.facilities.map(f=>f.metrics?.period.bed_days??0))
  return <div className="va-grid"><Panel name="السعة حسب المنشأة" insight="تدرّج مشترك لأيام الأسرة">
    <div className="va-compare">{data.facilities.map(f=>{
      const p=f.metrics?.period
      const cap=capacitySegments(p?.bed_days??null,p?.occupied_bed_days??null)
      return <button key={f.id} onClick={()=>open(f.id)}><span><bdi>{f.id}</bdi><strong>{pct(cap?.rate??null)}</strong></span>
        <i className="va-stack" aria-hidden="true"><b style={{width:100*(cap?.occupied??0)/max+'%'}}/><em style={{width:100*(cap?.free??0)/max+'%'}}/></i>
        <small>مشغولة {valueText(cap?.occupied??null)} · متبقية {valueText(cap?.free??null)}</small></button>
    })}</div></Panel>
    <Panel name="السعة والإشغال" insight="كل نقطة تمثل منشأة">
      <svg viewBox="0 0 320 154" className="va-scatter" role="img" aria-labelledby={id}><title id={id}>الإشغال مقابل أيام الأسرة. القيم والأدلة في قائمة المنشآت.</title>
        {[0,50,100].map(v=><g key={v}><line x1="32" x2="304" y1={130-v} y2={130-v}/><text x="28" y={133-v} textAnchor="end">{v}%</text></g>)}
        {data.facilities.map(f=>{const p=f.metrics?.period;if(!p||p.occupancy_pct===null||p.bed_days===null)return null
          return <circle key={f.id} cx={34+262*p.bed_days/max} cy={130-p.occupancy_pct} r="6"><title>{f.id} · {pct(p.occupancy_pct)}</title></circle>})}
        <text x="32" y="150">0</text><text x="304" y="150" textAnchor="end">{max}</text>
      </svg><small>الأفقي · أيام الأسرة المتاحة ·  الرأسي · نسبة الإشغال</small></Panel></div>
}
function Quality({data,open}:Props){
  return <Panel name="مصفوفة جودة التغطية" insight="أيام المنشأة ضمن الفترة">
    <div className="table-scroll"><table className="va-matrix"><thead><tr>{['المنشأة','صالحة','متوقعة','مفقودة','غير صالحة','الاكتمال'].map(h=><th key={h} scope="col">{h}</th>)}</tr></thead>
      <tbody>{data.facilities.map(f=><tr key={f.id}><th scope="row"><button className="text-button" onClick={()=>open(f.id)}>{f.id}</button></th>
        <td>{valueText(f.metrics?.valid_unit_days??null)}</td><td>{valueText(f.metrics?.expected_unit_days??null)}</td>
        {(['missing','invalid'] as const).map(status=><td key={status}>{n(data.gaps.filter(g=>g.unit===f.id&&g.status===status).length)}</td>)}<td>{pct(f.metrics?.completeness_pct??null)}</td></tr>)}</tbody></table></div>
    <small>{data.issues_available?'ملاحظات سطور المصدر · '+n(data.issues.length):'تفاصيل الملاحظات غير متاحة لهذا النطاق.'}</small></Panel>
}
function Charts(props:Props) {
  return props.lens==='capacity'?<Capacity {...props}/>:props.lens==='performance'?<Performance {...props}/>:<Quality {...props}/>
}
function initialCompact(){try{return localStorage.getItem('gothi.visual.compact')==='1'}catch{return false}}
export function VisualAnalytics(props:Props) {
  const [compact,setCompact]=useState(initialCompact)
  const [slide,setSlide]=useState<Lens>(props.lens)
  const [note,setNote]=useState(false)
  const dlg=useRef<HTMLDialogElement>(null)
  const [presentation,setPresentation]=useState(false)
  function leaveFullscreen(){
    if(document.fullscreenElement===document.documentElement)void document.exitFullscreen().catch(()=>{})
  }
  function close(){dlg.current?.close();setPresentation(false);leaveFullscreen()}
  useEffect(()=>{
    if(!presentation)return
    const node=dlg.current
    function exited(){if(!document.fullscreenElement&&node?.open){node.close();setPresentation(false)}}
    document.addEventListener('fullscreenchange',exited)
    return ()=>document.removeEventListener('fullscreenchange',exited)
  },[presentation])
  function step(delta:number){setSlide(prev=>lenses[(lenses.indexOf(prev)+delta+lenses.length)%lenses.length])}
  function present(){
    setSlide(props.lens);setNote(false);setPresentation(true)
    dlg.current?.showModal()
    void document.documentElement.requestFullscreen?.().catch(()=>{/* Native dialog remains available. */})
  }
  function toggle(){setCompact(v=>!v);try{localStorage.setItem('gothi.visual.compact',compact?'0':'1')}catch{/* Session-only preference. */}}
  const presented={...props,lens:slide,filter:(day:string)=>{close();props.filter(day)},open:(id:string)=>{close();props.open(id)},inspect:(lines:number[])=>{close();props.inspect(lines)}}
  return <div className="va-shell" data-compact={compact}>
    <header className="va-head"><h2>{titles[props.lens]}</h2><div>
      <button onClick={toggle} aria-pressed={compact}>عرض مكثّف</button>
      <button onClick={()=>window.print()}>طباعة اللوحة</button>
      <button onClick={present}>عرض تقديمي</button>
    </div></header>
    <p className="va-print-note">مصدر البيانات · مجموعة توضيحية لأغراض العرض</p>
    <Charts {...props}/>
    <dialog ref={dlg} className="va-deck" aria-label="العرض التقديمي" onClose={()=>{setPresentation(false);leaveFullscreen()}}
      onKeyDown={e=>{if((e.target as HTMLElement).matches('input,select,textarea'))return
        if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();step(e.key==='ArrowLeft'?1:-1)}}}>
      {presentation&&<><header className="va-head"><h2>{titles[slide]}</h2><button onClick={close}>إنهاء العرض</button></header>
        <div className="va-scope">{props.sourceLabel} · {props.period} · {props.scopeLabel}<p className="data-note">مصدر البيانات · مجموعة توضيحية لأغراض العرض</p></div>
        <Charts {...presented}/>
        <footer><button onClick={()=>step(-1)}>السابق</button><span>{n(lenses.indexOf(slide)+1)} / {n(lenses.length)}</span><button onClick={()=>step(1)}>التالي</button>
        <button aria-pressed={note} onClick={()=>setNote(v=>!v)}>ملاحظات المتحدث</button></footer>
        {note&&<p>{props.data.briefing.follow_up}</p>}</>}
    </dialog>
  </div>
}
