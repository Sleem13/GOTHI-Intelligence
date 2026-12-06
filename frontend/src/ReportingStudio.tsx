import { useCallback, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { explainError, request } from './api'
import type { Report } from './governanceApi'
import { useResource } from './useResource'
import { Failure, Status } from './ui'
import './studio.css'

import { templates, metrics, sections, presets, loadLayout, saveLayout } from './studioLayout'

type Job={id:string;state:string;format:string;title:string;sha256?:string}
type Preview={title:string;start:string;end:string;units:string[];kpis:Record<string,number|null>;source_note:string;evidence_sha256:string;tables:{key:string;title:string;headers:string[];rows:(string|number|null)[][]}[]}
const states:Record<string,string>={queued:'في الانتظار',generating:'قيد الإنشاء',completed:'جاهز للتنزيل',failed:'تعذر الإنشاء',cancelled:'ملغى'}
const getHistory=(signal:AbortSignal)=>request<Job[]>('/v1/studio/jobs',{signal})
function toggle(items:string[],key:string){return items.includes(key)?items.filter(x=>x!==key):[...items,key]}

export function ReportingStudio({report}:{report:Report}){
  const ref=useRef<HTMLDialogElement>(null)
  const [opened,open]=useState(false)
  return <><button type="button" className="button primary" onClick={()=>{open(true);ref.current?.showModal()}}>إعداد تقرير أو عرض تنفيذي</button>
    {createPortal(<dialog dir="rtl" aria-label="مركز إعداد التقارير والعروض التنفيذية الذكية" ref={ref} className="studio-dialog" onClose={()=>open(false)}>
      <header><h2>مركز إعداد التقارير والعروض التنفيذية الذكية</h2><button onClick={()=>ref.current?.close()}>إغلاق</button></header>
      {opened&&<StudioForm key={report.report_id+'/'+report.version} report={report}/>}
    </dialog>, document.body)}</>
}
function StudioForm({report}:{report:Report}){
  const [initial]=useState(loadLayout)
  const [template,setTemplate]=useState(initial.template)
  const [format,setFormat]=useState(initial.format)
  const [chosen,setChosen]=useState(initial.metrics)
  const [parts,setParts]=useState(initial.sections)
  const [chart,setChart]=useState(initial.chart)
  const [landscape,setLandscape]=useState(initial.landscape)
  const [wide,setWide]=useState(initial.wide)
  const scope=report.snapshot.run.scope
  const [facility,setFacility]=useState('')
  const [start,setStart]=useState(scope.start)
  const [end,setEnd]=useState(scope.end)
  const [error,setError]=useState('')
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  const [selection,setSelection]=useState<{key:string;result:Preview}>()
  const guard=useRef(false)
  const history=useResource(getHistory)
  const spec=JSON.stringify({report_id:report.report_id,version:report.version,template,format,chart,wide,landscape,start,end,facility:facility||null,metrics:chosen,sections:parts})
  const preview=selection?.key===spec?selection.result:undefined
  const load=useCallback(()=>request<Preview>('/v1/studio/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:spec}),[spec])
  async function act(work:()=>Promise<void>){
    if(guard.current)return
    guard.current=true;setBusy(true);setError('');setStatus('')
    try{await work()}catch(e){setError(explainError(e))}finally{guard.current=false;setBusy(false);history.retry()}
  }
  function savePreferences() {
    setError('')
    setStatus('')
    try {
      saveLayout({template, format, metrics: chosen, sections: parts, chart, landscape, wide})
      setStatus('حُفظت إعدادات التنسيق والمؤشرات والأقسام على هذا الجهاز. يُحدَّد نطاق البيانات عند فتح التقرير.')
    } catch {
      setError('تعذر حفظ التفضيلات.')
    }
  }
  async function generate(id:string){
    setStatus('جارٍ إنشاء الملف من الأدلة المعتمدة…')
    await request('/v1/studio/jobs/'+id+'/generate',{method:'POST'})
    setStatus('الملف جاهز في مركز التنزيل.')
  }
  return <div className="studio-body">
    <p className="data-note">بيانات اصطناعية · إصدار معتمد للعرض المحلي · <bdi>{report.report_id.slice(0,8)} / {report.version}</bdi></p>
    <fieldset disabled={busy}><legend>مكتبة القوالب</legend>
      <label>القالب<select value={template} onChange={e=>{setTemplate(e.target.value);setParts(presets[e.target.value])}}>{Object.entries(templates).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>صيغة التنزيل<select value={format} onChange={e=>setFormat(e.target.value)}>{['xlsx','pptx','pdf','svg','png'].map(f=><option key={f} value={f}>{f.toUpperCase()}</option>)}</select></label>
      <label>المنشأة<select value={facility} onChange={e=>setFacility(e.target.value)}><option value="">كامل نطاق التقرير</option>{scope.expected_units.map(u=><option key={u}>{u}</option>)}</select></label>
      <label>من<input type="date" min={scope.start} max={end} value={start} onChange={e=>setStart(e.target.value)}/></label>
      <label>إلى<input type="date" min={start} max={scope.end} value={end} onChange={e=>setEnd(e.target.value)}/></label>
    </fieldset>
    <fieldset disabled={busy}><legend>المؤشرات والأقسام</legend>
      {Object.entries(metrics).map(([k,v])=><label key={k}><input type="checkbox" checked={chosen.includes(k)} onChange={()=>setChosen(toggle(chosen,k))}/>{v}</label>)}
      {Object.entries(sections).map(([k,v])=><label key={k}><input type="checkbox" checked={parts.includes(k)} onChange={()=>setParts(toggle(parts,k))}/>{v}</label>)}
    </fieldset>
    <fieldset disabled={busy}><legend>تنسيق العرض</legend><label>الرسم البياني<select value={chart} onChange={e=>setChart(e.target.value)}><option value="bar">أعمدة المقارنة</option><option value="line">خط زمني</option><option value="none">جداول فقط</option></select></label>
      {format==='pdf'&&<label><input type="checkbox" checked={landscape} onChange={e=>setLandscape(e.target.checked)}/>A4 أفقي</label>}
      {format==='pptx'&&<label><input type="checkbox" checked={wide} onChange={e=>setWide(e.target.checked)}/>شاشة عريضة 16:9</label>}
      <button disabled={!chosen.length} onClick={savePreferences}>حفظ تفضيلات العرض</button></fieldset>
    <div className="actions"><button className="button secondary" disabled={busy||!chosen.length||!start||!end||start>end} onClick={()=>void act(async()=>{setSelection({key:spec,result:await load()})})}>معاينة التقرير</button>
    <button className="button primary" disabled={busy||!preview} onClick={()=>void act(async()=>{const j=await request<Job>('/v1/studio/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:spec});await generate(j.id)})}>إنشاء الملف</button></div>
    {error&&<Failure>{error}</Failure>}{status&&<Status>{status}</Status>}
    {preview&&<section className="studio-preview"><h3>{preview.title}</h3><p>{preview.start} — {preview.end} · {preview.units.join(' / ')}</p>
      <dl>{Object.entries(preview.kpis).map(([k,v])=><div key={k}><dt>{metrics[k as keyof typeof metrics]}</dt><dd>{v??'غير متاح'}</dd></div>)}</dl>
      {preview.tables.map(t=><details key={t.key}><summary>{t.title} · {t.rows.length}</summary>{t.rows.length?<table><thead><tr>{t.headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{t.rows.slice(0,6).map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v??'غير متاح'}</td>)}</tr>)}</tbody></table>:<p>لا توجد نتائج متاحة لهذا القسم.</p>}</details>)}
      <small>{preview.source_note}</small></section>}
    <section><h3>مركز التنزيل وسجل الإنشاء</h3>{history.error&&<Failure retry={history.retry}>{history.error}</Failure>}
      {!history.loading&&!history.error&&!history.data?.length&&<p>لا توجد ملفات محفوظة ضمن صلاحياتك.</p>}
      {history.data?.map(j=><div key={j.id} className="studio-job"><span>{j.title} · {j.format.toUpperCase()} · {states[j.state]}</span>
        {j.state==='completed'&&<a href={'/v1/studio/jobs/'+j.id+'/download'} download>تنزيل الملف</a>}
        {j.state==='queued'&&<button disabled={busy} onClick={()=>void act(()=>generate(j.id))}>بدء الإنشاء</button>}
        {['queued','generating'].includes(j.state)&&<button onClick={()=>void act(async()=>{await request('/v1/studio/jobs/'+j.id+'/cancel',{method:'POST'})})}>إلغاء المهمة</button>}</div>)}</section>
  </div>
}
