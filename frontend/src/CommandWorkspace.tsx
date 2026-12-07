import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { request } from './api'
import type { CommandCatalog, CommandContext, CommandData, Measure } from './commandContext'
import { commandQuery, emptyContext } from './commandContext'
import { useLocale } from './i18n'
import { Failure, Status } from './ui'
import { useResource } from './useResource'
import { Sparkline } from './KpiSparkline'
import { OccupancyTrend } from './ReportCharts'

const VisualAnalytics = lazy(() => import('./VisualAnalytics').then(m=>({default:m.VisualAnalytics})))
const PerformanceAnalytics = lazy(() => import('./PerformanceAnalytics').then(m=>({default:m.PerformanceAnalytics})))
const Geography = lazy(() => import('./Geography').then(m=>({default:m.Geography})))
export type CommandPage='command'|'capacity'|'coverage'|'directory'|'profile'|'map'|'brief'
const catalogLoader=(signal:AbortSignal)=>request<CommandCatalog>('/v1/command/catalog',{signal})

function EvidencePanel({lines,source,onClose}:{lines:string;source:string;onClose:()=>void}){
 const { t } = useLocale()
 const dialog=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const el=dialog.current;el?.showModal();return ()=>el?.close()},[])
 return <dialog ref={dialog} className="evidence-drawer" aria-label={t('دليل النطاق','Scope evidence')} onCancel={onClose}>
 <header><h2>{t('دليل النطاق','Scope evidence')}</h2><button onClick={onClose}>{t('إغلاق الدليل','Close evidence')}</button></header>
 <p className="data-note">{t('مصدر البيانات · مجموعة توضيحية لأغراض العرض','Data source · Synthetic demonstration dataset')}</p>
 <p data-testid="command-lines">{t('سطور المصدر','Source lines')} · <bdi>{lines}</bdi></p><p className="cmd-hash"><bdi>{source}</bdi></p></dialog>
}
interface Props {page:CommandPage; context:CommandContext; update:(c:CommandContext)=>void; go:(p:CommandPage)=>void; ask:(c:CommandContext)=>void; report:(id:string,version:number)=>void}
function useCommandView(query:string, enabled:boolean){
 const load=useCallback((signal:AbortSignal)=>request<CommandData>('/v1/command/view?'+query,{signal}),[query])
 return useResource(enabled?load:null)
}
export function CommandWorkspace({page,context,update,go,ask,report}:Props){
 const { locale, t, num, pct, val, dt } = useLocale()
 const labels: Record<CommandPage, string> = {
  capacity: t('تحليل السعة','Capacity analysis'),
  coverage: t('جودة التغطية','Coverage quality'),
  command: t('مركز القيادة','Command center'),
  directory: t('دليل المنشآت','Facility directory'),
  profile: t('ملف المنشأة','Facility profile'),
  map: t('الذكاء الجغرافي','Geographic intelligence'),
  brief: t('الموجز التنفيذي','Executive briefing'),
 }
 const sep = locale === 'ar' ? '، ' : ', '
 const rows = (m: Measure) => m.source_lines.length ? m.source_lines.join(sep) : t('لا تتوفر سطور لهذا النطاق','No source lines for this scope')
 const catalog=useResource(catalogLoader)
 const [filtersOpen,setFiltersOpen]=useState(false)
 const [picked,setPicked]=useState('')
 const [receipt,setReceipt]=useState('')
 const [proof,setProof]=useState<string>()
 const sources=[
  ...(catalog.data?.reports??[]).map(r=>({key:'report:'+r.report_id+':'+r.version,label:t('تقرير معتمد','Approved report')+' · '+r.report_id.slice(0,8)+' / '+r.version,start:r.start,end:r.end})),
  ...(catalog.data?.runs??[]).map(r=>({key:'run:'+r.id,label:t('مجموعة محفوظة','Saved run')+' · '+r.id.slice(0,8),start:r.start,end:r.end})),
 ]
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
 const facilityTitle=(f: {name_ar:string; name_en:string}|undefined, fallback:string)=>f ? (locale==='ar'?f.name_ar:f.name_en) : fallback
 const list=catalog.data?.facilities??[]
 const scope=data?.facilities??[]
 const sourceLabel=source?.label??''
 const summary=data&&[
  sourceLabel,
  (ctx.start||source?.start)+' — '+(ctx.end||source?.end),
  ctx.facility||t('المنشآت ضمن النطاق','Facilities in scope'),
  t('أيام المنشآت الصالحة / المتوقعة','Valid / expected unit-days')+' · '+val(data.metrics?.valid_unit_days)+' / '+val(data.metrics?.expected_unit_days),
  t('الإشغال المرجّح','Weighted occupancy')+' '+pct(data.metrics?.period.occupancy_pct??null),
  t('اكتمال البيانات','Data completeness')+' '+pct(data.metrics?.completeness_pct??null),
  t('الأعلى بين المنشآت مكتملة التغطية','Highest among complete facilities')+' '+(data.briefing.highest.join(sep)||t('غير متاح','Unavailable')),
  t('الأدنى بين المنشآت مكتملة التغطية','Lowest among complete facilities')+' '+(data.briefing.lowest.join(sep)||t('غير متاح','Unavailable')),
  t('ملاحظات الجودة','Quality issues')+' '+(data.issues_available?num(data.issues.length):t('غير متاح لهذا النطاق','Unavailable for this scope'))+' · '+t('تنبيهات','Alerts')+' '+num(data.alerts.length),
  data.briefing.previous
    ? t('التغير في الإشغال بالنقاط المئوية','Occupancy change (pp)')+' '+data.briefing.previous.points+' · '+data.briefing.previous.start+' — '+data.briefing.previous.end
    : t('لا توجد فترة سابقة مكتملة وقابلة للمقارنة.','No prior complete comparable period.'),
  locale==='ar'?data.briefing.follow_up:'Review coverage and evidence before taking administrative action.',
  locale==='ar'?data.briefing.limitation:'Informational briefing from synthetic demonstration data within the selected period.',
  t('مصدر البيانات: مجموعة توضيحية لأغراض العرض.','Data source: Synthetic demonstration dataset.'),
  data.source.sha256??data.source.id,
 ].join('\n')
 const inspect=()=>setProof(data?rows(data):undefined)
 const prevDelta = data?.briefing.previous?.points
 return <section className="cmd-space">
 <nav className="cmd-tabs" aria-label={t('مسارات مركز القيادة','Command center views')}>{(['command','capacity','directory','coverage','map','brief'] as const).map(p=><button key={p} onClick={()=>{update(ctx);go(p)}} aria-current={page===p?'page':undefined}>{labels[p]}</button>)}</nav>
 {catalog.loading&&<Status>{t('جارٍ تحميل النطاق…','Loading authorized scope…')}</Status>}{catalog.error&&<Failure retry={catalog.retry}>{catalog.error}</Failure>}
 {catalog.data&&<button className="cmd-filter-toggle" aria-controls="command-filters" aria-expanded={filtersOpen} onClick={()=>setFiltersOpen(v=>!v)}>{t('مرشحات التحليل','Analysis filters')}</button>}
 {catalog.data&&<section id="command-filters" data-expanded={filtersOpen} className="cmd-filter panel"><label className="field">{t('مصدر التحليل','Analysis source')}<select data-testid="command-source" value={ctx.source} onChange={e=>change({...emptyContext,source:e.target.value})}>{sources.map(s=><option key={s.key} value={s.key}>{s.label}</option>)}</select></label>
 <label className="field">{t('المنشأة','Facility')}<select data-testid="command-facility" value={ctx.facility} onChange={e=>change({...ctx,facility:e.target.value})}><option value="">{t('كل المنشآت المصرح بها','All authorized facilities')}</option>{list.map(f=><option key={f.id} value={f.id}>{facilityTitle(f,f.id)} · {f.id}</option>)}</select></label>
 {(['start','end'] as const).map(k=><label key={k} className="field">{k==='start'?t('من تاريخ','From date'):t('إلى تاريخ','To date')}<input type="date" data-testid={'command-'+k} value={ctx[k]||source?.[k]||''} min={k==='end'?(ctx.start||source?.start):source?.start} max={k==='start'?(ctx.end||source?.end):source?.end} onChange={e=>change({...ctx,[k]:e.target.value})}/></label>)}
 <button className="text-button" onClick={()=>{change({...emptyContext,source:ctx.source});if(page==='profile')go('directory')}}>{t('إعادة ضبط','Reset')}</button></section>}
 {catalog.data&&!source&&<Status>{t('لا يوجد مصدر مصرح به لهذا السياق.','No authorized source is available for this context.')}</Status>}
 {result.loading&&<Status>{t('جارٍ تحميل المؤشرات…','Loading indicators…')}</Status>}{result.error&&<Failure retry={result.retry}>{result.error}</Failure>}
 {data&&<>
 <div className="cmd-context"><span>{sourceLabel}</span><span>{t('حفظ المجموعة','Dataset saved')} · {dt(data.source.run_created_at)}</span><bdi>{ctx.start||source?.start} — {ctx.end||source?.end}</bdi><span>{facilityTitle(facility,t('المنشآت ضمن النطاق','Facilities in scope'))}</span></div>
 {(page==='command'||page==='profile')&&<>
 {page==='profile'&&<header className="cmd-identity"><h2>{facilityTitle(facility,t('اختر منشأة من الدليل','Select a facility from the directory'))}</h2>{facility&&<p><bdi>{facility.id}</bdi> · {facility.governorate??facility.region??t('غير متاح','Unavailable')} · {facility.source} · {t('إصدار','v')}{facility.version}</p>}<button className="text-button" onClick={()=>go('directory')}>{t('العودة إلى الدليل','Back to directory')}</button></header>}
 <div className="cmd-kpis">{[
  [t('الإشغال المرجّح','Weighted occupancy'),pct(data.metrics?.period.occupancy_pct??null),true],
  [t('اكتمال البيانات','Data completeness'),pct(data.metrics?.completeness_pct??null),false],
  [t('أيام الأسرة المشغولة','Occupied bed-days'),val(data.metrics?.period.occupied_bed_days),false],
  [t('أيام الأسرة المتاحة','Available bed-days'),val(data.metrics?.period.bed_days),false],
 ].map(([k,v,isOcc])=><button key={String(k)} onClick={inspect}><span>{k}</span><strong>{v}</strong>{isOcc&&prevDelta!==undefined&&<small className="cmd-delta">{prevDelta>0?'+':''}{num(prevDelta)} pp</small>}{isOcc&&<Sparkline values={data.trend.map(item=>item.metrics?.period.occupancy_pct??null)}/>}</button>)}</div>
 <OccupancyTrend points={data.trend.map(item=>({day:item.day,rate:item.metrics?.period.occupancy_pct??null}))} onInspect={day=>setProof(rows(data.trend.find(item=>item.day===day)!))}/>
 </>}
 {page==='command'&&data.performance&&<Suspense fallback={<Status>{t('جارٍ تحميل تحليلات الأداء…','Loading performance analytics…')}</Status>}>
  <PerformanceAnalytics data={data} facilities={list} onOpenFacility={open} onFilterDay={day=>change({...ctx,start:day,end:day})}
    onInspectLines={lines=>setProof(lines.length?lines.join(sep):t('لا تتوفر سطور لهذا النطاق','No source lines for this scope'))}/>
 </Suspense>}
 {(page==='capacity'||page==='directory'||page==='coverage'||page==='profile')&&<Suspense fallback={<Status>{t('جارٍ تحميل التحليلات…','Loading analytics…')}</Status>}>
 <VisualAnalytics key={query} data={data} lens={page==='capacity'?'capacity':page==='coverage'?'quality':'performance'} sourceLabel={sourceLabel}
   period={(ctx.start||source?.start)+' — '+(ctx.end||source?.end)} scopeLabel={facilityTitle(facility,t('المنشآت ضمن النطاق','Facilities in scope'))}
   filter={day=>change({...ctx,start:day,end:day})} open={open} inspect={lines=>setProof(lines.length?lines.join(sep):t('لا تتوفر سطور لهذا النطاق','No source lines for this scope'))}/>
 </Suspense>}
 {(page==='directory'||page==='command')&&<section className="panel detail-panel"><h2>{t('مقارنة المنشآت في الفترة المحددة','Facility Comparison in Selected Period')}</h2><div className="cmd-directory">{scope.map(f=><button key={f.id} aria-label={t('ملف ','Profile ')+f.id} onClick={()=>open(f.id)}><strong>{facilityTitle(list.find(x=>x.id===f.id),f.id)}</strong><bdi>{f.id}</bdi><span>{pct(f.metrics?.period.occupancy_pct??null)}</span></button>)}</div></section>}
 {page==='profile'&&ctx.facility&&<section className="panel detail-panel"><label className="field">{t('مقارنة للفترة نفسها','Compare for same period')}<select value={comparison===ctx.facility?'':comparison} onChange={e=>setComparison(e.target.value)}><option value="">{t('اختر منشأة للمقارنة','Choose a facility to compare')}</option>{list.filter(f=>f.id!==ctx.facility).map(f=><option key={f.id} value={f.id}>{facilityTitle(f,f.id)}</option>)}</select></label>
 {other.loading&&<Status>{t('جارٍ المقارنة…','Comparing…')}</Status>}{other.error&&<Failure>{other.error}</Failure>}{other.data&&<p>{comparison} · {pct(other.data.metrics?.period.occupancy_pct??null)} <button onClick={()=>setProof(rows(other.data!))}>{t('دليل المقارنة','Comparison evidence')}</button></p>}</section>}
 {page==='map'&&<Suspense fallback={<Status>{t('جارٍ تحميل الخريطة…','Loading map…')}</Status>}><Geography facilities={list.filter(f=>scope.some(s=>s.id===f.id)).map(f=>({...f,occupancy:scope.find(s=>s.id===f.id)?.metrics?.period.occupancy_pct??null}))} selected={picked||ctx.facility} onSelect={setPicked} onOpen={open}/></Suspense>}
 {page==='brief'&&<article className="panel detail-panel cmd-brief"><h2>{t('موجز الفترة · للاطلاع الإداري','Period Briefing · Administrative Review')}</h2><p className="cmd-summary">{summary}</p><div className="actions"><button onClick={inspect}>{t('أدلة الموجز','Briefing evidence')}</button>{data.briefing.previous&&<button onClick={()=>setProof(data.briefing.previous!.source_lines.join(sep))}>{t('أدلة فترة المقارنة','Comparison evidence')}</button>}<button onClick={async()=>{try{await navigator.clipboard.writeText(summary||'');setReceipt(t('تم النسخ','Copied'))}catch{setReceipt(t('تعذر النسخ','Copy failed'))}}}>{t('نسخ الموجز','Copy briefing')}</button><button onClick={()=>window.print()}>{t('طباعة الموجز','Print briefing')}</button></div><span role="status">{receipt}</span></article>}
 {(page==='command'||page==='profile')&&<section className="panel detail-panel"><h2>{t('الجودة والتنبيهات','Quality & Alerts')}</h2><p>{t('أيام مفقودة أو غير صالحة','Missing or invalid unit-days')} · {num(data.gaps.length)}</p>{!data.issues_available&&<p>{t('لا تتوفر ملاحظات الجودة على مستوى هذا النطاق.','Quality issue lines are unavailable for this sub-scope.')}</p>}{data.issues.map((i,index)=><button className="text-button" key={index} onClick={()=>setProof(String(i.line))}>{i.code} · {num(i.line)}</button>)}<p>{data.alerts.map(a=>a.code).join(sep)||t('لا توجد تنبيهات مسجلة في النطاق','No alerts recorded in scope')}</p></section>}
 <div className="cmd-tools">{ctx.source.startsWith('report:')&&(ctx.facility||ctx.start&&ctx.start!==source?.start||ctx.end&&ctx.end!==source?.end)?<span>{t('استفسارات المساعد عن التقرير تتطلب النطاق الكامل للإصدار.','Copilot report inquiries require the full report version scope.')}</span>:<button onClick={()=>ask(ctx)}>{t('اسأل المساعد عن هذا النطاق','Ask Copilot about this scope')}</button>}{ctx.source.startsWith('report:')&&<button onClick={()=>report(ctx.source.split(':')[1],Number(ctx.source.split(':')[2]))}>{t('فتح نسخة التقرير','Open report version')}</button>}<button onClick={inspect}>{t('فحص الدليل','Inspect evidence')}</button></div>
 {proof!==undefined&&<EvidencePanel lines={proof} source={data.source.sha256??data.source.id} onClose={()=>setProof(undefined)}/>}
 </>}</section>
}
