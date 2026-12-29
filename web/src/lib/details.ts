import type { Session } from './api'

/** What's typed in the form, so all text. */
export interface Details {
  duration: string
  effort: string
  pain: string
  notes: string
}

export const NO_DETAILS: Details = { duration: '', effort: '', pain: '', notes: '' }

export const detailsOf = (s: Session): Details => ({
  duration: s.duration_min?.toString() ?? '',
  effort: s.effort?.toString() ?? '',
  pain: s.pain?.toString() ?? '',
  notes: s.notes ?? '',
})

const numberOrNull = (text: string) => (text ? Number(text) : null)

export const detailsForApi = (d: Details) => ({
  duration_min: numberOrNull(d.duration),
  effort: numberOrNull(d.effort),
  pain: numberOrNull(d.pain),
  notes: d.notes || null,
})
