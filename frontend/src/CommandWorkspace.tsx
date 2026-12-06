import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { request } from './api'
import type { CommandCatalog, CommandContext, CommandData, Measure } from './commandContext'
import { commandQuery, emptyContext } from './commandContext'
import { Failure, Status, dateTime, pct, n } from './ui'
import { useResource } from './useResource'
import { Sparkline } from './KpiSparkline'
import { OccupancyTrend } from './ReportCharts'

const VisualAnalytics = lazy(() => import('./VisualAnalytics').then(m=>({default:m.VisualAnalytics})))
const Geography = lazy(() => import('./Geography').then(m=>({default:m.Geography})))
export type CommandPage='command'|'capacity'|'coverage'|'directory'|'profile'|'map'|'brief'
const catalogLoader=(signal:AbortSignal)=>request<CommandCatalog>('/v1/command/catalog',{signal})
const labels={capacity:'تحليل السعة',coverage:'جودة التغطية',command:'مركز القيادة',directory:'دليل المنشآت',profile:'ملف المنشأة',map:'الذكاء الجغرافي',brief:'الموجز التنفيذي'}
const value=(v:number|null|undefined)=>v==null?'غير متاح':n(v)
function rows(m:Measure){return m.source_lines.length?m.source_lines.join('، '):'لا تتوفر سطور لهذا النطاق'}
function EvidencePanel({lines,source,onClose}:{lines:string;source:string;onClose:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const el=dialog.current;el?.showModal();return ()=>el?.close()},[])
 return <dialog ref={dialog} className="evidence-drawer" aria-label="دليل النطاق" onCancel={onClose}>
 <header><h2>دليل النطاق</h2><button onClick={onClose}>إغلاق الدليل</button></header>
 <p className="data-note">مصدر البيانات · مجموعة توضيحية لأغراض العرض</p>
 <p data-testid="command-lines">سطور المصدر · <bdi>{lines}</bdi></p><p className="cmd-hash"><bdi>{source}</bdi></p></dialog>
}
interface Props {page:CommandPage; context:CommandContext; update:(c:CommandContext)=>void; go:(p:CommandPage)=>void; ask:(c:CommandContext)=>void; report:(id:string,version:number)=>void}
function useCommandView(query:string, enabled:boolean){
 const load=useCallback((signal:AbortSignal)=>request<CommandData>('/v1/command/view?'+query,{signal}),[query])
 return useResource(enabled?load:null)
}
export function CommandWorkspace({page,context,update,go,ask,report}:Props){
 const catalog=useResource(catalogLoader)
 const [filtersOpen,setFiltersOpen]=useState(false)
 const [picked,setPicked]=useState('')
 const [receipt,setReceipt]=useState('')
 const [proof,setProof]=useState<string>()
 const sources=[...(catalog.data?.reports??[]).map(r=>({key:'report:'+r.report_id+':'+r.version,label:'تقرير معتمد · '+r.report_id.slice(0,8)+' / '+r.version,start:r.start,end:r.end})),...(catalog.data?.runs??[]).map(r=>({key:'run:'+r.id,label:'مجموعة محفوظة · '+r.id.slice(0,8),start:r.start,end:r.end}))]
 const source=sources.find(s=>s.key===context.source)??(!context.source?sources[0]:undefined)
 const ctx={...context,source:source?.key??''}
 const query=commandQuery(ctx).toString()
 const result=useCommandView(query,Boolean(source))
 const [comparison,setComparison]=useState('')
 const other=useCommandView(commandQuery({...ctx,facility:comparison}).toString(),page==='profile'&&Boolean(source&&ctx.facility&&comparison&&comparison!==ctx.facility))
 const data=result.data
 function change(c:CommandContext){setProof(undefined);setReceipt('');update(c)}
 function open(id:string){change({...ctx,facility:id});go('profile')}
 const facility=catalog.data?.facilities.find(f=>f.id===ctx.facility)
 const list=catalog.data?.facilities??[]
 const scope=data?.facilities??[]
 const sourceLabel=source?.label??''
 const summary=data&&[sourceLabel,(ctx.start||source?.start)+' — '+(ctx.end||source?.end),ctx.facility||'المنشآت ضمن النطاق','أيام المنشآت الصالحة / المتوقعة · '+value(data.metrics?.valid_unit_days)+' / '+value(data.metrics?.expected_unit_days),'الإشغال المرجّح '+pct(data.metrics?.period.occupancy_pct??null),'اكتمال البيانات '+pct(data.metrics?.completeness_pct??null),'الأعلى بين المنشآت مكتملة التغطية '+(data.briefing.highest.join('، ')||'غير متاح'),'الأدنى بين المنشآت مكتملة التغطية '+(data.briefing.lowest.join('، ')||'غير متاح'),'ملاحظات الجودة '+(data.issues_available?n(data.issues.length):'غير متاح لهذا النطاق')+' · تنبيهات '+n(data.alerts.length),data.briefing.previous?'التغير في الإشغال بالنقاط المئوية '+data.briefing.previous.points+' · '+data.briefing.previous.start+' — '+data.briefing.previous.end:'لا توجد فترة سابقة مكتملة وقابلة للمقارنة.',data.briefing.follow_up,data.briefing.limitation,'مصدر البيانات: مجموعة توضيحية لأغراض العرض.',data.source.sha256??data.source.id].join('\n')
 const inspect=()=>setProof(data?rows(data):undefined)
 return <section className="cmd-space">
 <nav className="cmd-tabs" aria-label="مسارات مركز القيادة">{(['command','capacity','directory','coverage','map','brief'] as const).map(p=><button key={p} onClick={()=>{update(ctx);go(p)}} aria-current={page===p?'page':undefined}>{labels[p]}</button>)}</nav>
 {catalog.loading&&<Status>جارٍ تحميل النطاق…</Status>}{catalog.error&&<Failure retry={catalog.retry}>{catalog.error}</Failure>}
 {catalog.data&&<button className="cmd-filter-toggle" aria-controls="command-filters" aria-expanded={filtersOpen} onClick={()=>setFiltersOpen(v=>!v)}>مرشحات التحليل</button>}
 {catalog.data&&<section id="command-filters" data-expanded={filtersOpen} className="cmd-filter panel"><label className="field">مصدر التحليل<select data-testid="command-source" value={ctx.source} onChange={e=>change({...emptyContext,source:e.target.value})}>{sources.map(s=><option key={s.key} value={s.key}>{s.label}</option>)}</select></label>
 <label className="field">المنشأة<select data-testid="command-facility" value={ctx.facility} onChange={e=>change({...ctx,facility:e.target.value})}><option value="">كل المنشآت المصرح بها</option>{list.map(f=><option key={f.id} value={f.id}>{f.name_ar} · {f.id}</option>)}</select></label>
 {(['start','end'] as const).map(k=><label key={k} className="field">{k==='start'?'من تاريخ':'إلى تاريخ'}<input type="date" data-testid={'command-'+k} value={ctx[k]||source?.[k]||''} min={k==='end'?(ctx.start||source?.start):source?.start} max={k==='start'?(ctx.end||source?.end):source?.end} onChange={e=>change({...ctx,[k]:e.target.value})}/></label>)}
 <button className="text-button" onClick={()=>{change({...emptyContext,source:ctx.source});if(page==='profile')go('directory')}}>إعادة ضبط</button></section>}
 {catalog.data&&!source&&<Status>لا يوجد مصدر مصرح به لهذا السياق.</Status>}
 {result.loading&&<Status>جارٍ تحميل المؤشرات…</Status>}{result.error&&<Failure retry={result.retry}>{result.error}</Failure>}
 {data&&<>
 <div className="cmd-context"><span>{sourceLabel}</span><span>حفظ المجموعة · {dateTime(data.source.run_created_at)}</span><bdi>{ctx.start||source?.start} — {ctx.end||source?.end}</bdi><span>{facility?.name_ar||'المنشآت ضمن النطاق'}</span></div>
 {(page==='command'||page==='profile')&&<>
 {page==='profile'&&<header className="cmd-identity"><h2>{facility?.name_ar??'اختر منشأة من الدليل'}</h2>{facility&&<p><bdi>{facility.id}</bdi> · {facility.governorate??facility.region??'غير متاح'} · {facility.source} · إصدار {facility.version}</p>}<button className="text-button" onClick={()=>go('directory')}>العودة إلى الدليل</button></header>}
 <div className="cmd-kpis">{[['الإشغال المرجّح',pct(data.metrics?.period.occupancy_pct??null)],['اكتمال البيانات',pct(data.metrics?.completeness_pct??null)],['أيام الأسرة المشغولة',value(data.metrics?.period.occupied_bed_days)],['أيام الأسرة المتاحة',value(data.metrics?.period.bed_days)]].map(([k,v])=><button key={k} onClick={inspect}><span>{k}</span><strong>{v}</strong>{k==='الإشغال المرجّح'&&<Sparkline values={data.trend.map(t=>t.metrics?.period.occupancy_pct??null)}/>}</button>)}</div>
 <OccupancyTrend points={data.trend.map(t=>({day:t.day,rate:t.metrics?.period.occupancy_pct??null}))} onInspect={day=>setProof(rows(data.trend.find(t=>t.day===day)!))}/>
 </>}
 {(page==='capacity'||page==='directory'||page==='coverage'||page==='profile')&&<Suspense fallback={<Status>جارٍ تحميل التحليلات…</Status>}>
 <VisualAnalytics key={query} data={data} lens={page==='capacity'?'capacity':page==='coverage'?'quality':'performance'} sourceLabel={sourceLabel}
   period={(ctx.start||source?.start)+' — '+(ctx.end||source?.end)} scopeLabel={facility?.name_ar||'المنشآت ضمن النطاق'}
   filter={day=>change({...ctx,start:day,end:day})} open={open} inspect={lines=>setProof(lines.length?lines.join('، '):'لا تتوفر سطور لهذا النطاق')}/>
 </Suspense>}
 {(page==='directory'||page==='command')&&<section className="panel detail-panel"><h2>مقارنة المنشآت في الفترة المحددة</h2><div className="cmd-directory">{scope.map(f=><button key={f.id} aria-label={'ملف '+f.id} onClick={()=>open(f.id)}><strong>{list.find(x=>x.id===f.id)?.name_ar??f.id}</strong><bdi>{f.id}</bdi><span>{pct(f.metrics?.period.occupancy_pct??null)}</span></button>)}</div></section>}
 {page==='profile'&&ctx.facility&&<section className="panel detail-panel"><label className="field">مقارنة للفترة نفسها<select value={comparison===ctx.facility?'':comparison} onChange={e=>setComparison(e.target.value)}><option value="">اختر منشأة للمقارنة</option>{list.filter(f=>f.id!==ctx.facility).map(f=><option key={f.id} value={f.id}>{f.name_ar}</option>)}</select></label>
 {other.loading&&<Status>جارٍ المقارنة…</Status>}{other.error&&<Failure>{other.error}</Failure>}{other.data&&<p>{comparison} · {pct(other.data.metrics?.period.occupancy_pct??null)} <button onClick={()=>setProof(rows(other.data!))}>دليل المقارنة</button></p>}</section>}
 {page==='map'&&<Suspense fallback={<Status>جارٍ تحميل الخريطة…</Status>}><Geography facilities={list.filter(f=>scope.some(s=>s.id===f.id)).map(f=>({...f,occupancy:scope.find(s=>s.id===f.id)?.metrics?.period.occupancy_pct??null}))} selected={picked||ctx.facility} onSelect={setPicked} onOpen={open}/></Suspense>}
 {page==='brief'&&<article className="panel detail-panel cmd-brief"><h2>موجز الفترة · للاطلاع الإداري</h2><p className="cmd-summary">{summary}</p><div className="actions"><button onClick={inspect}>أدلة الموجز</button>{data.briefing.previous&&<button onClick={()=>setProof(data.briefing.previous!.source_lines.join("، "))}>أدلة فترة المقارنة</button>}<button onClick={async()=>{try{await navigator.clipboard.writeText(summary||'');setReceipt('تم النسخ')}catch{setReceipt('تعذر النسخ')}}}>نسخ الموجز</button><button onClick={()=>window.print()}>طباعة الموجز</button></div><span role="status">{receipt}</span></article>}
 {(page==='command'||page==='profile')&&<section className="panel detail-panel"><h2>الجودة والتنبيهات</h2><p>أيام مفقودة أو غير صالحة · {n(data.gaps.length)}</p>{!data.issues_available&&<p>لا تتوفر ملاحظات الجودة على مستوى هذا النطاق.</p>}{data.issues.map((i,index)=><button className="text-button" key={index} onClick={()=>setProof(String(i.line))}>{i.code} · {n(i.line)}</button>)}<p>{data.alerts.map(a=>a.code).join('، ')||'لا توجد تنبيهات مسجلة في النطاق'}</p></section>}
 <div className="cmd-tools">{ctx.source.startsWith('report:')&&(ctx.facility||ctx.start&&ctx.start!==source?.start||ctx.end&&ctx.end!==source?.end)?<span>استفسارات المساعد عن التقرير تتطلب النطاق الكامل للإصدار.</span>:<button onClick={()=>ask(ctx)}>اسأل المساعد عن هذا النطاق</button>}{ctx.source.startsWith('report:')&&<button onClick={()=>report(ctx.source.split(':')[1],Number(ctx.source.split(':')[2]))}>فتح نسخة التقرير</button>}<button onClick={inspect}>فحص الدليل</button></div>
 {proof!==undefined&&<EvidencePanel lines={proof} source={data.source.sha256??data.source.id} onClose={()=>setProof(undefined)}/>}
 </>}</section>
}
