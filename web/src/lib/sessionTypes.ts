/**
 * The user's own session types. The list lives on the server
 * (/session-types); SessionTypesProvider loads it once and pages read it
 * with useSessionTypes(). Without a provider, or before/if the load fails,
 * the defaults apply — the same nine the API starts every user with.
 */
import { createContext, useContext } from 'react'
import type { Session, SessionType, SessionTypeDef } from './api'

const def = (key: string, label: string, abbr: string, tracked = true): SessionTypeDef => ({
  key,
  label,
  abbr,
  tracked,
  archived: false,
})

export const DEFAULT_SESSION_TYPES: SessionTypeDef[] = [
  def('aerobic_arc', 'ARC', 'ARC'),
  def('rope_day', 'Rope day', 'RD'),
  def('limit_boulder', 'Limit boulder', 'LB'),
  def('strength_board', 'Board / strength', 'SB'),
  def('power_endurance', 'Power endurance', 'PE'),
  def('fingerboard', 'Fingerboard', 'FB'),
  def('prehab', 'Prehab', 'PH'),
  def('rest', 'Rest', 'RST', false),
  def('other', 'Other', 'OTH', false),
]

export interface SessionTypesState {
  types: SessionTypeDef[] // hidden ones included: past sessions still need their names
  error: string | null
  reload: () => Promise<void>
}

export const SessionTypesContext = createContext<SessionTypesState>({
  types: DEFAULT_SESSION_TYPES,
  error: null,
  reload: async () => {},
})

export const useSessionTypes = () => useContext(SessionTypesContext)

/** A type's name; its key if the list doesn't have it, so nothing shows up blank. */
export function typeLabel(types: SessionTypeDef[], key: SessionType | null | undefined): string {
  if (!key) return 'Untyped'
  return types.find((t) => t.key === key)?.label ?? key
}

/** What a picker offers: visible types, plus any already chosen that has since been hidden. */
export function pickableTypes(
  types: SessionTypeDef[],
  chosen: (SessionType | null)[] = [],
): SessionTypeDef[] {
  return types.filter((t) => !t.archived || chosen.includes(t.key))
}

/** "LB+FB" — the main type first, then anything ticked under "also did". */
export function sessionAbbr(
  types: SessionTypeDef[],
  s: Pick<Session, 'session_type' | 'extra_types'>,
): string {
  const keys = [s.session_type, ...s.extra_types].filter((k): k is SessionType => !!k)
  if (!keys.length) return '?'
  return keys.map((k) => types.find((t) => t.key === k)?.abbr ?? '?').join('+')
}

export const MAX_ABBR = 4

/** "Campus board" -> "CB"; a single word gives its first letters: "Yoga" -> "YOG". */
export function suggestAbbr(label: string): string {
  const words = label.toUpperCase().match(/[\p{L}\p{N}]+/gu) ?? []
  if (words.length === 1) return words[0].slice(0, 3)
  return words.map((w) => w[0]).join('').slice(0, MAX_ABBR)
}
