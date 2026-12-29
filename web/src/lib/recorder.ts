/**
 * Thin wrapper around the browser's MediaRecorder for voice-memo
 * capture. jsdom doesn't implement MediaRecorder/getUserMedia, so
 * tests mock both — see src/test/setup.ts and recorder.test.ts.
 */

import { UserFacingError } from './errors'

/** What the browser calls each problem, and what the person can do about it. */
const MICROPHONE_PROBLEMS: Record<string, string> = {
  NotAllowedError: "Couldn't use the microphone. Allow it for this app, then try again.",
  SecurityError: "Couldn't use the microphone. Allow it for this app, then try again.",
  NotFoundError: "Couldn't find a microphone on this device.",
  NotReadableError: "Couldn't use the microphone. Another app may be using it.",
  AbortError: "Couldn't use the microphone. Another app may be using it.",
}

async function openMicrophone(): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    throw new UserFacingError("This browser can't record audio. Type a note instead.")
  }
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch (error) {
    const problem = error instanceof DOMException && MICROPHONE_PROBLEMS[error.name]
    if (problem) throw new UserFacingError(problem, { cause: error })
    throw error
  }
}

export class VoiceRecorder {
  private mediaRecorder: MediaRecorder | null = null
  private chunks: BlobPart[] = []
  private stream: MediaStream | null = null
  private cancelled = false

  async start(): Promise<void> {
    this.stream = await openMicrophone()
    if (this.cancelled) return this.releaseMicrophone() // while the browser was asking permission
    this.chunks = []
    try {
      this.mediaRecorder = new MediaRecorder(this.stream)
    } catch (error) {
      this.releaseMicrophone()
      throw error
    }
    this.mediaRecorder.ondataavailable = (event: BlobEvent) => {
      if (event.data.size > 0) {
        this.chunks.push(event.data)
      }
    }
    this.mediaRecorder.start()
  }

  /** Stops recording and returns the captured audio as a single blob. */
  stop(): Promise<Blob> {
    return new Promise((resolve, reject) => {
      if (!this.mediaRecorder) {
        reject(new Error('start() must be called before stop()'))
        return
      }
      this.mediaRecorder.onstop = () => {
        const mimeType = this.mediaRecorder?.mimeType || 'audio/webm'
        const blob = new Blob(this.chunks, { type: mimeType })
        this.releaseMicrophone()
        if (blob.size > 0) resolve(blob)
        else reject(new UserFacingError('Nothing was recorded. Try again.'))
      }
      this.mediaRecorder.stop()
    })
  }

  /** Throws the recording away and turns the microphone off. */
  cancel(): void {
    this.cancelled = true
    if (this.mediaRecorder?.state === 'recording') {
      this.mediaRecorder.onstop = null
      this.mediaRecorder.stop()
    }
    this.releaseMicrophone()
  }

  private releaseMicrophone(): void {
    this.stream?.getTracks().forEach((track) => track.stop())
  }

  get isRecording(): boolean {
    return this.mediaRecorder?.state === 'recording'
  }
}
