import type { ReactNode } from 'react'
import type { Issue, Page, Scope } from './api'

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
  quality: <><path d="M12 22s7-3 7-9V5l-7-3-7 3v8c0 6 7 9 7 9Z"/><path d="m9 12 2 2 4-4"/></>,
  activity: <path d="M3 16l5-5 4 3 7-8m-4 0h4v4"/>,
  check: <><circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/></>,
  warning: <><path d="M10.3 4.9 3 18a1.5 1.5 0 0 0 1.3 2.2h15.4A1.5 1.5 0 0 0 21 18L13.7 4.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4m0 3h.01"/></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4m8-4v4"/></>,
  plus: <path d="M12 5v14M5 12h14"/>,
  flask: <><path d="M9 3h6m-5 0v7l-5 8a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8"/></>,
  left: <path d="m14 7-5 5 5 5"/>,
  right: <path d="m10 7 5 5-5 5"/>,
}
export function Icon({ name }: { name: keyof typeof glyphs }) {
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">{glyphs[name]}</svg>
}

export function Status({ children }: { children: ReactNode }) {
  return <p className="status" role="status">{typeof children === 'string' && /^(جارٍ|Loading)/.test(children) &&
    <span className="skeleton-line" aria-hidden="true"/>}{children}</p>
}
export function Failure({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return <div className="failure" role="alert">
    <span>{children}</span>
    {retry && <button className="button secondary" onClick={retry}>إعادة المحاولة</button>}
  </div>
}

export function Dates({ scope }: { scope: Scope }) {
  return <span className="date-range"><bdi>{scope.start}</bdi><span>إلى</span><bdi>{scope.end}</bdi></span>
}

export function Pagination<T>({ page, change, label }: { page: Page<T>; change: (offset: number) => void; label: string }) {
  if (page.total <= page.limit) return null
  return <nav className="pagination" aria-label={label}>
    <button className="button secondary" onClick={() => change(page.offset - page.limit)} disabled={page.offset === 0}>
      <Icon name="right"/> السابق
    </button>
    <span>{n(page.offset + 1)}–{n(Math.min(page.offset + page.limit, page.total))} من {n(page.total)}</span>
    <button className="button secondary" onClick={() => change(page.offset + page.limit)} disabled={page.offset + page.limit >= page.total}>
      التالي <Icon name="left"/>
    </button>
  </nav>
}

const issues: Record<Issue['code'], string> = {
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
export const columns = { unit: 'الوحدة', day: 'التاريخ', beds: 'الأسرة', occupied: 'الأسرة المشغولة' }

export function IssueTable({ items }: { items: Issue[] }) {
  if (!items.length) return <Status>لا توجد مشاكل تحقق.</Status>
  return <Table label="مشاكل التحقق" headers={['سطر المصدر', 'المشكلة', 'الحقل']}>
    {items.map(issue => <tr key={issue.line + issue.code + issue.field}>
      <td>{n(issue.line)}</td><td>{issues[issue.code]}</td><td>{issue.field ? columns[issue.field] : '—'}</td>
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
