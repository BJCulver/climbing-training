import { HttpResponse, http } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import { server } from '../test/msw-server'
import {
  createFromNote,
  API_BASE_URL,
  createSession,
  listSessions,
  presignUpload,
  setTokenSource,
  uploadAudio,
} from './api'
import { describe as describeError } from './report'

describe('api client', () => {
  afterEach(() => setTokenSource(null))

  it('sends the bearer token once one is set, and none before', async () => {
    const seen: (string | null)[] = []
    server.use(
      http.get(`${API_BASE_URL}/sessions`, ({ request }) => {
        seen.push(request.headers.get('Authorization'))
        return HttpResponse.json([])
      }),
    )

    await listSessions()
    setTokenSource(async () => 'abc.def.ghi')
    await listSessions()

    expect(seen).toEqual([null, 'Bearer abc.def.ghi'])
  })

  it('explains an expired sign-in', async () => {
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json({ message: 'Unauthorized' }, { status: 401 }),
      ),
    )
    await expect(listSessions()).rejects.toMatchObject({ detail: expect.stringMatching(/sign-in has expired/) })
  })

  it('listSessions returns the parsed JSON array', async () => {
    const sessions = await listSessions()
    expect(sessions).toHaveLength(1)
    expect(sessions[0].session_type).toBe('aerobic_arc')
  })

  it('createSession posts the body and returns the created session', async () => {
    const session = await createSession({ date: '2027-01-06', effort: 7 })
    expect(session.session_id).toBe('session-new')
    expect(session.effort).toBe(7)
  })

  it('throws on a non-2xx response, including the status code', async () => {
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json({}, { status: 500 })),
    )
    await expect(listSessions()).rejects.toThrow('500')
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
    const key = await uploadAudio(blob, '2027-01-06')

    expect(key).toBe('uploads/mock-user/2027-01-06/mock.webm')
    expect(putBody).toBeDefined()
  })

  it('uploadAudio surfaces a failed PUT as an error', async () => {
    server.use(
      http.put('https://example-bucket.s3.amazonaws.com/uploads/mock', () =>
        new HttpResponse(null, { status: 403 }),
      ),
    )
    await expect(uploadAudio(new Blob(['x']), '2027-01-06')).rejects.toThrow('403')
  })

  it('presignUpload sends the content type and returns the presigned fields', async () => {
    const result = await presignUpload('audio/webm', '2027-01-06')
    expect(result.s3_key).toContain('uploads/')
    expect(result.upload_url).toContain('s3.amazonaws.com')
  })
})

describe('refusals', () => {
  const refuse = (status: number, body: object) =>
    server.use(http.post(`${API_BASE_URL}/sessions/from-note`, () => HttpResponse.json(body, { status })))
  const send = () => createFromNote('2027-01-06', 'x').catch(describeError)

  it.each([
    [['body', 'effort'], 'Input should be less than or equal to 10', 'Check effort: Input should be less than or equal to 10.'],
    [['body', 'workout_entries', 0, 'rpe'], 'Input should be a valid integer', 'Check rpe: Input should be a valid integer.'],
    [['body', 'max_count'], "Value error, max_count can't be below count", "Check max count: max_count can't be below count."],
  ])('says which field the API refused, and why', async (loc, msg, message) => {
    refuse(422, { detail: [{ loc, msg }] })
    expect(await send()).toBe(message)
  })

  it('says to slow down when API Gateway does', async () => {
    refuse(429, { message: 'Too Many Requests' })
    expect(await send()).toMatch(/^Too many requests just now/)
  })
})

describe('localDate', () => {
  it('formats in local time, not UTC', async () => {
    const { localDate } = await import('./constants')
    expect(localDate(new Date(2027, 0, 6, 23, 30))).toBe('2027-01-06')
  })
})

describe('date formatting', () => {
  it('formats ranges within and across months, in local time', async () => {
    const { formatDay, formatRange } = await import('./constants')
    expect(formatRange('2027-01-04', '2027-01-10')).toBe('Jan 4 – 10')
    expect(formatRange('2026-12-28', '2027-01-03')).toBe('Dec 28 – Jan 3')
    expect(formatDay('2026-12-14')).toBe('Dec 14')
  })
})
