import type { Gap, Issue, Run } from './api'

export interface CommandContext {source:string; facility:string; start:string; end:string}
export const emptyContext: CommandContext = {source:'', facility:'', start:'', end:''}
export interface Facility {id:string; name_ar:string; name_en:string; region:string|null; governorate:string|null; latitude:number|null; longitude:number|null; version:number; source:string}
export interface CommandCatalog {
  facilities:Facility[]
  runs:{id:string; start:string; end:string}[]
  reports:{report_id:string; version:number; start:string; end:string}[]
}
export interface Measure {metrics:Run['metrics']|null; source_lines:number[]}
export interface CommandData extends Measure {
  source:{kind:string;id:string;version:number|null;start:string;end:string;run_created_at:string;sha256:string|null}
  facilities:(Measure & {id:string})[]
  trend:(Measure & {day:string})[]
  issues_available:boolean; issues:Issue[]; gaps:Gap[]
  alerts:{code:string;unit:string|null;dates:string[]}[]
  briefing:{previous:{points:number;start:string;end:string;source_lines:number[]}|null;highest:string[];lowest:string[];follow_up:string;limitation:string}
}
export function commandQuery(ctx:CommandContext) {
  const [kind,id,version] = ctx.source.split(':')
  const params = new URLSearchParams()
  if(kind==='run') params.set('run_id',id)
  else if(kind==='report'){params.set('report_id',id);params.set('version',version)}
  if(ctx.facility) params.set('facility',ctx.facility)
  if(ctx.start) params.set('start',ctx.start)
  if(ctx.end) params.set('end',ctx.end)
  return params
}
