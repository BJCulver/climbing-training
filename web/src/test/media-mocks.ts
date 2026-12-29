import { vi } from 'vitest'

/**
 * jsdom implements neither MediaRecorder nor getUserMedia. This mock
 * is just real enough to drive VoiceRecorder's start/stop lifecycle
 * and emit one chunk of fake audio data.
 */
export class MockMediaRecorder {
  static instances: MockMediaRecorder[] = []

  state: 'inactive' | 'recording' = 'inactive'
  mimeType = 'audio/webm'
  ondataavailable: ((event: BlobEvent) => void) | null = null
  onstop: (() => void) | null = null

  stream: MediaStream

  constructor(stream: MediaStream) {
    this.stream = stream
    MockMediaRecorder.instances.push(this)
  }

  start() {
    this.state = 'recording'
  }

  stop() {
    this.state = 'inactive'
    this.ondataavailable?.({ data: new Blob(['fake audio']) } as BlobEvent)
    this.onstop?.()
  }
}

/** The app was put away and reopened, as phones do. */
export function reopenApp() {
  document.dispatchEvent(new Event('visibilitychange'))
}

/** Returns a spy that's called when the microphone is turned off. */
export function installMediaMocks() {
  const microphoneOff = vi.fn()
  MockMediaRecorder.instances = []

  vi.stubGlobal('MediaRecorder', MockMediaRecorder)
  vi.stubGlobal('navigator', {
    ...globalThis.navigator,
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue({
        getTracks: () => [{ stop: microphoneOff }],
      } as unknown as MediaStream),
    },
  })
  return microphoneOff
}
