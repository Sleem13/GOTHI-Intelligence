import { useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import { egyptOutline } from './egyptOutline'
import { useLocale } from './i18n'
import './geography.css'

export interface MapFacility {
  id: string
  name_ar: string
  name_en?: string
  latitude: number | null
  longitude: number | null
  governorate: string | null
  region?: string | null
  occupancy: number | null
}

interface Props {
  facilities: MapFacility[]
  selected: string
  onSelect: (id: string) => void
  onOpen: (id: string) => void
}

const width = 500
const height = 500
function mapped(f: MapFacility) {
  if (f.latitude === null || f.longitude === null || !Number.isFinite(f.latitude) || !Number.isFinite(f.longitude)) return null
  const x = (f.longitude - 24) * 36
  const y = (33 - f.latitude) * 40
  return x < 0 || y < 0 || x > width || y > height ? null : { x, y }
}

export function Geography({ facilities, selected, onSelect, onOpen }: Props) {
  const { locale, t, pct } = useLocale()
  const labelFor = (f: MapFacility) => (locale === 'en' && f.name_en ? f.name_en : f.name_ar)
  const [region, setRegion] = useState('')
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const drag = useRef<{ x: number; y: number; startX: number; startY: number } | null>(null)
  const area = (f: MapFacility) => f.governorate ?? f.region ?? ''
  const regions = [...new Set(facilities.map(area).filter(Boolean))]
  const activeRegion = regions.includes(region) ? region : ''
  const visible = facilities.filter(f => !activeRegion || area(f) === activeRegion)
  const focused = visible.find(f => f.id === selected)
  const bound = (zoom - 1) * width / 2
  const limit = (value: number) => Math.min(bound, Math.max(-bound, value))
  const offset = { x: limit(pan.x), y: limit(pan.y) }
  function move(x: number, y: number) { setPan({ x: limit(x), y: limit(y) }) }
  function start(event: PointerEvent<HTMLDivElement>) {
    if (zoom === 1 || (event.target as Element).closest('button') || !event.isPrimary) return
    drag.current = { x: event.clientX, y: event.clientY, startX: offset.x, startY: offset.y }
    event.currentTarget.setPointerCapture(event.pointerId)
  }
  function track(event: PointerEvent<HTMLDivElement>) {
    if (!drag.current || !event.isPrimary) return
    const scale = width / event.currentTarget.clientWidth
    move(drag.current.startX + (event.clientX - drag.current.x) * scale,
      drag.current.startY + (event.clientY - drag.current.y) * scale)
  }
  const panButtons = [
    [t('يمين', 'right'), -50, 0, '→'],
    [t('يسار', 'left'), 50, 0, '←'],
    [t('أعلى', 'up'), 0, 50, '↑'],
    [t('أسفل', 'down'), 0, -50, '↓'],
  ] as const

  return <section className="panel geo-panel" aria-labelledby="geo-title">
    <header className="geo-heading"><h2 id="geo-title">{t('خريطة المنشآت', 'Facility Map')}</h2>
      <label>{t('المنطقة أو المحافظة', 'Region or Governorate')} <select value={activeRegion} onChange={event => setRegion(event.target.value)}>
        <option value="">{t('كل المناطق', 'All regions')}</option>{regions.map(r => <option key={r}>{r}</option>)}
      </select></label></header>
    <div className="geo-layout"><div>
      <div className="geo-stage" dir="ltr" style={{ touchAction: zoom > 1 ? 'none' : 'pan-y' }}
        onPointerDown={start} onPointerMove={track} onPointerUp={() => { drag.current = null }}
        onLostPointerCapture={() => { drag.current = null }} onPointerCancel={() => { drag.current = null }}>
        <div className="geo-plane" style={{ transform: 'translate(' + offset.x / width * 100 + '%,' + offset.y / height * 100 + '%) scale(' + zoom + ')' }}>
          <svg aria-hidden="true" viewBox="0 0 500 500" className="geo-base">
            <polygon points={egyptOutline} fill="#dce9db" stroke="#70938c" strokeWidth="1.4"/>
            <text x="193" y="236" textAnchor="middle" fill="#48605f" fontSize="20">{t('مصر', 'Egypt')}</text>
          </svg>
          {visible.map(f => {
            const point = mapped(f)
            return point && <button key={f.id} className="geo-pin" style={{ left: point.x / width * 100 + '%', top: point.y / height * 100 + '%', transform: 'translate(-50%, -50%) scale(' + 1 / zoom + ')' }}
              aria-label={t('موقع ', 'Location ') + f.id} aria-pressed={selected === f.id} title={labelFor(f)} onClick={() => onSelect(f.id)}>
              <span aria-hidden="true"/></button>
          })}
        </div>
        <span className="geo-credit">Natural Earth · 1:110m</span>
      </div>
      <div className="geo-controls">
        <button aria-label={t('تكبير الخريطة', 'Zoom in map')} disabled={zoom >= 3} onClick={() => setZoom(zoom + 0.5)}>＋</button>
        <button aria-label={t('تصغير الخريطة', 'Zoom out map')} disabled={zoom <= 1} onClick={() => setZoom(zoom - 0.5)}>−</button>
        {panButtons.map(([label, x, y, icon]) =>
          <button key={label} disabled={zoom === 1} aria-label={t('تحريك الخريطة ', 'Pan map ') + label} onClick={() => move(offset.x + x, offset.y + y)}>{icon}</button>)}
        <button onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }}>{t('إعادة الضبط', 'Reset')}</button>
      </div>
      <p className="geo-key"><i/> {t('موقع توضيحي', 'Exercise site')} <i className="active"/> {t('الموقع المحدد', 'Selected site')}</p>
    </div><aside className="geo-list"><h3>{t('المنشآت ضمن النطاق', 'Facilities in Scope')}</h3>
      {visible.map(f => <button key={f.id} aria-label={t('اختيار ', 'Select ') + f.id} aria-pressed={selected === f.id} onClick={() => onSelect(f.id)}>
        <strong>{labelFor(f)}</strong><bdi>{f.id}</bdi>
        <small>{mapped(f) ? area(f) : t('الموقع غير متاح', 'Coordinates unavailable')}</small></button>)}
      {!visible.length && <p>{t('لا توجد منشآت متاحة.', 'No facilities available.')}</p>}
      {focused && <section aria-live="polite" className="geo-preview"><h3>{labelFor(focused)}</h3>
        <p>{t('الإشغال المرجّح للفترة', 'Period weighted occupancy')}</p>
        <strong>{focused.occupancy === null ? t('غير متاح', 'Unavailable') : pct(focused.occupancy)}</strong>
        <button className="button primary" onClick={() => onOpen(focused.id)}>{t('فتح ملف المنشأة', 'Open facility profile')}</button>
      </section>}
    </aside></div>
    <small>{t('مصدر البيانات: مجموعة توضيحية لأغراض العرض.', 'Data source: Synthetic demonstration dataset.')}</small>
  </section>
}
