import { useState } from 'react'
import { trendSegments } from './visualMetrics'
import type { Group } from './governanceApi'
import { useLocale } from './i18n'

interface Point { day: string; rate: number | null }

export function OccupancyTrend({ points, onInspect }: { points: Point[]; onInspect?: (day: string) => void }) {
  const { t, num, pct } = useLocale()
  const [active, setActive] = useState<string>()
  const shown = points.slice(-14)
  const selected = shown.find(point => point.day === active) ?? shown.at(-1)
  const x = (i: number) => shown.length > 1 ? 4 + 92 * i / (shown.length - 1) : 50
  let move = true
  const path: string[] = []
  shown.forEach(({ rate }, i) => {
    if (rate === null) { move = true; return }
    path.push((move ? 'M' : 'L') + x(i) + ',' + (100 - rate))
    move = false
  })
  return <figure className="trend-panel panel detail-panel">
    <figcaption>
      <h2>{t('اتجاه الإشغال اليومي', 'Daily Occupancy Trend')}</h2>
      <span className="muted">
        {t(`نسبة الإشغال المرجّح · آخر ${num(shown.length)} أيام من اللقطة`, `Weighted occupancy % · Latest ${num(shown.length)} days in snapshot`)}
      </span>
    </figcaption>
    {selected ? <>
      <div className="plot-scroll"><div className="plot" dir="ltr" style={{ minWidth: shown.length * 29 + 36 }}>
        <div className="plot-scale" aria-hidden="true">{[100, 75, 50, 25, 0].map(tick => <span key={tick}>{tick}%</span>)}</div>
        <div className="plot-area">
          <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
            {[0, 25, 50, 75, 100].map(y => <line key={y} x1="0" x2="100" y1={y} y2={y} vectorEffect="non-scaling-stroke"/>)}
            {trendSegments(shown.map(item => item.rate)).map(segment => {
              const polygon = segment.map(([i, v]) => x(i) + ',' + (100 - v)).join(' ')
              return <polygon key={segment[0][0]} points={x(segment[0][0]) + ',100 ' + polygon + ' ' + x(segment[segment.length - 1][0]) + ',100'} fill="#f5efe2" stroke="none"/>
            })}
            <path d={path.join(' ')} fill="none" vectorEffect="non-scaling-stroke"/>
          </svg>
          {shown.map(({ day, rate }, index) => <button type="button" className="point" key={day}
            style={{ left: x(index) + '%', top: (100 - (rate ?? 0)) + '%' }} data-missing={rate === null}
            onFocus={() => setActive(day)} onPointerEnter={() => setActive(day)} onClick={() => { setActive(day); onInspect?.(day) }}
            aria-label={day + ' · ' + pct(rate)} aria-pressed={day === selected.day} title={day + ' · ' + pct(rate)}/>)}
        </div>
        <div className="plot-dates"><bdi>{shown[0].day}</bdi>{shown.length > 1 && <bdi>{shown.at(-1)?.day}</bdi>}</div>
      </div></div>
      <div className="plot-readout" role="status"><span className="legend-stroke"/>{t('الإشغال', 'Occupancy')} <bdi>{pct(selected.rate)}</bdi><bdi>{selected.day}</bdi></div>
    </> : <p className="muted">{t('لا تتوفر أيام لعرض الاتجاه.', 'No daily points available for trend display.')}</p>}
  </figure>
}

export function FacilityComparison({ groups }: { groups: Group[] }) {
  const { t, pct } = useLocale()
  return <section className="panel detail-panel comparison">
    <h2>{t('الإشغال حسب المنشأة', 'Occupancy by Facility')}</h2>
    <p className="muted">{t('حصة الأيام المشغولة من أيام الأسرة المتاحة', 'Share of occupied bed-days out of available bed-days')}</p>
    <ul>{groups.map(({ key, metrics }) => <li key={key}><div><bdi>{key}</bdi><strong>{pct(metrics.period.occupancy_pct)}</strong></div>
      <div className="bar-track" aria-hidden="true">{metrics.period.occupancy_pct !== null &&
        <i style={{ width: metrics.period.occupancy_pct + '%' }}/>}</div></li>)}</ul>
    {!groups.length && <p className="muted">{t('لا تتوفر منشآت ضمن اللقطة.', 'No facilities available in snapshot.')}</p>}
  </section>
}
