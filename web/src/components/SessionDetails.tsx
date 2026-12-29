import type { Details } from '../lib/details'

/** The fields every session form shares. Inside a <form>, the browser checks the limits. */
export function SessionDetails({
  value,
  onChange,
}: {
  value: Details
  onChange: (next: Details) => void
}) {
  return (
    <>
      <label>
        Duration (min)
        <input
          type="number"
          min={0}
          value={value.duration}
          onChange={(e) => onChange({ ...value, duration: e.target.value })}
        />
      </label>
      <label>
        Effort (1-10)
        <input
          type="number"
          min={1}
          max={10}
          value={value.effort}
          onChange={(e) => onChange({ ...value, effort: e.target.value })}
        />
      </label>
      <label>
        Pain (0-10)
        <input
          type="number"
          min={0}
          max={10}
          value={value.pain}
          onChange={(e) => onChange({ ...value, pain: e.target.value })}
        />
      </label>
      <label>
        Notes
        <textarea value={value.notes} onChange={(e) => onChange({ ...value, notes: e.target.value })} />
      </label>
    </>
  )
}
