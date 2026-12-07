import type { ReactNode } from 'react'
import type { Issue, Page, Scope } from './api'
import { useLocale } from './i18n'

const numberFormat = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 2 })
const dateTimeFormat = new Intl.DateTimeFormat('ar-EG', {
  timeZone: 'Africa/Cairo', dateStyle: 'medium', timeStyle: 'short',
})

export const n = (value: number) => numberFormat.format(value)
export const dateTime = (value: string) => dateTimeFormat.format(new Date(value))
export const valueText = (value: number | null) => value === null ? 'غير متاح' : n(value)
export const pct = (value: number | null) => value === null ? 'غير معرّفة' : n(value) + '٪'

const glyphs = {
  brand: <><path d="M2 13h5l3-6 4 11 3-5h5"/><path d="M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" opacity=".5"/></>,
  person: <><circle cx="12" cy="8" r="3.5"/><path d="M5 21v-2a7 7 0 0 1 14 0v2"/></>,
  chevron: <path d="m7 10 5 5 5-5"/>,
  source: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v1"/></>,
  report: <><path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/></>,
  storage: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v13c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></>,
  copilot: <><path d="M3 5h18v12H9l-5 4v-4H3z"/><path d="m8 11 2 1 2-4 2 5 2-3"/></>,
  operations: <><rect x="3" y="4" width="18" height="14" rx="2"/><path d="M7 12h2l2-4 3 6 2-3h2M8 21h8"/></>,
  menu: <path d="M4 6h16M4 12h16M4 18h16"/>,
  overview: <><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/></>,
  import: <><path d="M12 16V3m-5 5 5-5 5 5M4 16v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/></>,
  quality: <><path d="M12 3 4 7v5c0 5 3.4 8.5 8 9 4.6-.5 8-4 8-9V7l-8-4Z"/><path d="m9 12 2 2 4-4"/></>,
  flask: <path d="M9 3h6m-5 0v5L5 19a2 2 0 0 0 1.8 2h10.4A2 2 0 0 0 19 19L14 8V3"/>,
  activity: <path d="M3 12h4l3-7 4 14 3-7h4"/>,
  check: <><circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/></>,
  warning: <><path d="M12 3 2.5 19.5a1 1 0 0 0 .9 1.5h17.2a1 1 0 0 0 .9-1.5L12 3Z"/><path d="M12 9v5m0 3.5v.5"/></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></>,
  plus: <path d="M12 5v14M5 12h14"/>,
  left: <path d="m15 6-6 6 6 6"/>,
  right: <path d="m9 6 6 6-6 6"/>,
}
export type IconName = keyof typeof glyphs

export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{glyphs[name]}</svg>
}

export function Dates({ scope }: { scope: Pick<Scope, 'start' | 'end'> }) {
  return <span className="dates"><bdi>{scope.start}</bdi> – <bdi>{scope.end}</bdi></span>
}

export function Status({ children }: { children: ReactNode }) {
  return <p className="notice" role="status">{children}</p>
}

export function Failure({ children, retry }: { children: ReactNode; retry?: () => void }) {
  const { t } = useLocale()
  return <div className="notice error" role="alert"><Icon name="warning"/><span>{children}</span>
    {retry && <button className="button secondary" onClick={retry}>{t('إعادة المحاولة', 'Retry')}</button>}
  </div>
}

export function Pagination({ label, page, change }: { label: string; page: Page<unknown>; change: (offset: number) => void }) {
  const { t, num } = useLocale()
  if (page.total <= page.limit) return null
  return <nav className="pagination" aria-label={label}>
    <button className="button secondary" onClick={() => change(Math.max(0, page.offset - page.limit))} disabled={page.offset === 0}>
      <Icon name="right"/> {t('السابق', 'Previous')}
    </button>
    <span>{num(page.offset + 1)}–{num(Math.min(page.offset + page.limit, page.total))} {t('من', 'of')} {num(page.total)}</span>
    <button className="button secondary" onClick={() => change(page.offset + page.limit)} disabled={page.offset + page.limit >= page.total}>
      {t('التالي', 'Next')} <Icon name="left"/>
    </button>
  </nav>
}

const issuesAr: Record<Issue['code'], string> = {
  missing_value: 'قيمة مفقودة',
  unknown_unit: 'وحدة خارج النطاق',
  invalid_date: 'تاريخ غير صالح',
  date_out_of_scope: 'تاريخ خارج النطاق',
  invalid_integer: 'عدد صحيح مطلوب',
  negative_value: 'قيمة سالبة',
  value_too_large: 'قيمة تتجاوز الحد',
  occupied_exceeds_capacity: 'الإشغال يتجاوز السعة',
  duplicate_unit_day: 'سجل وحدة ويوم مكرر',
}
const issuesEn: Record<Issue['code'], string> = {
  missing_value: 'Missing value',
  unknown_unit: 'Unit outside scope',
  invalid_date: 'Invalid date',
  date_out_of_scope: 'Date outside scope',
  invalid_integer: 'Whole number required',
  negative_value: 'Negative value',
  value_too_large: 'Value exceeds limit',
  occupied_exceeds_capacity: 'Occupied exceeds capacity',
  duplicate_unit_day: 'Duplicate unit/day record',
}
export const columns = { unit: 'الوحدة', day: 'التاريخ', beds: 'الأسرة', occupied: 'الأسرة المشغولة' }
export const columnsEn = { unit: 'Unit', day: 'Date', beds: 'Beds', occupied: 'Occupied Beds' }

export function IssueTable({ items }: { items: Issue[] }) {
  const { locale, t, num } = useLocale()
  const issueMap = locale === 'en' ? issuesEn : issuesAr
  const colMap = locale === 'en' ? columnsEn : columns
  if (!items.length) return <Status>{t('لا توجد مشاكل تحقق.', 'No validation issues.')}</Status>
  return <Table label={t('مشاكل التحقق', 'Validation Issues')} headers={locale === 'en' ? ['Source Line', 'Issue', 'Field'] : ['سطر المصدر', 'المشكلة', 'الحقل']}>
    {items.map(issue => <tr key={issue.line + issue.code + issue.field}>
      <td>{num(issue.line)}</td><td>{issueMap[issue.code]}</td><td>{issue.field ? colMap[issue.field] : '—'}</td>
    </tr>)}
  </Table>
}

export function Table({ label, headers, children }: { label: string; headers: string[]; children: ReactNode }) {
  return <div className="table-scroll" role="region" aria-label={label} tabIndex={0}>
    <table aria-label={label}>
      <thead><tr>{headers.map(header => <th key={header} scope="col">{header}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
}
