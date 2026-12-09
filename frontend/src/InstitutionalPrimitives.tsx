import type { ReactNode } from 'react'
import { useLocale } from './i18n'
import { Icon } from './ui'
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

export function ExecutiveKpiCard({
  label,
  value,
  subtitle,
  tone = 'teal',
  statusLabel,
  statusKind = 'neutral',
  provenance,
  onInspect,
}: {
  label: string
  value: string
  subtitle?: string
  tone?: KpiTone
  statusLabel?: string
  statusKind?: 'ok' | 'warn' | 'danger' | 'neutral' | 'gold'
  provenance?: string
  onInspect?: () => void
}) {
  return (
    <article className="inst-kpi-card" data-tone={tone}>
      <div className="inst-kpi-top">
        <h3 className="inst-kpi-label">{label}</h3>
        {statusLabel && <span className={`inst-pill ${statusKind}`}>{statusLabel}</span>}
      </div>
      <p className="inst-kpi-value">{value}</p>
      {subtitle && <p className="inst-kpi-sub">{subtitle}</p>}
      {provenance && (
        <div className="inst-kpi-foot">
          <ProvenanceChip label={provenance} onClick={onInspect} />
        </div>
      )}
    </article>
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
