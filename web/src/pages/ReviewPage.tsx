import { useCallback, useEffect, useState } from 'react'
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
  rpe: string
  notes: string
}

const BLANK_ENTRY: EntryDraft = { exercise: '', metricsText: '', rpe: '', notes: '' }

function DraftCard({ draft, onDone }: { draft: Session; onDone: () => void }) {
  const { types } = useSessionTypes()
  const [sessionType, setSessionType] = useState<SessionType | ''>(draft.session_type ?? '')
  const [extraTypes, setExtraTypes] = useState<SessionType[]>(draft.extra_types)
  const [duration, setDuration] = useState(draft.duration_min?.toString() ?? '')
  const [effort, setEffort] = useState(draft.effort?.toString() ?? '')
  const [pain, setPain] = useState(draft.pain?.toString() ?? '')
  const [notes, setNotes] = useState(draft.notes ?? '')
  // Null until they load. Confirming replaces the saved entries with these, so
  // confirming any earlier would delete them.
  const [entries, setEntries] = useState<EntryDraft[] | null>(null)
  const [entriesFailed, setEntriesFailed] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadEntries = useCallback(() => {
    getSessionEntries(draft.session_id)
      .then((loaded) => {
        setEntries(
          loaded.map((e) => ({
            exercise: e.exercise,
            metricsText: metricsToText(e.metrics),
            rpe: e.rpe?.toString() ?? '',
            notes: e.notes ?? '',
          })),
        )
        setEntriesFailed(false)
      })
      .catch(() => setEntriesFailed(true))
  }, [draft.session_id])

  useEffect(loadEntries, [loadEntries])

  const editEntry = (index: number, change: Partial<EntryDraft>) =>
    setEntries((all) => all && all.map((x, i) => (i === index ? { ...x, ...change } : x)))

  const transcribing = draft.ai_status === 'transcribing'

  async function confirm() {
    if (!entries) return
    const workout_entries: WorkoutEntryInput[] = entries
      .filter((e) => e.exercise.trim())
      .map((e) => ({
        exercise: e.exercise.trim(),
        metrics: textToMetrics(e.metricsText),
        rpe: e.rpe ? Number(e.rpe) : null,
        notes: e.notes.trim() || null,
      }))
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
          {entriesFailed && (
            <p role="alert">
              Couldn't load the measurements for this draft.{' '}
              <button type="button" onClick={loadEntries}>
                Try again
              </button>
            </p>
          )}
          {!entries && !entriesFailed && <p>Loading measurements…</p>}
          {entries?.map((entry, i) => (
            <fieldset key={i} aria-label={`Measurement ${i + 1}`}>
              <label>
                Exercise
                <input
                  value={entry.exercise}
                  onChange={(e) => editEntry(i, { exercise: e.target.value })}
                />
              </label>
              <label>
                Metrics (one key=value per line)
                <textarea
                  value={entry.metricsText}
                  onChange={(e) => editEntry(i, { metricsText: e.target.value })}
                />
              </label>
              <label>
                RPE (1-10)
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={entry.rpe}
                  onChange={(e) => editEntry(i, { rpe: e.target.value })}
                />
              </label>
              <label>
                Comment
                <input value={entry.notes} onChange={(e) => editEntry(i, { notes: e.target.value })} />
              </label>
              <button type="button" onClick={() => setEntries(entries.filter((_, j) => j !== i))}>
                Remove measurement
              </button>
            </fieldset>
          ))}
          <button
            type="button"
            disabled={!entries}
            onClick={() => entries && setEntries([...entries, BLANK_ENTRY])}
          >
            Add measurement
          </button>

          <div>
            <button type="button" className="primary" disabled={!entries} onClick={confirm}>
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

  const [failed, setFailed] = useState(false)

  const load = useCallback(() => {
    listDrafts()
      .then((loaded) => {
        setDrafts(loaded)
        setFailed(false)
      })
      .catch(() => setFailed(true))
  }, [])

  useEffect(load, [load])

  function refresh() {
    load()
    onChange?.()
  }

  if (failed) {
    return (
      <main>
        <h1>Review</h1>
        <p role="alert">Couldn't load your drafts. Check your connection.</p>
        <button type="button" onClick={load}>
          Try again
        </button>
      </main>
    )
  }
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

