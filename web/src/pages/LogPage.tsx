import { useEffect, useState } from 'react'
import { AlsoDidPicker } from '../components/TypePicker'
import { MeasurementForm } from '../components/MeasurementForm'
import {
  createFromNote,
  createSession,
  listSessions,
  uploadAudio,
  type Session,
  type SessionType,
} from '../lib/api'
import { localDate } from '../lib/constants'
import { VoiceRecorder } from '../lib/recorder'
import { failure } from '../lib/report'
import { pickableTypes, typeLabel, useSessionTypes } from '../lib/sessionTypes'

export function LogPage({ onDraftCreated }: { onDraftCreated?: () => void }) {
  const [sessions, setSessions] = useState<Session[]>([])
  // Local date, not toISOString() (UTC) — an evening session would default to tomorrow.
  const [date, setDate] = useState(localDate)
  const { types, error: typesError } = useSessionTypes()
  const options = pickableTypes(types)
  // Until one is picked, the first in the list — which can change once the list loads.
  const [pickedType, setSessionType] = useState<SessionType | null>(null)
  const sessionType = pickedType ?? options[0]?.key ?? null
  const [extraTypes, setExtraTypes] = useState<SessionType[]>([])
  const [duration, setDuration] = useState('')
  const [effort, setEffort] = useState('')
  const [pain, setPain] = useState('')
  const [notes, setNotes] = useState('')
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [saveError, setSaveError] = useState<string | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [noteStatus, setNoteStatus] = useState<'idle' | 'working' | 'drafted' | 'error'>('idle')
  const [noteError, setNoteError] = useState('')
  const [voiceError, setVoiceError] = useState('')
  // Kept until it's uploaded: a failed upload mustn't cost the recording.
  const [recording, setRecording] = useState<Blob | null>(null)
  const [recorder, setRecorder] = useState<VoiceRecorder | null>(null)
  const [recordingStatus, setRecordingStatus] = useState<
    'idle' | 'recording' | 'uploading' | 'uploaded' | 'error'
  >('idle')

  async function refresh() {
    try {
      setSessions(await listSessions())
      setListError(null)
    } catch (e) {
      setListError(failure('load recent sessions', e))
    }
  }

  useEffect(() => {
    refresh()
  }, [])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    setSaveStatus('saving')
    setSaveError(null)
    try {
      await createSession({
        date,
        session_type: sessionType,
        extra_types: extraTypes.filter((t) => t !== sessionType),
        duration_min: duration ? Number(duration) : null,
        effort: effort ? Number(effort) : null,
        pain: pain ? Number(pain) : null,
        notes: notes || null,
      })
    } catch (e) {
      // The form keeps its values, so trying again is one tap.
      setSaveError(`Not saved. ${failure('save session', e)}`)
      setSaveStatus('idle')
      return
    }
    setSaveStatus('saved')
    setExtraTypes([])
    setDuration('')
    setEffort('')
    setPain('')
    setNotes('')
    await refresh()
  }

  async function handleNote(event: React.FormEvent) {
    event.preventDefault()
    setNoteStatus('working')
    try {
      await createFromNote(date, note)
      setNote('')
      setNoteStatus('drafted')
      onDraftCreated?.()
    } catch (e) {
      setNoteError(`No draft made. ${failure('read note', e)}`)
      setNoteStatus('error')
    }
  }

  async function upload(audio: Blob) {
    setRecordingStatus('uploading')
    try {
      await uploadAudio(audio, date)
      setRecording(null)
      setRecordingStatus('uploaded')
    } catch (e) {
      setVoiceError(`Not uploaded. ${failure('upload voice note', e)}`)
      setRecordingStatus('error')
    }
  }

  async function handleRecordToggle() {
    if (recordingStatus === 'recording' && recorder) {
      let audio: Blob
      try {
        audio = await recorder.stop()
      } catch (e) {
        setVoiceError(failure('stop recording', e))
        setRecordingStatus('error')
        return
      }
      setRecording(audio)
      await upload(audio)
      return
    }

    const newRecorder = new VoiceRecorder()
    try {
      await newRecorder.start()
    } catch (e) {
      setVoiceError(failure('start recording', e))
      setRecordingStatus('error')
      return
    }
    setRecording(null)
    setRecorder(newRecorder)
    setRecordingStatus('recording')
  }

  return (
    <main>
      <h1>Log a session</h1>
      {typesError && (
        <p role="alert">Couldn't load your session types, so this shows the standard ones. {typesError}</p>
      )}

      <form onSubmit={handleSubmit} aria-label="Log a session">
        <label>
          Date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
        </label>

        <label>
          Session type
          <select value={sessionType ?? ''} onChange={(e) => setSessionType(e.target.value)}>
            {options.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
        </label>

        <AlsoDidPicker primary={sessionType} value={extraTypes} onChange={setExtraTypes} />

        <label>
          Duration (min)
          <input type="number" min={0} value={duration} onChange={(e) => setDuration(e.target.value)} />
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

        <button type="submit" disabled={saveStatus === 'saving'}>
          Log session
        </button>
        {saveStatus === 'saved' && <p role="status">Session logged.</p>}
        {saveError && <p role="alert">{saveError}</p>}
      </form>

      <section aria-label="Quick capture">
        <h2>Or just tell it what you did</h2>
        <form onSubmit={handleNote} aria-label="Paste a note">
          <label>
            Note
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="e.g. 40 min ARC on the footboard, then prehab. Wrist felt fine."
            />
          </label>
          <button type="submit" disabled={!note.trim() || noteStatus === 'working'}>
            Turn into a draft
          </button>
        </form>
        {noteStatus === 'working' && <p>Reading your note…</p>}
        {noteStatus === 'drafted' && <p>Draft ready — check it in Review.</p>}
        {noteStatus === 'error' && <p role="alert">{noteError}</p>}

        <button type="button" onClick={handleRecordToggle}>
          {recordingStatus === 'recording' ? 'Stop recording' : 'Record a voice note'}
        </button>
        {recordingStatus === 'uploading' && <p>Uploading…</p>}
        {recordingStatus === 'uploaded' && (
          <p>Uploaded — it'll appear in Review once it's transcribed.</p>
        )}
        {recordingStatus === 'error' && <p role="alert">{voiceError}</p>}
        {recordingStatus === 'error' && recording && (
          <button type="button" onClick={() => upload(recording)}>
            Upload it again
          </button>
        )}
      </section>

      <MeasurementForm />

      <section>
        <h2>Recent sessions</h2>
        {listError && <p>Couldn't load recent sessions. {listError}</p>}
        <ul>
          {sessions.map((session) => (
            <li key={session.session_id}>
              {session.date} — {typeLabel(types, session.session_type)}
              {session.extra_types.length > 0 &&
                ` + ${session.extra_types.map((k) => typeLabel(types, k)).join(', ')}`}
              {session.effort != null ? ` — effort ${session.effort}/10` : ''}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
