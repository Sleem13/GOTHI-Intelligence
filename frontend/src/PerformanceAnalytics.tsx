import { useId, useMemo, useState } from 'react'
import type { CommandData, Facility, PerformanceBundle } from './commandContext'
import { useLocale } from './i18n'
import { buildPolylineSegments, heatmapTone, sortScorecards } from './performanceMetrics'
import './performanceAnalytics.css'

const SERIES_COLORS = ['#087f83', '#d4b46c', '#2b5d8a', '#7c4d99']

interface Props {
  data: CommandData
  facilities: Facility[]
  onOpenFacility: (id: string) => void
  onFilterDay: (day: string) => void
  onInspectLines: (lines: number[]) => void
}

export function PerformanceAnalytics({ data, facilities, onOpenFacility, onFilterDay, onInspectLines }: Props) {
  const { locale, t, num, pct, val } = useLocale()
  const perf: PerformanceBundle | undefined = data.performance
  const [hiddenSeries, setHiddenSeries] = useState<string[]>([])
  const [activeDay, setActiveDay] = useState<string>()
  const [showTable, setShowTable] = useState(false)
  const [activeWeekday, setActiveWeekday] = useState<number>()
  const multiChartId = useId()
  const weekdayChartId = useId()

  const facilityName = (id: string) => {
    const match = facilities.find(f => f.id === id)
    if (!match) return id
    return locale === 'ar' ? match.name_ar : match.name_en
  }

  const orderedScorecards = useMemo(
    () => (perf ? sortScorecards(perf.scorecards) : []),
    [perf],
  )

  if (!perf) return null

  const days = perf.matrix.days.slice(-21)
  const offset = Math.max(0, perf.matrix.days.length - days.length)
  const selectedDay = days.find(d => d === activeDay) ?? days.at(-1)
  const selectedDayIndex = selectedDay ? days.indexOf(selectedDay) : -1
  const threshold = perf.occupancy_threshold

  const seriesList = [
    {
      id: 'portfolio',
      label: t('الإجمالي المرجّح', 'Weighted portfolio'),
      color: '#102737',
      dashed: false,
      values: data.trend.slice(offset, offset + days.length).map(item => item.metrics?.period.occupancy_pct ?? null),
    },
    ...perf.matrix.rows.map((row, idx) => ({
      id: row.id,
      label: `${facilityName(row.id)} (${row.id})`,
      color: SERIES_COLORS[idx % SERIES_COLORS.length],
      dashed: idx > 0,
      values: row.cells.slice(offset, offset + days.length).map(cell => cell.occupancy_pct),
    })),
  ]

  const toggleSeries = (id: string) => {
    setHiddenSeries(prev => (prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]))
  }

  const xPos = (i: number) => (days.length > 1 ? 36 + (540 * i) / (days.length - 1) : 306)
  const yPos = (rate: number) => 176 - (152 * rate) / 100

  const selectedDayTrend = selectedDay ? data.trend.find(item => item.day === selectedDay) : undefined
  const selectedDayCells = selectedDayIndex >= 0
    ? perf.matrix.rows.map(row => ({ id: row.id, cell: row.cells[offset + selectedDayIndex] }))
    : []

  const weekdayActive = perf.weekday_profile.find(w => w.weekday === activeWeekday)
    ?? perf.weekday_profile.find(w => w.occupancy_pct !== null)

  return (
    <div className="perf-shell" aria-label={t('تحليلات الأداء التنفيذي', 'Executive Performance Analytics')}>
      <div className="perf-banner">
        <span className="perf-badge">
          {t('تصنيف البيانات: مجموعة اصطناعية للعرض والتحقق', 'Data classification: Synthetic demonstration dataset')}
        </span>
        <span className="perf-policy-pill">
          {threshold !== null
            ? t(`حد الإشغال المضبوط بالسياسة: ${num(threshold)}٪`, `Configured policy threshold: ${num(threshold)}%`)
            : t('حد الإشغال: غير مضبوط في السياسة المحلية', 'Policy threshold: Not configured')}
        </span>
      </div>

      {/* Decision-Support Findings */}
      <section className="panel perf-card" aria-label={t('نتائج دعم اتخاذ القرار المرتبطة بالأدلة', 'Evidence-linked decision-support findings')}>
        <header className="perf-head">
          <div>
            <h2>{t('ملاحظات دعم اتخاذ القرار', 'Decision-Support Findings')}</h2>
            <p className="muted">{t('نتائج حتمية مستخرجة مباشرة من سجلات النطاق والسياسة المحلية النشطة', 'Deterministic insights derived directly from authorized records and active local policy')}</p>
          </div>
        </header>
        <div className="perf-findings">
          {perf.findings.map(item => (
            <article key={item.id} className={`perf-finding perf-finding-${item.severity}`}>
              <div className="perf-finding-top">
                <span className="perf-sev">{item.severity === 'warning' ? t('تنبيه', 'Attention') : t('مؤشر', 'Insight')}</span>
                {item.facility_id && (
                  <button type="button" className="text-button" onClick={() => onOpenFacility(item.facility_id!)}>
                    {facilityName(item.facility_id)}
                  </button>
                )}
              </div>
              <h3>{locale === 'ar' ? item.title_ar : item.title_en}</h3>
              <p>{locale === 'ar' ? item.detail_ar : item.detail_en}</p>
              {item.source_lines.length > 0 && (
                <button type="button" className="text-button" onClick={() => onInspectLines(item.source_lines)}>
                  {t(`فحص الأدلة (${num(item.source_lines.length)} سطر)`, `Inspect evidence (${num(item.source_lines.length)} rows)`)}
                </button>
              )}
            </article>
          ))}
        </div>
      </section>

      <div className="perf-grid">
        {/* Multi-series Occupancy Trend */}
        <section className="panel perf-card">
          <header className="perf-head">
            <div>
              <h2>{t('مقارنة الاتجاه اليومي للمنشآت', 'Multi-Facility Daily Occupancy Trend')}</h2>
              <p className="muted">
                {days.length > 0
                  ? t(`آخر ${num(days.length)} يوماً في النطاق المختار · اختر يوماً لفحص التفاصيل`, `Latest ${num(days.length)} days in scope · select any day to inspect values`)
                  : t('لا تتوفر ملاحظات يومية تفصيلية في هذا الإصدار القديم', 'Granular daily observations are unavailable in this legacy snapshot')}
              </p>
            </div>
            {days.length > 0 && (
              <button type="button" className="button secondary perf-toggle-btn" onClick={() => setShowTable(v => !v)} aria-pressed={showTable}>
                {showTable ? t('عرض المخطط', 'Show chart') : t('عرض جدول البيانات', 'Show data table')}
              </button>
            )}
          </header>

          {days.length > 0 && (
            <>
              <div className="perf-legend" role="group" aria-label={t('تصفية السلاسل', 'Toggle chart series')}>
                {seriesList.map(series => {
                  const active = !hiddenSeries.includes(series.id)
                  return (
                    <button
                      key={series.id}
                      type="button"
                      className="perf-legend-pill"
                      aria-pressed={active}
                      data-active={active}
                      onClick={() => toggleSeries(series.id)}
                    >
                      <span className="perf-swatch" style={{ background: series.color }} aria-hidden="true" />
                      <span>{series.label}</span>
                    </button>
                  )
                })}
              </div>

              {!showTable ? (
                <div className="perf-svg-wrap">
                  <svg viewBox="0 0 600 205" className="perf-svg" role="img" aria-labelledby={multiChartId}>
                    <title id={multiChartId}>
                      {t('مخطط خطي متعدد السلاسل لنسبة الإشغال اليومي حسب المنشأة', 'Multi-series line chart of daily occupancy percentage by facility')}
                    </title>
                    {[0, 25, 50, 75, 100].map(tick => (
                      <g key={tick}>
                        <line x1="36" x2="576" y1={yPos(tick)} y2={yPos(tick)} className="perf-gridline" />
                        <text x="30" y={yPos(tick) + 3} textAnchor="end" className="perf-axis-label">{tick}%</text>
                      </g>
                    ))}
                    {threshold !== null && (
                      <g>
                        <line x1="36" x2="576" y1={yPos(threshold)} y2={yPos(threshold)} className="perf-threshold-line" />
                        <text x="576" y={yPos(threshold) - 4} textAnchor="end" className="perf-threshold-label">
                          {t(`حد ${threshold}%`, `Limit ${threshold}%`)}
                        </text>
                      </g>
                    )}
                    {selectedDayIndex >= 0 && (
                      <line x1={xPos(selectedDayIndex)} x2={xPos(selectedDayIndex)} y1="20" y2="176" className="perf-cursor-line" />
                    )}
                    {seriesList.filter(s => !hiddenSeries.includes(s.id)).map(series => (
                      <g key={series.id}>
                        {buildPolylineSegments(series.values).map((seg, idx) => (
                          <polyline
                            key={idx}
                            fill="none"
                            stroke={series.color}
                            strokeWidth={series.id === 'portfolio' ? 2.8 : 2}
                            strokeDasharray={series.dashed ? '5 3' : undefined}
                            points={seg.map(pt => `${xPos(pt.index)},${yPos(pt.value)}`).join(' ')}
                          />
                        ))}
                        {series.values.map((v, idx) => v !== null && (
                          <circle
                            key={idx}
                            cx={xPos(idx)}
                            cy={yPos(v)}
                            r={idx === selectedDayIndex ? 5 : 3}
                            fill={series.color}
                            stroke="#ffffff"
                            strokeWidth="1.2"
                          >
                            <title>{`${series.label} · ${days[idx]} · ${pct(v)}`}</title>
                          </circle>
                        ))}
                      </g>
                    ))}
                    <text x="36" y="196" className="perf-axis-label">{days[0]}</text>
                    {days.length > 1 && <text x="576" y="196" textAnchor="end" className="perf-axis-label">{days.at(-1)}</text>}
                  </svg>

                  <div className="perf-day-strip" role="group" aria-label={t('اختيار يوم للفحص', 'Select day to inspect')}>
                    {days.map(day => (
                      <button
                        key={day}
                        type="button"
                        className="perf-day-chip"
                        aria-pressed={day === selectedDay}
                        onClick={() => setActiveDay(day)}
                      >
                        <bdi>{day.slice(5)}</bdi>
                      </button>
                    ))}
                  </div>

                  {selectedDay && (
                    <div className="perf-readout" role="status" aria-live="polite">
                      <div>
                        <strong><bdi>{selectedDay}</bdi></strong>
                        <span> · {t('الإجمالي', 'Portfolio')}: <strong>{pct(selectedDayTrend?.metrics?.period.occupancy_pct)}</strong></span>
                        {selectedDayCells.map(({ id, cell }) => (
                          <span key={id}> · <bdi>{id}</bdi>: <strong>{cell?.status === 'valid' ? pct(cell.occupancy_pct) : t('غير متاح', 'N/A')}</strong></span>
                        ))}
                      </div>
                      <div className="perf-readout-actions">
                        {selectedDayTrend && selectedDayTrend.source_lines.length > 0 && (
                          <button type="button" className="text-button" onClick={() => onInspectLines(selectedDayTrend.source_lines)}>
                            {t('أدلة هذا اليوم', 'Day evidence')}
                          </button>
                        )}
                        <button type="button" className="text-button" onClick={() => onFilterDay(selectedDay)}>
                          {t('تصفية على هذا اليوم', 'Filter to day')}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="table-scroll" tabIndex={0}>
                  <table className="perf-table" aria-label={t('جدول الاتجاه اليومي للمنشآت', 'Multi-facility daily trend table')}>
                    <thead>
                      <tr>
                        <th scope="col">{t('اليوم', 'Day')}</th>
                        <th scope="col">{t('الإجمالي ٪', 'Portfolio %')}</th>
                        {perf.matrix.rows.map(row => <th key={row.id} scope="col"><bdi>{row.id}</bdi></th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {days.map((day, i) => (
                        <tr key={day}>
                          <td><bdi>{day}</bdi></td>
                          <td>{pct(data.trend[offset + i]?.metrics?.period.occupancy_pct)}</td>
                          {perf.matrix.rows.map(row => {
                            const cell = row.cells[offset + i]
                            return <td key={row.id}>{cell?.status === 'valid' ? pct(cell.occupancy_pct) : t('غير متاح', 'N/A')}</td>
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </section>

        {/* Ranked Facility Performance Scorecard */}
        <section className="panel perf-card">
          <header className="perf-head">
            <div>
              <h2>{t('بطاقة ترتيب وأداء المنشآت', 'Facility Performance Scorecard')}</h2>
              <p className="muted">{t('الترتيب يقتصر على المنشآت مكتملة التغطية (100٪) منعاً للتحيز', 'Ranking includes only 100%-complete facilities to avoid coverage bias')}</p>
            </div>
          </header>
          <div className="perf-scorecards">
            {orderedScorecards.map(card => (
              <div key={card.id} className="perf-score-row">
                <div className="perf-score-head">
                  <button type="button" className="perf-score-link" onClick={() => onOpenFacility(card.id)}>
                    <span className="perf-rank-badge">
                      {card.rank !== null ? `#${num(card.rank)}` : t('غير مصنف', 'Unranked')}
                    </span>
                    <strong>{facilityName(card.id)}</strong>
                    <bdi className="muted">{card.id}</bdi>
                  </button>
                  <strong className="perf-score-pct">{pct(card.occupancy_pct)}</strong>
                </div>
                <div className="perf-bar-track" aria-hidden="true">
                  {card.occupancy_pct !== null && (
                    <span className="perf-bar-fill" style={{ width: `${Math.min(100, card.occupancy_pct)}%` }} />
                  )}
                  {threshold !== null && (
                    <span className="perf-bar-limit" style={{ insetInlineStart: `${threshold}%` }} />
                  )}
                </div>
                <dl className="perf-score-meta">
                  <div><dt>{t('الاكتمال', 'Completeness')}</dt><dd>{pct(card.completeness_pct)}</dd></div>
                  <div><dt>{t('مشغول / متاح', 'Occupied / Avail.')}</dt><dd>{val(card.occupied_bed_days)} / {val(card.bed_days)}</dd></div>
                  <div><dt>{t('أيام متبقية', 'Free bed-days')}</dt><dd>{val(card.free_bed_days)}</dd></div>
                  <div><dt>{t('الذروة / الأدنى', 'Peak / Trough')}</dt><dd>{pct(card.peak_occupancy_pct)} / {pct(card.trough_occupancy_pct)}</dd></div>
                  <div><dt>{t('التذبذب', 'Volatility')}</dt><dd>{card.volatility_pp !== null ? `${num(card.volatility_pp)} pp` : t('غير متاح', 'N/A')}</dd></div>
                  {threshold !== null && (
                    <div><dt>{t('أيام تجاوز الحد', 'Days >= limit')}</dt><dd>{val(card.threshold_breach_days)}</dd></div>
                  )}
                </dl>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="perf-grid">
        {/* Facility x Day Heatmap Matrix */}
        {perf.matrix.rows.length > 0 && days.length > 0 && (
          <section className="panel perf-card">
            <header className="perf-head">
              <div>
                <h2>{t('مصفوفة الإشغال (منشأة × يوم)', 'Facility × Day Occupancy Matrix')}</h2>
                <p className="muted">{t('تمييز صريح بين النسبة الصالحة، والسعة الصفرية، والأيام المفقودة أو غير الصالحة', 'Explicit distinction between valid occupancy, zero capacity, missing, and invalid days')}</p>
              </div>
            </header>
            <div className="table-scroll" tabIndex={0}>
              <table className="perf-matrix" aria-label={t('مصفوفة الإشغال حسب المنشأة واليوم', 'Facility by day occupancy matrix')}>
                <thead>
                  <tr>
                    <th scope="col">{t('المنشأة', 'Facility')}</th>
                    {days.map(day => <th key={day} scope="col"><bdi>{day.slice(5)}</bdi></th>)}
                  </tr>
                </thead>
                <tbody>
                  {perf.matrix.rows.map(row => (
                    <tr key={row.id}>
                      <th scope="row">
                        <button type="button" className="text-button" onClick={() => onOpenFacility(row.id)}>
                          <bdi>{row.id}</bdi>
                        </button>
                      </th>
                      {row.cells.slice(offset, offset + days.length).map(cell => {
                        const tone = heatmapTone(cell)
                        const label = cell.status === 'valid'
                          ? `${row.id} · ${cell.day} · ${pct(cell.occupancy_pct)} (${val(cell.occupied)}/${val(cell.beds)})`
                          : `${row.id} · ${cell.day} · ${cell.status}`
                        return (
                          <td key={cell.day}>
                            <button
                              type="button"
                              className={`perf-cell perf-cell-${tone}`}
                              title={label}
                              aria-label={label}
                              onClick={() => (cell.line !== null ? onInspectLines([cell.line]) : onFilterDay(cell.day))}
                            >
                              {cell.status === 'valid'
                                ? num(Math.round(cell.occupancy_pct ?? 0))
                                : cell.status === 'zero_capacity'
                                  ? '0b'
                                  : cell.status === 'invalid'
                                    ? '!'
                                    : '—'}
                            </button>
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="perf-matrix-legend">
              <span><i className="perf-cell-swatch perf-cell-very-low" /> &lt;50%</span>
              <span><i className="perf-cell-swatch perf-cell-low" /> 50–69%</span>
              <span><i className="perf-cell-swatch perf-cell-mid" /> 70–84%</span>
              <span><i className="perf-cell-swatch perf-cell-high" /> ≥85%</span>
              <span><i className="perf-cell-swatch perf-cell-missing" /> {t('مفقود (—)', 'Missing (—)')}</span>
              <span><i className="perf-cell-swatch perf-cell-invalid" /> {t('معزول (!)', 'Invalid (!)')}</span>
            </div>
          </section>
        )}

        {/* Day-of-Week Utilization Profile */}
        {perf.weekday_profile.length > 0 && (
          <section className="panel perf-card">
            <header className="perf-head">
              <div>
                <h2>{t('نمط الإشغال حسب أيام الأسبوع', 'Day-of-Week Utilization Pattern')}</h2>
                <p className="muted">{t('متوسط الإشغال المرجّح عبر السجلات الصالحة لكل يوم أسبوعي', 'Weighted occupancy across valid records for each weekday')}</p>
              </div>
            </header>
            <svg viewBox="0 0 420 170" className="perf-svg" role="img" aria-labelledby={weekdayChartId}>
              <title id={weekdayChartId}>
                {t('مخطط أعمدة لنسبة الإشغال المرجّح حسب يوم الأسبوع', 'Bar chart of weighted occupancy by day of week')}
              </title>
              {[0, 50, 100].map(tick => {
                const y = 136 - (110 * tick) / 100
                return (
                  <g key={tick}>
                    <line x1="34" x2="404" y1={y} y2={y} className="perf-gridline" />
                    <text x="28" y={y + 3} textAnchor="end" className="perf-axis-label">{tick}%</text>
                  </g>
                )
              })}
              {perf.weekday_profile.map((entry, idx) => {
                const rate = entry.occupancy_pct ?? 0
                const h = (110 * rate) / 100
                const x = 44 + idx * 51
                const isSelected = weekdayActive?.weekday === entry.weekday
                return (
                  <g key={entry.weekday} onClick={() => setActiveWeekday(entry.weekday)} style={{ cursor: 'pointer' }}>
                    <rect
                      x={x}
                      y={136 - h}
                      width="34"
                      height={Math.max(entry.occupancy_pct === null ? 0 : 2, h)}
                      rx="3"
                      fill={isSelected ? '#102737' : '#087f83'}
                      opacity={entry.occupancy_pct === null ? 0.25 : 1}
                    >
                      <title>{`${locale === 'ar' ? entry.label_ar : entry.label_en}: ${pct(entry.occupancy_pct)}`}</title>
                    </rect>
                    <text x={x + 17} y={131 - h} textAnchor="middle" className="perf-bar-val">
                      {entry.occupancy_pct !== null ? `${Math.round(entry.occupancy_pct)}%` : '—'}
                    </text>
                    <text x={x + 17} y="156" textAnchor="middle" className="perf-axis-label">
                      {locale === 'ar' ? entry.label_ar : entry.label_en}
                    </text>
                  </g>
                )
              })}
            </svg>
            {weekdayActive && (
              <p className="perf-readout" role="status">
                <strong>{locale === 'ar' ? weekdayActive.label_ar : weekdayActive.label_en}</strong>: {pct(weekdayActive.occupancy_pct)} ·{' '}
                {t('أيام مشغولة', 'Occupied')}: {val(weekdayActive.occupied_bed_days)} / {val(weekdayActive.bed_days)} ·{' '}
                {t('سجلات صالحة', 'Valid rows')}: {num(weekdayActive.valid_unit_days)}
              </p>
            )}
          </section>
        )}
      </div>
    </div>
  )
}
