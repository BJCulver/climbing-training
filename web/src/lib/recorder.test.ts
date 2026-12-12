import { beforeEach, describe, expect, it } from 'vitest'
import { installMediaMocks, MockMediaRecorder } from '../test/media-mocks'
import { VoiceRecorder } from './recorder'

beforeEach(() => {
  installMediaMocks()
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

    const blob = await recorder.stop()

    expect(blob).toBeInstanceOf(Blob)
    expect(blob.size).toBeGreaterThan(0)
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
})
