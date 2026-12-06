import {trendSegments} from './visualMetrics'

export function Sparkline({values}:{values:(number|null)[]}) {
  const x=(i:number)=>3+94*i/Math.max(1,values.length-1)
  const y=(v:number)=>26-v*.23
  return <svg className="va-spark" viewBox="0 0 100 30" aria-hidden="true">{trendSegments(values).map(segment=><g key={segment[0][0]}>
    <polyline points={segment.map(([i,v])=>x(i)+','+y(v)).join(' ')} />
    {segment.length===1&&<circle cx={x(segment[0][0])} cy={y(segment[0][1])} r="2"/>}
  </g>)}</svg>
}
