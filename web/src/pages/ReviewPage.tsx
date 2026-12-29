import { useCallback, useEffect, useState } from 'react'
import { SessionDetails } from '../components/SessionDetails'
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
import { detailsForApi, detailsOf } from '../lib/details'
import { metricsToText, textToMetrics, unreadableLines } from '../lib/metricsText'
import { failure, reportError } from '../lib/report'
import { pickableTypes, useSessionTypes } from '../lib/sessionTypes'
import { useOnReturn } from '../lib/today'

interface EntryDraft {
  exercise: string
  metricsText: string
  rpe: string
  notes: string
}

const BLANK_ENTRY: EntryDraft = { exercise: '', metricsText: '', rpe: '', notes: '' }

const TRANSCRIBING_CHECK_MS = 10_000

function DraftForm({ draft, onDone }: { draft: Session; onDone: () => void }) {
  const { types } = useSessionTypes()
  const [sessionType, setSessionType] = useState<SessionType | ''>(draft.session_type ?? '')
  const [extraTypes, setExtraTypes] = useState<SessionType[]>(draft.extra_types)
  const [details, setDetails] = useState(() => detailsOf(draft))
  // Null until they load. Confirming replaces the saved entries with these, so
  // confirming any earlier would delete them.
  const [entries, setEntries] = useState<EntryDraft[] | null>(null)
  const [entriesError, setEntriesError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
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
        setEntriesError(null)
      })
      .catch((e) => setEntriesError(failure('load draft measurements', e)))
  }, [draft.session_id])

  useEffect(loadEntries, [loadEntries])

  const editEntry = (index: number, change: Partial<EntryDraft>) =>
    setEntries((all) => all && all.map((x, i) => (i === index ? { ...x, ...change } : x)))

  async function confirm(event: React.FormEvent) {
    event.preventDefault()
    if (!entries) return
    const unreadable = entries.flatMap((e) => unreadableLines(e.metricsText))
    if (unreadable.length > 0) {
      setError(`Not saved. Write each metric as name=value. Couldn't read: ${unreadable.join(', ')}`)
      return
    }
    if (entries.some((e) => !e.exercise.trim() && (e.metricsText.trim() || e.rpe || e.notes.trim()))) {
      setError('Not saved. Each measurement needs an exercise name.')
      return
    }
    const workout_entries: WorkoutEntryInput[] = entries
      .filter((e) => e.exercise.trim())
      .map((e) => ({
        exercise: e.exercise.trim(),
        metrics: textToMetrics(e.metricsText),
        rpe: e.rpe ? Number(e.rpe) : null,
        notes: e.notes.trim() || null,
      }))
    setSaving(true)
    try {
      await confirmDraft(draft.session_id, {
        session_type: sessionType || null,
        extra_types: extraTypes.filter((t) => t !== sessionType),
        ...detailsForApi(details),
        workout_entries,
      })
      onDone()
    } catch (e) {
      setError(`Not saved. ${failure('confirm draft', e)}`)
      setSaving(false)
    }
  }

  return (
    <form onSubmit={confirm} aria-label="Review draft">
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
      <SessionDetails value={details} onChange={setDetails} />

      <h3>Measurements</h3>
      {entriesError && (
        <p role="alert">
          Couldn't load the measurements for this draft. {entriesError}{' '}
          <button type="button" onClick={loadEntries}>
            Try again
          </button>
        </p>
      )}
      {!entries && !entriesError && <p>Loading measurements…</p>}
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

      {error && <p role="alert">{error}</p>}
      <div>
        <button type="submit" className="primary" disabled={!entries || saving}>
          Confirm
        </button>
      </div>
    </form>
  )
}

function DraftCard({ draft, onDone }: { draft: Session; onDone: () => void }) {
  // Stays true if the transcript arrives meanwhile, so what's typed isn't replaced.
  const [byHand, setByHand] = useState(false)
  const [discarding, setDiscarding] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const transcribing = draft.ai_status === 'transcribing'

  async function discard() {
    setDiscarding(true)
    try {
      await deleteSession(draft.session_id)
      onDone()
    } catch (e) {
      setError(`Not discarded. ${failure('discard draft', e)}`)
      setDiscarding(false)
    }
  }

  return (
    <article aria-label={`Draft from ${draft.date}`}>
      <h2>{draft.date}</h2>
      {transcribing && <p>Still transcribing. This updates by itself, usually within a minute.</p>}
      {draft.ai_status === 'extraction_failed' && (
        <p role="status">Couldn't read this automatically — fill it in below.</p>
      )}
      {draft.raw_input_text && <blockquote>{draft.raw_input_text}</blockquote>}

      {transcribing && !byHand ? (
        <button type="button" onClick={() => setByHand(true)}>
          Fill it in myself
        </button>
      ) : (
        <DraftForm draft={draft} onDone={onDone} />
      )}{' '}
      <button type="button" disabled={discarding} onClick={discard}>
        Discard
      </button>
      {error && <p role="alert">{error}</p>}
    </article>
  )
}

export function ReviewPage({ onChange }: { onChange?: () => void }) {
  const [drafts, setDrafts] = useState<Session[] | null>(null)

  const [loadError, setLoadError] = useState<string | null>(null)

  const load = useCallback(() => {
    listDrafts()
      .then((loaded) => {
        setDrafts(loaded)
        setLoadError(null)
      })
      .catch((e) => setLoadError(failure('load drafts', e)))
  }, [])

  useEffect(load, [load])

  // Unasked for, so if it fails keep showing what's there: someone may be typing in it.
  const update = useCallback(() => {
    listDrafts()
      .then(setDrafts)
      .catch((e) => reportError('update drafts', e))
  }, [])
  useOnReturn(update)

  const transcribing = drafts?.some((d) => d.ai_status === 'transcribing') ?? false
  useEffect(() => {
    if (!transcribing) return
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') update()
    }, TRANSCRIBING_CHECK_MS)
    return () => clearInterval(timer)
  }, [transcribing, update])

  function refresh() {
    load()
    onChange?.()
  }

  if (loadError) {
    return (
      <main>
        <h1>Review</h1>
        <p role="alert">Couldn't load your drafts. {loadError}</p>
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

