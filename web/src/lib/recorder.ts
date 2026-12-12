/**
 * Thin wrapper around the browser's MediaRecorder for voice-memo
 * capture. jsdom doesn't implement MediaRecorder/getUserMedia, so
 * tests mock both — see src/test/setup.ts and recorder.test.ts.
 */

export class VoiceRecorder {
  private mediaRecorder: MediaRecorder | null = null
  private chunks: BlobPart[] = []
  private stream: MediaStream | null = null

  async start(): Promise<void> {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    this.chunks = []
    this.mediaRecorder = new MediaRecorder(this.stream)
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
        this.stream?.getTracks().forEach((track) => track.stop())
        resolve(blob)
      }
      this.mediaRecorder.stop()
    })
  }

  get isRecording(): boolean {
    return this.mediaRecorder?.state === 'recording'
  }
}
