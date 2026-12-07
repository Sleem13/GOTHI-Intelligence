import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

export type Locale = 'ar' | 'en'

const STORAGE_KEY = 'gothi.ui.locale.v1'

const arNumber = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 2 })
const enNumber = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 })
const arDateTime = new Intl.DateTimeFormat('ar-EG', { timeZone: 'Africa/Cairo', dateStyle: 'medium', timeStyle: 'short' })
const enDateTime = new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', dateStyle: 'medium', timeStyle: 'short' })

function readStoredLocale(): Locale {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'en' ? 'en' : 'ar'
  } catch {
    return 'ar'
  }
}

export interface LocaleContextValue {
  locale: Locale
  dir: 'rtl' | 'ltr'
  setLocale: (next: Locale) => void
  toggleLocale: () => void
  t: (ar: string, en: string) => string
  num: (value: number) => string
  pct: (value: number | null | undefined) => string
  val: (value: number | null | undefined) => string
  dt: (value: string) => string
}

const defaultValue: LocaleContextValue = {
  locale: 'ar',
  dir: 'rtl',
  setLocale: () => undefined,
  toggleLocale: () => undefined,
  t: (ar) => ar,
  num: (value) => arNumber.format(value),
  pct: (value) => (value == null ? 'غير معرّفة' : arNumber.format(value) + '٪'),
  val: (value) => (value == null ? 'غير متاح' : arNumber.format(value)),
  dt: (value) => arDateTime.format(new Date(value)),
}

const LocaleContext = createContext<LocaleContextValue>(defaultValue)

export function LocaleProvider({ children, initial }: { children: ReactNode; initial?: Locale }) {
  const [locale, setLocaleState] = useState<Locale>(() => initial ?? readStoredLocale())

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next)
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      /* Preference is local-only. */
    }
  }, [])

  const toggleLocale = useCallback(() => {
    setLocale(locale === 'ar' ? 'en' : 'ar')
  }, [locale, setLocale])

  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr'
  }, [locale])

  const value = useMemo<LocaleContextValue>(() => {
    const isAr = locale === 'ar'
    const nf = isAr ? arNumber : enNumber
    const dtf = isAr ? arDateTime : enDateTime
    return {
      locale,
      dir: isAr ? 'rtl' : 'ltr',
      setLocale,
      toggleLocale,
      t: (ar, en) => (isAr ? ar : en),
      num: (v) => nf.format(v),
      pct: (v) => (v == null ? (isAr ? 'غير معرّفة' : 'Undefined') : isAr ? nf.format(v) + '٪' : nf.format(v) + '%'),
      val: (v) => (v == null ? (isAr ? 'غير متاح' : 'Unavailable') : nf.format(v)),
      dt: (v) => dtf.format(new Date(v)),
    }
  }, [locale, setLocale, toggleLocale])

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>
}

export function useLocale(): LocaleContextValue {
  return useContext(LocaleContext)
}
