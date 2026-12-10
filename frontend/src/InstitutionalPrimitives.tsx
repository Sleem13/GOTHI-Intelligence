import { useState } from 'react'
import type { ReactNode } from 'react'
import { useLocale } from './i18n'
import { OBSERVATION_CATEGORIES } from './terminology'
import { Icon, Table } from './ui'
import type { IconName } from './ui'

export type KpiTone = 'teal' | 'navy' | 'gold' | 'warn' | 'ok'

export function SectionHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string
  title: string
  description?: string
  actions?: ReactNode
}) {
  return (
    <div className="inst-section-head">
      <div>
        {eyebrow && <span className="inst-eyebrow">{eyebrow}</span>}
        <h2>{title}</h2>
        {description && <p className="muted">{description}</p>}
      </div>
      {actions && <div className="inst-section-actions">{actions}</div>}
    </div>
  )
}

export interface SubTabItem<T extends string> {
  id: T
  label: string
  icon?: IconName
  badge?: string
}

export function SubTabBar<T extends string>({
  ariaLabel,
  items,
  active,
  onSelect,
}: {
  ariaLabel: string
  items: SubTabItem<T>[]
  active: T
  onSelect: (id: T) => void
}) {
  return (
    <nav className="inst-subtabs" aria-label={ariaLabel}>
      {items.map(item => (
        <button
          key={item.id}
          type="button"
          aria-current={active === item.id ? 'page' : undefined}
          onClick={() => onSelect(item.id)}
        >
          {item.icon && <Icon name={item.icon} />}
          <span>{item.label}</span>
          {item.badge && <span className="inst-pill neutral">{item.badge}</span>}
        </button>
      ))}
    </nav>
  )
}

export function DataStatusStrip({
  items,
}: {
  items: { label: string; value: string }[]
}) {
  return (
    <section className="inst-status-strip" aria-label="Status summary">
      {items.map(item => (
        <div className="inst-status-cell" key={item.label}>
          <span>{item.label}</span>
          <strong>{item.value}</strong>
        </div>
      ))}
    </section>
  )
}

export function ProvenanceChip({
  label,
  onClick,
}: {
  label: string
  onClick?: () => void
}) {
  if (!onClick) {
    return (
      <span className="inst-provenance-chip">
        <Icon name="source" />
        <span>{label}</span>
      </span>
    )
  }
  return (
    <button type="button" className="inst-provenance-chip" onClick={onClick}>
      <Icon name="source" />
      <span>{label}</span>
    </button>
  )
}

