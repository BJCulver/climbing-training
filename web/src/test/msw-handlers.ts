import { http, HttpResponse } from 'msw'
import { API_BASE_URL } from '../lib/api'

export const sampleSession = {
  session_id: 'session-1',
  date: '2027-01-06',
  schedule_week_start: '2027-01-04',
  session_type: 'aerobic_arc',
  duration_min: 30,
  effort: 4,
  pain: 0,
  notes: null,
  ai_processed: false,
  ai_status: 'none',
}

export const handlers = [
  http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json([sampleSession])),
  http.post(`${API_BASE_URL}/sessions`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>
    return HttpResponse.json(
      { ...sampleSession, ...body, session_id: 'session-new' },
      { status: 201 },
    )
  }),
  http.post(`${API_BASE_URL}/uploads/presign`, () =>
    HttpResponse.json({
      upload_url: 'https://example-bucket.s3.amazonaws.com/uploads/mock',
      s3_key: 'uploads/mock-user/2027-01-06/mock.webm',
    }),
  ),
  http.put('https://example-bucket.s3.amazonaws.com/uploads/mock', () =>
    HttpResponse.json(null, { status: 200 }),
  ),
]
