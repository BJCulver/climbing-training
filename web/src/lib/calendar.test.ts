import { describe, expect, it } from 'vitest'
import type { Session } from './api'
import { addDays, buildCalendar, colorLevel, mondayOf, sessionAbbr } from './calendar'
import { sampleSession } from '../test/msw-handlers'

const s = (date: string, over: Partial<Session> = {}): Session => ({
  ...sampleSession,
  session_id: `${date}-${Math.random()}`,
  date,
  ...over,
})

describe('sessionAbbr', () => {
  it('joins the main type and also-did types', () => {
    expect(sessionAbbr({ session_type: 'limit_boulder', extra_types: ['fingerboard', 'prehab'] })).toBe(
      'LB+FB+PH',
    )
    expect(sessionAbbr({ session_type: 'aerobic_arc', extra_types: [] })).toBe('ARC')
  })

  it('handles untyped sessions', () => {
    expect(sessionAbbr({ session_type: null, extra_types: [] })).toBe('?')
    expect(sessionAbbr({ session_type: null, extra_types: ['prehab'] })).toBe('PH')
  })
})

describe('colorLevel', () => {
  it('gives pain 0 its own level and caps at 7+', () => {
    expect([0, 1, 2, 3, 4, 5, 6, 7, 10].map((v) => colorLevel(v, 'pain'))).toEqual([
      0, 1, 1, 2, 2, 3, 3, 4, 4,
    ])
  })

  it('buckets effort in pairs', () => {
    expect([0, 1, 2, 3, 6, 8, 9, 10].map((v) => colorLevel(v, 'effort'))).toEqual([
      0, 0, 0, 1, 2, 3, 4, 4,
    ])
  })

  it('returns null when the value was not logged', () => {
    expect(colorLevel(null, 'pain')).toBeNull()
    expect(colorLevel(undefined, 'effort')).toBeNull()
  })
})

describe('dates', () => {
  it('finds the Monday of a week, across month and year ends', () => {
    expect(mondayOf('2027-01-06')).toBe('2027-01-04') // Wednesday
    expect(mondayOf('2027-01-04')).toBe('2027-01-04') // Monday itself
    expect(mondayOf('2027-01-03')).toBe('2026-12-28') // Sunday belongs to the week before
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
  })
})

describe('buildCalendar', () => {
  it('lists every week newest first, back to the earliest session, gaps included', () => {
    const weeks = buildCalendar([s('2026-12-15'), s('2027-01-06')], '2027-01-07')
    expect(weeks.map((w) => w.start)).toEqual(['2027-01-04', '2026-12-28', '2026-12-21', '2026-12-14'])
    expect(weeks[2].days.every((d) => d.sessions.length === 0)).toBe(true)
  })

  it('puts several sessions on the same day into one box', () => {
    const weeks = buildCalendar([s('2027-01-06'), s('2027-01-06'), s('2027-01-05')], '2027-01-06')
    const days = weeks[0].days
    expect(days.map((d) => d.date)).toEqual([
      '2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-01-09', '2027-01-10',
    ])
    expect(days[2].sessions).toHaveLength(2)
    expect(days[1].sessions).toHaveLength(1)
  })

  it('shows the current week even with no sessions, and keeps future-dated ones', () => {
    expect(buildCalendar([], '2027-01-06').map((w) => w.start)).toEqual(['2027-01-04'])
    expect(buildCalendar([s('2027-01-12')], '2027-01-06').map((w) => w.start)).toEqual([
      '2027-01-11',
      '2027-01-04',
    ])
  })
})
