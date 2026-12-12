import { useEffect, useState } from 'react'
import {
  createSession,
  listSessions,
  uploadAudio,
  type Session,
  type SessionType,
} from '../lib/api'
import { VoiceRecorder } from '../lib/recorder'

// TODO(Phase 1): replace with the signed-in user's id once the
// Cognito JWT flow exists — see api/README.md's "Known gaps".
const DEV_USER_ID = import.meta.env.VITE_DEV_USER_ID ?? '00000000-0000-0000-0000-000000000000'

const SESSION_TYPES: SessionType[] = [
  'aerobic_arc',
  'rope_day',
  'limit_boulder',
  'strength_board',
  'power_endurance',
  'fingerboard',
  'prehab',
  'rest',
  'other',
]

export function LogPage() {
  const [sessions, setSessions] = useState<Session[]>([])
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [sessionType, setSessionType] = useState<SessionType>('aerobic_arc')
  const [duration, setDuration] = useState('')
  const [effort, setEffort] = useState('')
  const [pain, setPain] = useState('')
  const [notes, setNotes] = useState('')
  const [recorder, setRecorder] = useState<VoiceRecorder | null>(null)
  const [recordingStatus, setRecordingStatus] = useState<
    'idle' | 'recording' | 'uploading' | 'uploaded' | 'error'
  >('idle')

  async function refresh() {
    setSessions(await listSessions(DEV_USER_ID))
  }

  useEffect(() => {
    refresh()
  }, [])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    await createSession(DEV_USER_ID, {
      date,
      session_type: sessionType,
      duration_min: duration ? Number(duration) : null,
      effort: effort ? Number(effort) : null,
      pain: pain ? Number(pain) : null,
      notes: notes || null,
    })
    setDuration('')
    setEffort('')
    setPain('')
    setNotes('')
    await refresh()
  }

  async function handleRecordToggle() {
    if (recordingStatus === 'recording' && recorder) {
      const blob = await recorder.stop()
      setRecordingStatus('uploading')
      try {
        await uploadAudio(DEV_USER_ID, blob)
        setRecordingStatus('uploaded')
      } catch {
        setRecordingStatus('error')
      }
      return
    }

    const newRecorder = new VoiceRecorder()
    await newRecorder.start()
    setRecorder(newRecorder)
    setRecordingStatus('recording')
  }

  return (
    <main>
      <h1>Log a session</h1>

      <form onSubmit={handleSubmit}>
        <label>
          Date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
        </label>

        <label>
          Session type
          <select value={sessionType} onChange={(e) => setSessionType(e.target.value as SessionType)}>
            {SESSION_TYPES.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </label>

        <label>
          Duration (min)
          <input
            type="number"
            min={0}
            value={duration}
            onChange={(e) => setDuration(e.target.value)}
          />
        </label>

        <label>
          Effort (1-10)
          <input
            type="number"
            min={1}
            max={10}
            value={effort}
            onChange={(e) => setEffort(e.target.value)}
          />
        </label>

        <label>
          Pain (0-10)
          <input
            type="number"
            min={0}
            max={10}
            value={pain}
            onChange={(e) => setPain(e.target.value)}
          />
        </label>

        <label>
          Notes
          <textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
        </label>

        <button type="submit">Log session</button>
      </form>

      <section>
        <button type="button" onClick={handleRecordToggle}>
          {recordingStatus === 'recording' ? 'Stop recording' : 'Record a voice note'}
        </button>
        {recordingStatus === 'uploading' && <p>Uploading…</p>}
        {recordingStatus === 'uploaded' && (
          <p>Uploaded — it'll show up here once it's transcribed and reviewed.</p>
        )}
        {recordingStatus === 'error' && <p role="alert">Upload failed — try again.</p>}
      </section>

      <section>
        <h2>Recent sessions</h2>
        <ul>
          {sessions.map((session) => (
            <li key={session.session_id}>
              {session.date} — {session.session_type ?? 'untyped'}
              {session.effort != null ? ` — effort ${session.effort}/10` : ''}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
