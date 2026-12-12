import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { server } from '../test/msw-server'
import { API_BASE_URL, createSession, listSessions, presignUpload, uploadAudio } from './api'

describe('api client', () => {
  it('listSessions returns the parsed JSON array', async () => {
    const sessions = await listSessions('user-1')
    expect(sessions).toHaveLength(1)
    expect(sessions[0].session_type).toBe('aerobic_arc')
  })

  it('createSession posts the body and returns the created session', async () => {
    const session = await createSession('user-1', { date: '2027-01-06', effort: 7 })
    expect(session.session_id).toBe('session-new')
    expect(session.effort).toBe(7)
  })

  it('throws on a non-2xx response, including the status code', async () => {
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json({}, { status: 500 })),
    )
    await expect(listSessions('user-1')).rejects.toThrow('500')
  })

  it('uploadAudio presigns then PUTs the blob to the returned URL', async () => {
    let putBody: unknown
    server.use(
      http.put('https://example-bucket.s3.amazonaws.com/uploads/mock', async ({ request }) => {
        putBody = await request.arrayBuffer()
        return new HttpResponse(null, { status: 200 })
      }),
    )

    const blob = new Blob(['fake audio'], { type: 'audio/webm' })
    const key = await uploadAudio('user-1', blob)

    expect(key).toBe('uploads/mock-user/2027-01-06/mock.webm')
    expect(putBody).toBeDefined()
  })

  it('uploadAudio surfaces a failed PUT as an error', async () => {
    server.use(
      http.put('https://example-bucket.s3.amazonaws.com/uploads/mock', () =>
        new HttpResponse(null, { status: 403 }),
      ),
    )
    await expect(uploadAudio('user-1', new Blob(['x']))).rejects.toThrow('403')
  })

  it('presignUpload sends the content type and returns the presigned fields', async () => {
    const result = await presignUpload('user-1', 'audio/webm')
    expect(result.s3_key).toContain('uploads/')
    expect(result.upload_url).toContain('s3.amazonaws.com')
  })
})
