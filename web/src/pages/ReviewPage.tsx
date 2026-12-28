import { useEffect, useState } from 'react'
import { AlsoDidPicker } from '../components/TypePicker'
import {
  confirmDraft,
  deleteSession,
  getSessionEntries,
  listDrafts,
  type Session,
  type SessionType,
  type WorkoutEntryInput,
} from '../lib/api'
import { metricsToText, textToMetrics } from '../lib/metricsText'
import { pickableTypes, useSessionTypes } from '../lib/sessionTypes'

interface EntryDraft {
  exercise: string
  metricsText: string
}

function DraftCard({ draft, onDone }: { draft: Session; onDone: () => void }) {
  const { types } = useSessionTypes()
  const [sessionType, setSessionType] = useState<SessionType | ''>(draft.session_type ?? '')
  const [extraTypes, setExtraTypes] = useState<SessionType[]>(draft.extra_types)
  const [duration, setDuration] = useState(draft.duration_min?.toString() ?? '')
  const [effort, setEffort] = useState(draft.effort?.toString() ?? '')
  const [pain, setPain] = useState(draft.pain?.toString() ?? '')
  const [notes, setNotes] = useState(draft.notes ?? '')
  const [entries, setEntries] = useState<EntryDraft[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getSessionEntries(draft.session_id).then((loaded) =>
      setEntries(loaded.map((e) => ({ exercise: e.exercise, metricsText: metricsToText(e.metrics) }))),
    )
  }, [draft.session_id])

  const transcribing = draft.ai_status === 'transcribing'

  async function confirm() {
    const workout_entries: WorkoutEntryInput[] = entries
      .filter((e) => e.exercise.trim())
      .map((e) => ({ exercise: e.exercise.trim(), metrics: textToMetrics(e.metricsText) }))
    try {
      await confirmDraft(draft.session_id, {
        session_type: sessionType || null,
        extra_types: extraTypes.filter((t) => t !== sessionType),
        duration_min: duration ? Number(duration) : null,
        effort: effort ? Number(effort) : null,
        pain: pain ? Number(pain) : null,
        notes: notes || null,
        workout_entries,
      })
      onDone()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function discard() {
    try {
      await deleteSession(draft.session_id)
      onDone()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <article aria-label={`Draft from ${draft.date}`}>
      <h2>{draft.date}</h2>
      {transcribing && <p>Still transcribing — check back in a minute.</p>}
      {draft.ai_status === 'extraction_failed' && (
        <p role="status">Couldn't read this automatically — fill it in below.</p>
      )}
      {draft.raw_input_text && <blockquote>{draft.raw_input_text}</blockquote>}

      {!transcribing && (
        <>
          <label>
            Session type
            <select value={sessionType} onChange={(e) => setSessionType(e.target.value)}>
              <option value="">(none)</option>
              {pickableTypes(types, [draft.session_type ?? null]).map((t) => (
                <option key={t.key} value={t.key}>
                  {t.label}
                </option>
              ))}
            </select>
          </label>
          <AlsoDidPicker primary={sessionType || null} value={extraTypes} onChange={setExtraTypes} />
          <label>
            Duration (min)
            <input type="number" value={duration} onChange={(e) => setDuration(e.target.value)} />
          </label>
          <label>
            Effort (1-10)
            <input type="number" min={1} max={10} value={effort} onChange={(e) => setEffort(e.target.value)} />
          </label>
          <label>
            Pain (0-10)
            <input type="number" min={0} max={10} value={pain} onChange={(e) => setPain(e.target.value)} />
          </label>
          <label>
            Notes
            <textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
          </label>

          <h3>Measurements</h3>
          {entries.map((entry, i) => (
            <fieldset key={i} aria-label={`Measurement ${i + 1}`}>
              <label>
                Exercise
                <input
                  value={entry.exercise}
                  onChange={(e) =>
                    setEntries(entries.map((x, j) => (j === i ? { ...x, exercise: e.target.value } : x)))
                  }
                />
              </label>
              <label>
                Metrics (one key=value per line)
                <textarea
                  value={entry.metricsText}
                  onChange={(e) =>
                    setEntries(entries.map((x, j) => (j === i ? { ...x, metricsText: e.target.value } : x)))
                  }
                />
              </label>
              <button type="button" onClick={() => setEntries(entries.filter((_, j) => j !== i))}>
                Remove measurement
              </button>
            </fieldset>
          ))}
          <button type="button" onClick={() => setEntries([...entries, { exercise: '', metricsText: '' }])}>
            Add measurement
          </button>

          <div>
            <button type="button" className="primary" onClick={confirm}>
              Confirm
            </button>
          </div>
        </>
      )}
      <button type="button" onClick={discard}>
        Discard
      </button>
      {error && <p role="alert">{error}</p>}
    </article>
  )
}

export function ReviewPage({ onChange }: { onChange?: () => void }) {
  const [drafts, setDrafts] = useState<Session[] | null>(null)

  async function refresh() {
    setDrafts(await listDrafts())
    onChange?.()
  }

  useEffect(() => {
    listDrafts().then(setDrafts)
  }, [])

  if (drafts === null) return <p>Loading drafts…</p>

  return (
    <main>
      <h1>Review</h1>
      {drafts.length === 0 && <p>Nothing to review.</p>}
      {drafts.map((d) => (
        <DraftCard key={d.session_id} draft={d} onDone={refresh} />
      ))}
    </main>
  )
}

