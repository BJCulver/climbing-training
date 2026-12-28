import type { Session } from './api'

export type ColorMetric = 'pain' | 'effort'

/**
 * Color level (0 = green … 10 = red) for a pain or effort value, or null
 * when the session has no value for that metric. Pain reads high = red;
 * effort is flipped, so a hard session (10) is green and 0 is red.
 * Out-of-range or fractional values are rounded and clamped.
 */
export function colorLevel(value: number | null | undefined, metric: ColorMetric): number | null {
  if (value === null || value === undefined) return null
  const v = Math.min(10, Math.max(0, Math.round(value)))
  return metric === 'effort' ? 10 - v : v
}

export const LEVELS = Array.from({ length: 11 }, (_, i) => i)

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
