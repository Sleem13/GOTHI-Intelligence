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
export interface FacilityScorecard {
  id: string
  rank: number | null
  occupancy_pct: number | null
  completeness_pct: number | null
  bed_days: number | null
  occupied_bed_days: number | null
  free_bed_days: number | null
  peak_day: string | null
  peak_occupancy_pct: number | null
  trough_day: string | null
  trough_occupancy_pct: number | null
  volatility_pp: number | null
  threshold_breach_days: number | null
  gap_days: number
  source_lines: number[]
}
export interface MatrixCell {
  day: string
  occupancy_pct: number | null
  occupied: number | null
  beds: number | null
  status: 'valid' | 'missing' | 'invalid' | 'zero_capacity'
  line: number | null
}
export interface WeekdayEntry {
  weekday: number
  label_ar: string
  label_en: string
  valid_unit_days: number
  bed_days: number | null
  occupied_bed_days: number | null
  occupancy_pct: number | null
}
export interface ExecutiveFinding {
  id: string
  severity: 'info' | 'warning'
  code: string
  title_ar: string
  title_en: string
  detail_ar: string
  detail_en: string
  metric_value: number | null
  threshold: number | null
  facility_id: string | null
  source_lines: number[]
}
export interface PerformanceBundle {
  occupancy_threshold: number | null
  change_threshold: number | null
  scorecards: FacilityScorecard[]
  matrix: { days: string[]; rows: { id: string; cells: MatrixCell[] }[] }
  weekday_profile: WeekdayEntry[]
  findings: ExecutiveFinding[]
}
export interface CommandData extends Measure {
  data_classification?: 'synthetic_demonstration'
  source:{kind:string;id:string;version:number|null;start:string;end:string;run_created_at:string;sha256:string|null}
  facilities:(Measure & {id:string})[]
  trend:(Measure & {day:string})[]
  issues_available:boolean; issues:Issue[]; gaps:Gap[]
  alerts:{code:string;unit:string|null;dates:string[]}[]
  performance?: PerformanceBundle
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
