import { localDate } from '../lib/constants'

function inAYear(): string {
  const d = new Date()
  d.setFullYear(d.getFullYear() + 1)
  return localDate(d)
}

/** A date within reason: one mistyped year would stretch the calendar to match. */
export function DateInput({ value, onChange }: { value: string; onChange: (date: string) => void }) {
  return (
    <input
      type="date"
      min="2000-01-01"
      max={inAYear()}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      required
    />
  )
}
