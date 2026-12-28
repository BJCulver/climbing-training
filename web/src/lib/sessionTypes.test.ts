import { describe, expect, it } from 'vitest'
import {
  DEFAULT_SESSION_TYPES as types,
  pickableTypes,
  sessionAbbr,
  suggestAbbr,
  typeLabel,
} from './sessionTypes'

describe('typeLabel', () => {
  it('names a type, and falls back rather than showing nothing', () => {
    expect(typeLabel(types, 'rope_day')).toBe('Rope day')
    expect(typeLabel(types, null)).toBe('Untyped')
    expect(typeLabel(types, 'not_loaded')).toBe('not_loaded')
  })
})

describe('sessionAbbr', () => {
  it('joins the main type and also-did types', () => {
    expect(
      sessionAbbr(types, { session_type: 'limit_boulder', extra_types: ['fingerboard', 'prehab'] }),
    ).toBe('LB+FB+PH')
    expect(sessionAbbr(types, { session_type: 'aerobic_arc', extra_types: [] })).toBe('ARC')
  })

  it('handles untyped sessions and unknown types', () => {
    expect(sessionAbbr(types, { session_type: null, extra_types: [] })).toBe('?')
    expect(sessionAbbr(types, { session_type: null, extra_types: ['prehab'] })).toBe('PH')
    expect(sessionAbbr(types, { session_type: 'not_loaded', extra_types: ['prehab'] })).toBe('?+PH')
  })
})

describe('pickableTypes', () => {
  it('leaves out hidden types unless already chosen', () => {
    const list = types.map((t) => (t.key === 'prehab' ? { ...t, archived: true } : t))
    expect(pickableTypes(list).map((t) => t.key)).not.toContain('prehab')
    expect(pickableTypes(list, ['prehab']).map((t) => t.key)).toContain('prehab')
  })
})

describe('suggestAbbr', () => {
  it('uses initials, or the first letters of a single word', () => {
    expect(suggestAbbr('Campus board')).toBe('CB')
    expect(suggestAbbr('yoga')).toBe('YOG')
    expect(suggestAbbr('One two three four five')).toBe('OTTF')
    expect(suggestAbbr('Board / strength')).toBe('BS')
    expect(suggestAbbr('Étirements')).toBe('ÉTI')
    expect(suggestAbbr(' !! ')).toBe('')
  })
})
