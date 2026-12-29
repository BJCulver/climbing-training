import { useState } from 'react'
import { deleteSession, updateSession, type Session, type SessionType } from '../lib/api'
import { detailsForApi, detailsOf } from '../lib/details'
import { failure } from '../lib/report'
import { pickableTypes, useSessionTypes } from '../lib/sessionTypes'
import { DateInput } from './DateInput'
import { SessionDetails } from './SessionDetails'
import { AlsoDidPicker } from './TypePicker'

/** Correct or delete a session that's already logged. */
export function SessionEditor({
  session,
  onChanged,
  onCancel,
}: {
  session: Session
  onChanged: () => void
  onCancel: () => void
}) {
  const { types } = useSessionTypes()
  const [date, setDate] = useState(session.date)
  const [sessionType, setSessionType] = useState<SessionType | ''>(session.session_type ?? '')
  const [extraTypes, setExtraTypes] = useState<SessionType[]>(session.extra_types)
  const [details, setDetails] = useState(() => detailsOf(session))
  const [deleting, setDeleting] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(action: () => Promise<unknown>, failed: string, doing: string) {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(`${failed} ${failure(doing, e)}`)
      setBusy(false)
      return
    }
    onChanged()
  }

  function save(event: React.FormEvent) {
    event.preventDefault()
    run(
      () =>
        updateSession(session.session_id, {
          date,
          session_type: sessionType || null,
          extra_types: extraTypes.filter((t) => t !== sessionType),
          ...detailsForApi(details),
        }),
      'Not saved.',
      'edit session',
    )
  }

  return (
    <form onSubmit={save} aria-label="Edit session">
      <label>
        Date
        <DateInput value={date} onChange={setDate} />
      </label>
      <label>
        Session type
        <select value={sessionType} onChange={(e) => setSessionType(e.target.value)}>
          <option value="">(none)</option>
          {pickableTypes(types, [session.session_type ?? null]).map((t) => (
            <option key={t.key} value={t.key}>
              {t.label}
            </option>
          ))}
        </select>
      </label>
      <AlsoDidPicker primary={sessionType || null} value={extraTypes} onChange={setExtraTypes} />
      <SessionDetails value={details} onChange={setDetails} />

      {error && <p role="alert">{error}</p>}
      {deleting ? (
        <p>
          Delete this session and its measurements? This can't be undone.{' '}
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              run(() => deleteSession(session.session_id), 'Not deleted.', 'delete session')
            }
          >
            Delete for good
          </button>{' '}
          <button type="button" disabled={busy} onClick={() => setDeleting(false)}>
            Keep it
          </button>
        </p>
      ) : (
        <div>
          <button type="submit" className="primary" disabled={busy}>
            Save changes
          </button>{' '}
          <button type="button" disabled={busy} onClick={onCancel}>
            Cancel
          </button>{' '}
          <button type="button" disabled={busy} onClick={() => setDeleting(true)}>
            Delete session
          </button>
        </div>
      )}
    </form>
  )
}
