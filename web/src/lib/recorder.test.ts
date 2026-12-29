import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installMediaMocks, MockMediaRecorder } from '../test/media-mocks'
import { VoiceRecorder } from './recorder'

let microphoneOff: ReturnType<typeof installMediaMocks>

beforeEach(() => {
  microphoneOff = installMediaMocks()
})

describe('VoiceRecorder', () => {
  it('is not recording before start()', () => {
    const recorder = new VoiceRecorder()
    expect(recorder.isRecording).toBe(false)
  })

  it('requests the mic and becomes recording on start()', async () => {
    const recorder = new VoiceRecorder()
    await recorder.start()

    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledWith({ audio: true })
    expect(recorder.isRecording).toBe(true)
  })

  it('stop() returns a blob of the captured audio and releases the mic', async () => {
    const recorder = new VoiceRecorder()
    await recorder.start()
    expect(microphoneOff).not.toHaveBeenCalled()

    const blob = await recorder.stop()

    expect(blob).toBeInstanceOf(Blob)
    expect(blob.size).toBeGreaterThan(0)
    expect(microphoneOff).toHaveBeenCalled()
    expect(recorder.isRecording).toBe(false)
  })

  it('stop() without start() rejects instead of throwing synchronously', async () => {
    const recorder = new VoiceRecorder()
    await expect(recorder.stop()).rejects.toThrow('start() must be called before stop()')
  })

  it('a new recorder instance is used per start()', async () => {
    const recorder = new VoiceRecorder()
    await recorder.start()
    expect(MockMediaRecorder.instances).toHaveLength(1)
  })

  it.each([
    [new DOMException('', 'NotFoundError'), /couldn't find a microphone/i],
    [new DOMException('', 'NotReadableError'), /another app/i],
  ])('says what is wrong with the microphone', async (error, message) => {
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValueOnce(error)
    await expect(new VoiceRecorder().start()).rejects.toThrow(message)
  })

  it("passes on microphone errors it doesn't know", async () => {
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValueOnce(new Error('odd'))
    await expect(new VoiceRecorder().start()).rejects.toThrow('odd')
  })

  it("says so when the browser can't record", async () => {
    vi.stubGlobal('MediaRecorder', undefined)
    await expect(new VoiceRecorder().start()).rejects.toThrow(/can't record audio/)
  })

  it('turns the microphone off if recording fails to start', async () => {
    const stop = vi.fn()
    vi.mocked(navigator.mediaDevices.getUserMedia).mockResolvedValueOnce({
      getTracks: () => [{ stop }],
    } as unknown as MediaStream)
    vi.stubGlobal(
      'MediaRecorder',
      class {
        constructor() {
          throw new Error('no codec')
        }
      },
    )
    await expect(new VoiceRecorder().start()).rejects.toThrow('no codec')
    expect(stop).toHaveBeenCalled()
  })

  it('does not hand over an empty recording', async () => {
    const recorder = new VoiceRecorder()
    await recorder.start()
    MockMediaRecorder.instances[0].ondataavailable = null
    await expect(recorder.stop()).rejects.toThrow(/nothing was recorded/i)
  })

  it('cancel() turns the microphone off', async () => {
    const recorder = new VoiceRecorder()
    await recorder.start()
    recorder.cancel()
    expect(recorder.isRecording).toBe(false)
    expect(microphoneOff).toHaveBeenCalled()
  })

  it('does not start recording if cancelled while the browser asks for permission', async () => {
    const recorder = new VoiceRecorder()
    const starting = recorder.start()
    recorder.cancel()
    await starting
    expect(MockMediaRecorder.instances).toHaveLength(0)
    expect(microphoneOff).toHaveBeenCalled()
  })
})
