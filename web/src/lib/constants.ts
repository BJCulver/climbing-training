import type { SessionType } from './api'

export const SESSION_TYPES: { value: SessionType; label: string }[] = [
  { value: 'aerobic_arc', label: 'ARC' },
  { value: 'rope_day', label: 'Rope day' },
  { value: 'limit_boulder', label: 'Limit boulder' },
  { value: 'strength_board', label: 'Board / strength' },
  { value: 'power_endurance', label: 'Power endurance' },
  { value: 'fingerboard', label: 'Fingerboard' },
  { value: 'prehab', label: 'Prehab' },
  { value: 'rest', label: 'Rest' },
  { value: 'other', label: 'Other' },
]

export function sessionTypeLabel(value: string | null | undefined): string {
  return SESSION_TYPES.find((t) => t.value === value)?.label ?? 'Untyped'
}

/**
 * Measurement presets. Metric keys match the ones the AI extraction prompt
 * is told to use (api/app/services/extract.py), so manual and AI-logged
 * entries chart together.
 */
export interface MetricField {
  key: string
  label: string
  kind: 'number' | 'text'
}

export const EXERCISE_PRESETS: { exercise: string; fields: MetricField[] }[] = [
  {
    exercise: 'Max Hang - Half Crimp 20mm',
    fields: [
      { key: 'added_weight_lb', label: 'Added weight (lb)', kind: 'number' },
      { key: 'hang_duration_sec', label: 'Hang (sec)', kind: 'number' },
      { key: 'sets', label: 'Sets', kind: 'number' },
    ],
  },
  {
    exercise: 'Max Hang - 3FD 20mm',
    fields: [
      { key: 'added_weight_lb', label: 'Added weight (lb)', kind: 'number' },
      { key: 'hang_duration_sec', label: 'Hang (sec)', kind: 'number' },
      { key: 'sets', label: 'Sets', kind: 'number' },
    ],
  },
  {
    exercise: 'Repeaters - 20mm 7/3',
    fields: [
      { key: 'added_weight_lb', label: 'Added weight (lb)', kind: 'number' },
      { key: 'reps', label: 'Reps', kind: 'number' },
      { key: 'sets', label: 'Sets', kind: 'number' },
    ],
  },
  {
    exercise: 'Weighted Pull-up',
    fields: [
      { key: 'added_weight_lb', label: 'Added weight (lb)', kind: 'number' },
      { key: 'reps', label: 'Reps', kind: 'number' },
      { key: 'sets', label: 'Sets', kind: 'number' },
    ],
  },
  {
    exercise: 'Deadlift',
    fields: [
      { key: 'weight_lb', label: 'Weight (lb)', kind: 'number' },
      { key: 'reps', label: 'Reps', kind: 'number' },
      { key: 'sets', label: 'Sets', kind: 'number' },
    ],
  },
  {
    exercise: 'Limit Boulder',
    fields: [
      { key: 'top_grade', label: 'Top grade', kind: 'text' },
      { key: 'attempts', label: 'Attempts', kind: 'number' },
    ],
  },
  { exercise: 'ARC', fields: [{ key: 'duration_min', label: 'Duration (min)', kind: 'number' }] },
  { exercise: 'Bodyweight', fields: [{ key: 'weight_lb', label: 'Weight (lb)', kind: 'number' }] },
]

/** The benchmark tests from the original training sheet, with their units. */
export const BENCHMARK_TESTS: { name: string; unit: string }[] = [
  { name: 'Half Crimp 20mm 10s Max Hang', unit: 'lb added' },
  { name: '3FD 20mm 10s Max Hang', unit: 'lb added' },
  { name: '7-3 Bodyweight 20mm Repeaters', unit: 'reps' },
  { name: '3 Rep Max Weighted Pull-up', unit: 'lb added' },
  { name: '3 Rep Max Deadlift', unit: 'lb' },
  { name: '3 Rep Max Dumbbell Bench Press', unit: 'lb' },
  { name: 'Side Split Width', unit: 'in' },
  { name: 'Sit and Reach Length', unit: 'in' },
  { name: 'Bodyweight', unit: 'lb' },
  { name: 'Wrist pain (worst in last week)', unit: '0-10' },
  { name: 'Shoulder status', unit: 'note' },
]

/** YYYY-MM-DD in the user's own timezone — the API's notion of "today" depends on it. */
export function localDate(d: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** "2027-01-04" -> "Jan 4" (parsed as a local date — `new Date(iso)` would be UTC). */
export function formatDay(iso: string, { withMonth = true } = {}): string {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString(
    'en-US',
    withMonth ? { month: 'short', day: 'numeric' } : { day: 'numeric' },
  )
}

/** "2027-01-04", "2027-01-10" -> "Jan 4 – 10" (or "Dec 28 – Jan 3" across months). */
export function formatRange(start: string, end: string): string {
  const sameMonth = start.slice(0, 7) === end.slice(0, 7)
  return `${formatDay(start)} – ${formatDay(end, { withMonth: !sameMonth })}`
}
