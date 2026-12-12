import type { Session, SessionType } from './api'

/** Short codes for the calendar boxes; full names are in the legend and details. */
export const TYPE_ABBR: Record<SessionType, string> = {
  aerobic_arc: 'ARC',
  rope_day: 'RD',
  limit_boulder: 'LB',
  strength_board: 'SB',
  power_endurance: 'PE',
  fingerboard: 'FB',
  prehab: 'PH',
  rest: 'RST',
  other: 'OTH',
}

/** "LB+FB" — the main type first, then anything ticked under "also did". */
export function sessionAbbr(s: Pick<Session, 'session_type' | 'extra_types'>): string {
  const types = [s.session_type, ...s.extra_types].filter((t): t is SessionType => !!t)
  return types.length ? types.map((t) => TYPE_ABBR[t]).join('+') : '?'
}

export type ColorMetric = 'pain' | 'effort'

/**
 * Five ordered color levels per metric (0 = lightest), or null when the
 * session has no value for that metric. Pain 0 gets its own level so
 * "no pain" is distinct from "a little".
 */
export function colorLevel(value: number | null | undefined, metric: ColorMetric): number | null {
  if (value === null || value === undefined) return null
  if (metric === 'pain') {
    if (value <= 0) return 0
    return Math.min(4, Math.ceil(value / 2))
  }
  return Math.min(4, Math.max(0, Math.ceil(value / 2) - 1))
}

/** Legend text for each level, matching `colorLevel`'s buckets. */
export const LEVEL_LABELS: Record<ColorMetric, string[]> = {
  pain: ['0', '1–2', '3–4', '5–6', '7+'],
  effort: ['1–2', '3–4', '5–6', '7–8', '9–10'],
}

function parse(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

function iso(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function addDays(day: string, n: number): string {
  const d = parse(day)
  d.setDate(d.getDate() + n)
  return iso(d)
}

/** Monday of the week containing `day` (plan weeks run Monday–Sunday). */
export function mondayOf(day: string): string {
  const offset = (parse(day).getDay() + 6) % 7
  return addDays(day, -offset)
}

export interface CalendarDay {
  date: string
  sessions: Session[]
}

export interface CalendarWeek {
  start: string
  days: CalendarDay[]
}

/**
 * Weeks from the one containing `today` back to the earliest session's week,
 * newest first. Every week is listed even if empty, so gaps stay visible.
 * Sessions after the current week (shouldn't happen, but dates are typed by
 * hand) extend the range forward rather than vanishing.
 */
export function buildCalendar(sessions: Session[], today: string): CalendarWeek[] {
  const byDate = new Map<string, Session[]>()
  for (const s of sessions) byDate.set(s.date, [...(byDate.get(s.date) ?? []), s])

  const dates = [today, ...sessions.map((s) => s.date)].sort()
  const first = mondayOf(dates[0])
  const last = mondayOf(dates[dates.length - 1])

  const weeks: CalendarWeek[] = []
  for (let start = last; start >= first; start = addDays(start, -7)) {
    weeks.push({
      start,
      days: Array.from({ length: 7 }, (_, i) => {
        const date = addDays(start, i)
        return { date, sessions: byDate.get(date) ?? [] }
      }),
    })
  }
  return weeks
}
