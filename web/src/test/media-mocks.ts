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

export function installMediaMocks() {
  MockMediaRecorder.instances = []

  vi.stubGlobal('MediaRecorder', MockMediaRecorder)
  vi.stubGlobal('navigator', {
    ...globalThis.navigator,
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue({
        getTracks: () => [{ stop: vi.fn() }],
      } as unknown as MediaStream),
    },
  })
}
