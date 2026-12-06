export function capacitySegments(available:number|null, occupied:number|null) {
  if (available === null || occupied === null || occupied < 0 || available < occupied) return null
  const rate = available > 0 ? Math.round(10000 * occupied / available) / 100 : null
  return {occupied, free:available - occupied, rate}
}

export function scenarioRate(available:number|null, occupied:number|null, change:number) {
  if (!Number.isSafeInteger(change) || available === null) return null
  return capacitySegments(available + change, occupied)?.rate ?? null
}

export function trendSegments(values:(number|null)[]) {
  const segments: [number,number][][] = []
  values.forEach((v,i) => {
    if (v === null) return
    if (i === 0 || values[i-1] === null) segments.push([])
    segments[segments.length-1].push([i,v])
  })
  return segments
}