export function MiniSparkline({
  values,
  label,
}: {
  values: (number | null)[]
  label: string
}) {
  const valid = values.filter((v): v is number => v !== null)
  if (valid.length < 2) return null
  const min = Math.min(...valid)
  const max = Math.max(...valid)
  const span = max - min || 1
  const pts = valid
    .map((v, i) => {
      const x = (i / (valid.length - 1)) * 68 + 2
      const y = 21 - ((v - min) / span) * 17
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
  return (
    <svg className="inst-sparkline" viewBox="0 0 72 24" role="img" aria-label={label}>
      <polyline fill="none" stroke="#B89A50" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={pts} />
    </svg>
  )
}

export function ExecutiveKpiCard({
  label,
  value,
  subtitle,
  tone = 'gold',
  statusLabel,
  statusKind = 'neutral',
  provenance,
  sparkline,
  onInspect,
}: {
  label: string
  value: string
  subtitle?: string
  tone?: KpiTone
  statusLabel?: string
  statusKind?: 'ok' | 'warn' | 'danger' | 'info' | 'neutral' | 'gold'
  provenance?: string
  sparkline?: (number | null)[]
  onInspect?: () => void
}) {
  return (
    <article className="inst-kpi-card" data-tone={tone}>
      <div className="inst-kpi-top">
        <h3 className="inst-kpi-label">{label}</h3>
        {statusLabel && <span className={`inst-pill ${statusKind}`}>{statusLabel}</span>}
      </div>
      <div className="inst-kpi-value-row">
        <p className="inst-kpi-value">{value}</p>
        {sparkline && <MiniSparkline values={sparkline} label={label} />}
      </div>
      {subtitle && <p className="inst-kpi-sub">{subtitle}</p>}
      {provenance && (
        <div className="inst-kpi-foot">
          <ProvenanceChip label={provenance} onClick={onInspect} />
        </div>
      )}
    </article>
  )
}

export interface ComparisonBarItem {
  key: string
  label: string
  value: number | null
  valueText: string
  secondaryText?: string
  targetPct?: number | null
}

export function HorizontalComparisonBars({
  title,
  items,
  selectedKey,
  onSelect,
}: {
  title: string
  items: ComparisonBarItem[]
  selectedKey?: string
  onSelect?: (key: string) => void
}) {
  return (
    <div className="inst-hbar-list" role="region" aria-label={title}>
      {items.map(item => {
        const widthPct = item.value === null ? 0 : Math.max(0, Math.min(100, item.value))
        const active = selectedKey === item.key
        return (
          <div className="inst-hbar-row" key={item.key}>
            <div className="inst-hbar-head">
              {onSelect ? (
                <button
                  type="button"
                  className="text-button"
                  aria-pressed={active}
                  onClick={() => onSelect(item.key)}
                >
                  <bdi>{item.label}</bdi>
                </button>
              ) : (
                <strong><bdi>{item.label}</bdi></strong>
              )}
              <span>
                <strong>{item.valueText}</strong>
                {item.secondaryText ? <small className="muted"> · {item.secondaryText}</small> : null}
              </span>
            </div>
            <div className="inst-hbar-track" aria-hidden="true">
              <div className="inst-hbar-fill" style={{ width: `${widthPct}%` }} />
              {typeof item.targetPct === 'number' && (
                <div
                  className="inst-bullet-marker"
                  style={{ insetInlineStart: `${Math.max(0, Math.min(100, item.targetPct))}%` }}
                />
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export function CapacityDonutSummary({
  totalLabel,
  totalValue,
  segments,
}: {
  totalLabel: string
  totalValue: string
  segments: { label: string; value: number; valueText: string; color: string }[]
}) {
  const sum = segments.reduce((acc, seg) => acc + Math.max(0, seg.value), 0)
  const radius = 48
  const circumference = 2 * Math.PI * radius
  const arcs = segments.reduce<{ label: string; color: string; dash: number; offset: number }[]>((acc, seg) => {
    const prevUsed = acc.reduce((s, item) => s + item.dash, 0)
    const ratio = sum > 0 ? Math.max(0, seg.value) / sum : 0
    const dash = ratio * circumference
    return [...acc, { label: seg.label, color: seg.color, dash, offset: prevUsed }]
  }, [])

  return (
    <div className="inst-donut-wrap">
      <svg className="inst-donut-svg" viewBox="0 0 132 132" role="img" aria-label={`${totalLabel}: ${totalValue}`}>
        <circle cx="66" cy="66" r={radius} fill="none" stroke="#EFECE4" strokeWidth="14" />
        {arcs.map(arc => (
          <circle
            key={arc.label}
            cx="66"
            cy="66"
            r={radius}
            fill="none"
            stroke={arc.color}
            strokeWidth="14"
            strokeDasharray={`${arc.dash} ${circumference - arc.dash}`}
            strokeDashoffset={-arc.offset}
            transform="rotate(-90 66 66)"
          />
        ))}
        <text x="66" y="69" textAnchor="middle" fill="#25282D" fontSize="20" fontWeight="700">
          {totalValue}
        </text>
      </svg>
      <div className="inst-donut-legend">
        {segments.map(seg => (
          <div className="inst-donut-legend-item" key={seg.label}>
            <span>
              <span className="inst-swatch" style={{ background: seg.color }} />
              {seg.label}
            </span>
            <strong>{seg.valueText}</strong>
          </div>
        ))}
      </div>
    </div>
  )
}

export function GroupedComparisonChart({
  title,
  primaryLabel,
  secondaryLabel,
  groups,
}: {
  title: string
  primaryLabel: string
  secondaryLabel: string
  groups: { label: string; primary: number | null; secondary: number | null }[]
}) {
  const { t, pct } = useLocale()
  const [showTable, setShowTable] = useState(false)
  if (groups.length === 0) return null

  const chartW = 540
  const chartH = 190
  const padLeft = 40
  const padBottom = 28
  const padTop = 18
  const plotW = chartW - padLeft - 16
  const plotH = chartH - padTop - padBottom
  const slotW = plotW / groups.length

  return (
    <div className="inst-grouped-chart">
      <div className="inst-panel-head">
        <div className="inst-chart-legend">
          <span>
            <span className="inst-swatch" style={{ background: '#B89A50' }} />
            {primaryLabel}
          </span>
          <span>
            <span className="inst-swatch" style={{ background: '#D9CBB0' }} />
            {secondaryLabel}
          </span>
        </div>
        <button type="button" className="text-button" onClick={() => setShowTable(v => !v)}>
          {showTable ? t('عرض الرسم البياني', 'Show chart') : t('عرض جدول البيانات', 'View data table')}
        </button>
      </div>

      {showTable ? (
        <Table label={title} headers={[t('البند', 'Item'), primaryLabel, secondaryLabel]}>
          {groups.map(g => (
            <tr key={g.label}>
              <td><bdi>{g.label}</bdi></td>
              <td>{pct(g.primary)}</td>
              <td>{pct(g.secondary)}</td>
            </tr>
          ))}
        </Table>
      ) : (
        <svg className="inst-grouped-svg" viewBox={`0 0 ${chartW} ${chartH}`} role="img" aria-label={title}>
          {[0, 25, 50, 75, 100].map(tick => {
            const y = padTop + plotH - (tick / 100) * plotH
            return (
              <g key={tick}>
                <line x1={padLeft} y1={y} x2={chartW - 16} y2={y} stroke="#ECE8DF" strokeWidth="1" />
                <text x={padLeft - 6} y={y + 4} textAnchor="end" fill="#596273" fontSize="10">
                  {tick}%
                </text>
              </g>
            )
          })}
          {groups.map((g, idx) => {
            const cx = padLeft + idx * slotW + slotW / 2
            const barW = Math.min(26, slotW * 0.28)
            const h1 = g.primary === null ? 0 : (Math.max(0, Math.min(100, g.primary)) / 100) * plotH
            const h2 = g.secondary === null ? 0 : (Math.max(0, Math.min(100, g.secondary)) / 100) * plotH
            return (
              <g key={g.label}>
                <rect x={cx - barW - 2} y={padTop + plotH - h1} width={barW} height={h1} rx="3" fill="#B89A50">
                  <title>{`${g.label} · ${primaryLabel}: ${pct(g.primary)}`}</title>
                </rect>
                {g.primary !== null && (
                  <text x={cx - barW / 2 - 2} y={padTop + plotH - h1 - 4} textAnchor="middle" fill="#25282D" fontSize="10" fontWeight="600">
                    {Math.round(g.primary)}%
                  </text>
                )}
                <rect x={cx + 2} y={padTop + plotH - h2} width={barW} height={h2} rx="3" fill="#D9CBB0">
                  <title>{`${g.label} · ${secondaryLabel}: ${pct(g.secondary)}`}</title>
                </rect>
                {g.secondary !== null && (
                  <text x={cx + barW / 2 + 2} y={padTop + plotH - h2 - 4} textAnchor="middle" fill="#596273" fontSize="10" fontWeight="600">
                    {Math.round(g.secondary)}%
                  </text>
                )}
                <text x={cx} y={chartH - 8} textAnchor="middle" fill="#596273" fontSize="11">
                  {g.label}
                </text>
              </g>
            )
          })}
        </svg>
      )}
    </div>
  )
}

export function ExecutiveObservationsList({
  onSelectCategory,
}: {
  onSelectCategory?: () => void
}) {
  const { locale, t } = useLocale()
  return (
    <ul className="inst-obs-list">
      {OBSERVATION_CATEGORIES.map(item => (
        <li className="inst-obs-row" key={item.code}>
          <span className="inst-obs-label">
            <span className={`inst-dot ${item.tone}`} aria-hidden="true" />
            <span>{locale === 'en' ? item.labelEn : item.labelAr}</span>
          </span>
          {onSelectCategory ? (
            <button type="button" className="text-button" onClick={onSelectCategory}>
              {t('عرض', 'View')} <Icon name="left" />
            </button>
          ) : (
            <span className="inst-pill neutral">{t('المرحلة C3', 'Checkpoint C3')}</span>
          )}
        </li>
      ))}
    </ul>
  )
}

export function DomainUnavailablePanel({
  eyebrow,
  title,
  summary,
  targetPhase,
  requiredSources,
  governanceNote,
  actionLabel,
  onAction,
}: {
  eyebrow: string
  title: string
  summary: string
  targetPhase: string
  requiredSources: string
  governanceNote: string
  actionLabel?: string
  onAction?: () => void
}) {
  const { t } = useLocale()
  return (
    <section className="inst-unavailable" aria-label={title}>
      <div>
        <span className="inst-eyebrow">{eyebrow}</span>
        <h2>{title}</h2>
        <p className="muted">{summary}</p>
      </div>
      <dl className="inst-unavailable-meta">
        <div>
          <dt>{t('المرحلة المخططة', 'Planned Phase')}</dt>
          <dd>{targetPhase}</dd>
        </div>
        <div>
          <dt>{t('المصادر المؤسسية المطلوبة', 'Required Source Templates')}</dt>
          <dd>{requiredSources}</dd>
        </div>
        <div>
          <dt>{t('ضابط الحوكمة', 'Governance Guardrail')}</dt>
          <dd>{governanceNote}</dd>
        </div>
      </dl>
      {actionLabel && onAction && (
        <div>
          <button type="button" className="button secondary" onClick={onAction}>
            <Icon name="storage" /> {actionLabel}
          </button>
        </div>
      )}
    </section>
  )
}

export function ClinicalContextBanner({ text }: { text: string }) {
  return (
    <aside className="inst-guardrail" role="note">
      <Icon name="warning" />
      <span>{text}</span>
    </aside>
  )
}
