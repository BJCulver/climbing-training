import { describe, expect, it } from 'vitest'
import type { WeekPlan } from './api'
import { sampleWeek } from '../test/msw-handlers'
import {
  PLAN_COLUMNS,
  buildRows,
  cellDisplay,
  formatTarget,
  parseTarget,
  shortBlockName,
} from './planGrid'

describe('formatTarget / parseTarget', () => {
  it('formats counts and caps', () => {
    expect(formatTarget(undefined)).toBe('')
    expect(formatTarget({ count: 2, max_count: null })).toBe('2')
    expect(formatTarget({ count: 2, max_count: 2 })).toBe('2')
    expect(formatTarget({ count: 1, max_count: 3 })).toBe('1–3')
    expect(formatTarget({ count: 0, max_count: 1 })).toBe('0–1')
  })

  it('parses what people type, rejecting nonsense', () => {
    expect(parseTarget('')).toEqual({ count: 0, max_count: null })
    expect(parseTarget(' 2 ')).toEqual({ count: 2, max_count: null })
    expect(parseTarget('1-3')).toEqual({ count: 1, max_count: 3 })
    expect(parseTarget('1 – 3')).toEqual({ count: 1, max_count: 3 })
    expect(parseTarget('3-1')).toBeNull()
    expect(parseTarget('two')).toBeNull()
    expect(parseTarget('-1')).toBeNull()
  })

  it('round-trips', () => {
    for (const text of ['0', '2', '1–3', '0–1']) expect(formatTarget(parseTarget(text)!)).toBe(text)
  })
})

function week(start: string, end: string, templateId: string, n: number, extra: Partial<WeekPlan> = {}): WeekPlan {
  return {
    ...sampleWeek,
    week: { ...sampleWeek.week, week_start_date: start, week_end_date: end, block_template_id: templateId, week_number: n, label: start },
    prescription: {
      ...sampleWeek.prescription,
      targets: [
        { session_type: 'prehab', count: 2, max_count: null, description: '' },
        { session_type: 'power_endurance', count: 2, max_count: 3, description: '' },
      ],
    },
    ...extra,
  }
}

describe('buildRows', () => {
  const today = '2027-01-06'

  it('marks shared template weeks, started and current weeks', () => {
    const rows = buildRows(
      [
        week('2026-12-28', '2027-01-03', 'deload', 1),
        week('2027-01-04', '2027-01-10', 'base', 2),
        week('2027-03-01', '2027-03-07', 'deload', 1),
      ],
      today,
    )
    expect(rows.map((r) => r.sharedWith)).toEqual([1, 0, 1])
    expect(rows.map((r) => r.started)).toEqual([true, true, false])
    expect(rows.map((r) => r.current)).toEqual([false, true, false])
  })

  it('future weeks show targets only; started weeks carry done + status', () => {
    const [current, future] = buildRows(
      [week('2027-01-04', '2027-01-10', 'base', 2), week('2027-02-01', '2027-02-07', 's', 1)],
      today,
    )
    expect(current.cells.prehab).toEqual({ text: '2', done: 0, status: 'at_risk' })
    expect(future.cells.power_endurance).toEqual({ text: '2–3', done: null, status: null })
    expect(future.cells.rope_day).toBeUndefined()
  })

  it('shows unplanned work in a started week', () => {
    const w = week('2027-01-04', '2027-01-10', 'base', 2)
    w.adherence = { ...w.adherence, unplanned: { rope_day: 2 } }
    expect(buildRows([w], today)[0].cells.rope_day).toEqual({ text: '', done: 2, status: null })
  })

  it('has no columns for rest/other', () => {
    expect(PLAN_COLUMNS.map((c) => c.value)).not.toContain('rest')
    expect(PLAN_COLUMNS.map((c) => c.value)).not.toContain('other')
  })
})

describe('cellDisplay', () => {
  it('shows target, done/target, or unplanned', () => {
    expect(cellDisplay(undefined)).toBe('')
    expect(cellDisplay({ text: '2', done: null, status: null })).toBe('2')
    expect(cellDisplay({ text: '2', done: 1, status: 'on_track' })).toBe('1 / 2')
    expect(cellDisplay({ text: '', done: 2, status: null })).toBe('2 (unplanned)')
  })
})

describe('shortBlockName', () => {
  it('abbreviates long block names and leaves short ones alone', () => {
    expect(shortBlockName('Aerobic Base')).toBe('Base')
    expect(shortBlockName('Power Endurance')).toBe('PE')
    expect(shortBlockName('Strength')).toBe('Strength')
  })
})
