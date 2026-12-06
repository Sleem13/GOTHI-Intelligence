import { describe, expect, it } from 'vitest'
import { capacitySegments, scenarioRate, trendSegments } from './visualMetrics'

describe('visual evidence transformations', () => {
  it('keeps missing and zero capacity distinct', () => {
    expect(capacitySegments(null, null)).toBeNull()
    expect(capacitySegments(0, 0)).toEqual({ occupied:0, free:0, rate:null })
    expect(capacitySegments(480, 343)).toEqual({ occupied:343, free:137, rate:71.46 })
  })
  it('breaks a sparkline at missing days', () => {
    expect(trendSegments([0,null,25,100])).toEqual([[[0,0]],[[2,25],[3,100]]])
  })
  it('keeps hypothetical capacity and occupied bed-days feasible', () => {
    expect(scenarioRate(100,80,25)).toBe(64)
    expect(scenarioRate(100,80,-25)).toBeNull()
    expect(scenarioRate(0,0,0)).toBeNull()
    expect(scenarioRate(null,0,20)).toBeNull()
  })
})
