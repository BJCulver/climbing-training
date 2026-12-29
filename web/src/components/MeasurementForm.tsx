import { useState } from 'react'
import { createWorkoutEntry } from '../lib/api'
import { EXERCISE_PRESETS } from '../lib/constants'
import { failure } from '../lib/report'
import { useLogDate } from '../lib/today'
import { DateInput } from './DateInput'

/** Log one measurement (hangboard load, lift, bodyweight...) — what the charts are built from. */
export function MeasurementForm() {
  const [exercise, setExercise] = useState(EXERCISE_PRESETS[0].exercise)
  const [values, setValues] = useState<Record<string, string>>({})
  const [rpe, setRpe] = useState('')
  const { date, setDate } = useLogDate()
  const [error, setError] = useState('')
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')

  const preset = EXERCISE_PRESETS.find((p) => p.exercise === exercise)!

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    setStatus('saving')
    const metrics: Record<string, number | string> = {}
    for (const field of preset.fields) {
      const raw = values[field.key]?.trim()
      if (raw) metrics[field.key] = field.kind === 'number' ? Number(raw) : raw
    }
    try {
      await createWorkoutEntry({ date, exercise, metrics, rpe: rpe ? Number(rpe) : null })
      setValues({})
      setRpe('')
      setStatus('saved')
    } catch (e) {
      setError(`Not saved. ${failure('save measurement', e)}`)
      setStatus('error')
    }
  }

  return (
    <form onSubmit={handleSubmit} aria-label="Log a measurement">
      <h2>Log a measurement</h2>
      <label>
        Exercise
        <select
          value={exercise}
          onChange={(e) => {
            setExercise(e.target.value)
            setValues({})
            setStatus('idle')
          }}
        >
          {EXERCISE_PRESETS.map((p) => (
            <option key={p.exercise}>{p.exercise}</option>
          ))}
        </select>
      </label>
      <label>
        Measurement date
        <DateInput value={date} onChange={setDate} />
      </label>
      {preset.fields.map((field) => (
        <label key={field.key}>
          {field.label}
          <input
            type={field.kind === 'number' ? 'number' : 'text'}
            step="any"
            value={values[field.key] ?? ''}
            onChange={(e) => setValues({ ...values, [field.key]: e.target.value })}
          />
        </label>
      ))}
      <label>
        RPE (1-10)
        <input type="number" min={1} max={10} value={rpe} onChange={(e) => setRpe(e.target.value)} />
      </label>
      <button type="submit" disabled={status === 'saving'}>
        Save measurement
      </button>
      {status === 'saved' && <p>Saved.</p>}
      {status === 'error' && <p role="alert">{error}</p>}
    </form>
  )
}
