import type { SessionType } from '../lib/api'
import { SESSION_TYPES } from '../lib/constants'

/** "Also did" checkboxes — one session can count toward several plan targets. */
export function AlsoDidPicker({
  primary,
  value,
  onChange,
}: {
  primary: SessionType | null
  value: SessionType[]
  onChange: (next: SessionType[]) => void
}) {
  return (
    <fieldset>
      <legend>Also did</legend>
      {SESSION_TYPES.filter((t) => t.value !== primary && t.value !== 'rest').map((t) => (
        <label key={t.value}>
          <input
            type="checkbox"
            checked={value.includes(t.value)}
            onChange={(e) =>
              onChange(e.target.checked ? [...value, t.value] : value.filter((v) => v !== t.value))
            }
          />
          {t.label}
        </label>
      ))}
    </fieldset>
  )
}
