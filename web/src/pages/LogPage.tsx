import { useEffect, useRef, useState } from 'react'
import { DateInput } from '../components/DateInput'
import { MeasurementForm } from '../components/MeasurementForm'
import { SessionDetails } from '../components/SessionDetails'
import { AlsoDidPicker } from '../components/TypePicker'
import {
  createFromNote,
  createSession,
  listSessions,
  MAX_NOTE_LENGTH,
  uploadAudio,
  type Session,
  type SessionType,
} from '../lib/api'
import { NO_DETAILS, detailsForApi } from '../lib/details'
import { VoiceRecorder } from '../lib/recorder'
import { failure } from '../lib/report'
import { pickableTypes, typeLabel, useSessionTypes } from '../lib/sessionTypes'
import { useLogDate } from '../lib/today'

/**
 * Stays mounted once opened (App.tsx), so switching tabs doesn't cost a
 * recording or anything half-typed. `active` is false while another tab shows.
 */
export function LogPage({
  active = true,
  onDraftCreated,
  onRecordingChange,
}: {
  active?: boolean
  onDraftCreated?: () => void
  onRecordingChange?: (recording: boolean) => void
}) {
  const [sessions, setSessions] = useState<Session[]>([])
  const { date, setDate, today } = useLogDate()
  const { types, error: typesError } = useSessionTypes()
  const options = pickableTypes(types)
  // Until one is picked, the first in the list — which can change once the list loads.
  const [pickedType, setSessionType] = useState<SessionType | null>(null)
  const sessionType = pickedType ?? options[0]?.key ?? null
  const [extraTypes, setExtraTypes] = useState<SessionType[]>([])
  const [details, setDetails] = useState(NO_DETAILS)
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [saveError, setSaveError] = useState<string | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [noteStatus, setNoteStatus] = useState<'idle' | 'working' | 'drafted' | 'error'>('idle')
  const [noteError, setNoteError] = useState('')
  const noteExcess = note.length - MAX_NOTE_LENGTH
  const [voiceError, setVoiceError] = useState('')
  // Kept until it's uploaded: a failed upload mustn't cost the recording.
  const [recording, setRecording] = useState<Blob | null>(null)
  const recorder = useRef<VoiceRecorder | null>(null)
  const [recordingStatus, setRecordingStatus] = useState<
    'idle' | 'starting' | 'recording' | 'uploading' | 'uploaded' | 'error'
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
    if (active) refresh()
  }, [active])

  // Signing out is the one way this goes away; don't leave the microphone on.
  useEffect(() => () => recorder.current?.cancel(), [])

  const isRecording = recordingStatus === 'recording'
  useEffect(() => onRecordingChange?.(isRecording), [isRecording, onRecordingChange])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    setSaveStatus('saving')
    setSaveError(null)
    try {
      await createSession({
        date,
        session_type: sessionType,
        extra_types: extraTypes.filter((t) => t !== sessionType),
        ...detailsForApi(details),
      })
    } catch (e) {
      // The form keeps its values, so trying again is one tap.
      setSaveError(`Not saved. ${failure('save session', e)}`)
      setSaveStatus('idle')
      return
    }
    setSaveStatus('saved')
    setExtraTypes([])
    setDetails(NO_DETAILS)
    await refresh()
  }

  async function handleNote(event: React.FormEvent) {
    event.preventDefault()
    setNoteStatus('working')
    try {
      await createFromNote(date || today, note)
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
      await uploadAudio(audio, date || today)
      setRecording(null)
      setRecordingStatus('uploaded')
    } catch (e) {
      setVoiceError(`Not uploaded. ${failure('upload voice note', e)}`)
      setRecordingStatus('error')
    }
  }

  async function startRecording() {
    setRecordingStatus('starting')
    const next = new VoiceRecorder()
    recorder.current = next
    try {
      await next.start()
    } catch (e) {
      setVoiceError(failure('start recording', e))
      setRecordingStatus('error')
      return
    }
    setRecording(null)
    setRecordingStatus('recording')
  }

  async function stopRecording(current: VoiceRecorder) {
    setRecordingStatus('uploading')
    let audio: Blob
    try {
      audio = await current.stop()
    } catch (e) {
      setVoiceError(failure('stop recording', e))
      setRecordingStatus('error')
      return
    }
    setRecording(audio)
    await upload(audio)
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
          <DateInput value={date} onChange={setDate} />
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

        <SessionDetails value={details} onChange={setDetails} />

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
          {noteExcess > 0 && (
            <p role="alert">
              That's {noteExcess.toLocaleString('en-US')} characters over the{' '}
              {MAX_NOTE_LENGTH.toLocaleString('en-US')} limit. Nothing is cut off, so split it into two
              notes.
            </p>
          )}
          <button
            type="submit"
            disabled={!note.trim() || noteExcess > 0 || noteStatus === 'working'}
          >
            Turn into a draft
          </button>
        </form>
        {noteStatus === 'working' && <p>Reading your note…</p>}
        {noteStatus === 'drafted' && <p>Draft ready — check it in Review.</p>}
        {noteStatus === 'error' && <p role="alert">{noteError}</p>}

        {isRecording ? (
          <button
            type="button"
            onClick={() => recorder.current && stopRecording(recorder.current)}
          >
            Stop recording
          </button>
        ) : (
          <button
            type="button"
            disabled={recordingStatus === 'starting' || recordingStatus === 'uploading'}
            onClick={startRecording}
          >
            Record a voice note
          </button>
        )}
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
