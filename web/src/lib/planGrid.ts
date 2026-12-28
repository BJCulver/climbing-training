/**
 * Pure helpers behind the Plan grid: turning weeks into rows, and the
 * "2" / "1-3" cell text to and from {count, max_count}. Kept out of the
 * component so the grid's logic is tested without rendering AG Grid.
 */
import type { PlanTarget, SessionType, SessionTypeDef, TargetStatus, WeekPlan } from './api'

/**
 * Types that get a column: the visible ones that count toward the plan, plus
 * any other the plan or your progress still uses, so no target is ever unseen.
 */
export function planColumns(types: SessionTypeDef[], weeks: WeekPlan[]): SessionTypeDef[] {
  const used = new Set(
    weeks.flatMap((w) => [
      ...w.prescription.targets.map((t) => t.session_type),
      ...Object.keys(w.adherence.unplanned),
    ]),
  )
  return types.filter((t) => (t.tracked && !t.archived) || used.has(t.key))
}

const SHORT_BLOCK_NAMES: Record<string, string> = {
  'Aerobic Base': 'Base',
  'Power Endurance': 'PE',
  'Taper/Road': 'Taper',
  'Trip/Rest': 'Trip',
  Maintenance: 'Maint.',
}

/** Block names short enough for the grid's pinned column on a phone. */
export function shortBlockName(name: string): string {
  return SHORT_BLOCK_NAMES[name] ?? name
}

export interface TargetValue {
  count: number
  max_count: number | null
}

export function formatTarget(target: Pick<PlanTarget, 'count' | 'max_count'> | undefined): string {
  if (!target) return ''
  if (target.max_count == null || target.max_count === target.count) return String(target.count)
  return `${target.count}–${target.max_count}`
}

/** "" -> no target; "2"; "1-3" / "1–3" -> count 1, cap 3. null if it isn't valid. */
export function parseTarget(text: string): TargetValue | null {
  const cleaned = text.trim().replace(/\s+/g, '')
  if (cleaned === '') return { count: 0, max_count: null }
  const range = cleaned.match(/^(\d+)[-–](\d+)$/)
  if (range) {
    const [count, max] = [Number(range[1]), Number(range[2])]
    return max >= count ? { count, max_count: max } : null
  }
  return /^\d+$/.test(cleaned) ? { count: Number(cleaned), max_count: null } : null
}

export interface PlanCell {
  text: string
  done: number | null // null for weeks that haven't started
  status: TargetStatus | null
}

export interface PlanRow {
  id: string
  label: string
  dates: string
  block: string
  weekNumber: number
  templateId: string
  sharedWith: number // other calendar weeks using the same template week
  started: boolean
  current: boolean
  cells: Partial<Record<SessionType, PlanCell>>
}

export function buildRows(weeks: WeekPlan[], today: string, columns: SessionTypeDef[]): PlanRow[] {
  const usage = new Map<string, number>()
  const key = (w: WeekPlan) => `${w.week.block_template_id}#${w.week.week_number}`
  for (const w of weeks) usage.set(key(w), (usage.get(key(w)) ?? 0) + 1)

  return weeks.map((w) => {
    const started = w.week.week_start_date <= today
    const progress = new Map(w.adherence.targets.map((t) => [t.session_type, t]))
    const cells: PlanRow['cells'] = {}
    for (const { key: value } of columns) {
      const target = w.prescription.targets.find((t) => t.session_type === value)
      const p = progress.get(value)
      const doneUnplanned = w.adherence.unplanned[value]
      if (!target && !(started && doneUnplanned)) continue
      cells[value] = {
        text: formatTarget(target),
        done: started ? (p?.done ?? doneUnplanned ?? 0) : null,
        status: started ? (p?.status ?? null) : null,
      }
    }
    return {
      id: w.week.week_start_date,
      label: w.week.label,
      dates: `${w.week.week_start_date} – ${w.week.week_end_date}`,
      block: w.block_name,
      weekNumber: w.week.week_number,
      templateId: w.week.block_template_id,
      sharedWith: (usage.get(key(w)) ?? 1) - 1,
      started,
      current: started && w.week.week_end_date >= today,
      cells,
    }
  })
}

/** What a cell shows: the target, plus done/target once the week has started. */
export function cellDisplay(cell: PlanCell | undefined): string {
  if (!cell) return ''
  if (cell.done === null) return cell.text
  return cell.text ? `${cell.done} / ${cell.text}` : `${cell.done} (unplanned)`
}
