import { describe, expect, it } from 'vitest'
import {
  DEPRECATED_USER_FACING_TERMS,
  OBSERVATION_CATEGORIES,
  observationCategoryLabel,
} from './terminology'

describe('Official GOTHI institutional terminology registry', () => {
  it('exposes the four approved Arabic and English observation categories without deprecated wording', () => {
    expect(OBSERVATION_CATEGORIES.map(c => c.labelAr)).toEqual([
      'الملاحظات الهامة والعاجلة',
      'الملاحظات المزمنة',
      'الملاحظات الهامة وغير العاجلة',
      'الإيجابيات',
    ])
    expect(OBSERVATION_CATEGORIES.map(c => c.labelEn)).toEqual([
      'Important & Urgent Observations',
      'Chronic Observations',
      'Important & Non-Urgent Observations',
      'Positive Findings',
    ])

    for (const category of OBSERVATION_CATEGORIES) {
      const combined = `${category.labelAr} ${category.labelEn} ${category.descriptionAr} ${category.descriptionEn}`
      for (const deprecated of DEPRECATED_USER_FACING_TERMS) {
        expect(combined.toLowerCase()).not.toContain(deprecated.toLowerCase())
      }
    }
  })

  it('maps legacy historical category keys cleanly to the official display labels', () => {
    expect(observationCategoryLabel('urgent_negative', 'ar')).toBe('الملاحظات الهامة والعاجلة')
    expect(observationCategoryLabel('chronic_negative', 'en')).toBe('Chronic Observations')
    expect(observationCategoryLabel('important_non_urgent_negative', 'ar')).toBe('الملاحظات الهامة وغير العاجلة')
    expect(observationCategoryLabel('positive', 'en')).toBe('Positive Findings')
  })
})
