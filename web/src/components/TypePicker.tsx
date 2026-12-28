import type { SessionType } from '../lib/api'
import { pickableTypes, useSessionTypes } from '../lib/sessionTypes'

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
  const { types } = useSessionTypes()
  return (
    <fieldset>
      <legend>Also did</legend>
      {pickableTypes(types, value)
        .filter((t) => t.key !== primary && t.key !== 'rest')
        .map((t) => (
        <label key={t.key}>
          <input
            type="checkbox"
            checked={value.includes(t.key)}
            onChange={(e) =>
              onChange(e.target.checked ? [...value, t.key] : value.filter((v) => v !== t.key))
            }
          />
          {t.label}
        </label>
      ))}
    </fieldset>
  )
}
