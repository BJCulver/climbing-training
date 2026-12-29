import { http, HttpResponse } from 'msw'
import { API_BASE_URL, type Session, type WeekPlan } from '../lib/api'
import { DEFAULT_SESSION_TYPES } from '../lib/sessionTypes'

export const sampleSession: Session = {
  session_id: 'session-1',
  date: '2027-01-06',
  schedule_week_start: '2027-01-04',
  session_type: 'aerobic_arc',
  extra_types: [],
  duration_min: 30,
  effort: 4,
  pain: 0,
  notes: null,
  raw_input_text: null,
  ai_processed: false,
  ai_status: 'none',
}

export const sampleDraft: Session = {
  ...sampleSession,
  session_id: 'draft-1',
  session_type: 'limit_boulder',
  raw_input_text: 'did limit boulders, felt like an 8',
  ai_processed: true,
  ai_status: 'ready_for_review',
  effort: 8,
}

export const sampleWeek: WeekPlan = {
  week: {
    week_start_date: '2027-01-04',
    week_end_date: '2027-01-10',
    block_template_id: 'tmpl-base',
    week_number: 2,
    label: 'Aerobic Base - Wk2 (Cycle 1)',
    notes: null,
  },
  block_name: 'Aerobic Base',
  prescription: {
    targets: [],
    progression_rule: 'ARC duration up ~5 min/week.',
    notes: 'Flash 1-2 new routes.',
  },
  adherence: {
    days_left: 1,
    complete: false,
    status: 'behind',
    targets: [
      {
        session_type: 'prehab',
        label: 'prehab',
        target: 2,
        max_count: null,
        done: 0,
        status: 'at_risk',
        description: '15-20 min wrist + shoulder',
      },
      {
        session_type: 'limit_boulder',
        label: 'limit boulder',
        target: 1,
        max_count: 2,
        done: 1,
        status: 'met',
        description: '',
      },
    ],
    unplanned: {},
    callouts: ['2 more prehab needed, only 1 day left'],
  },
}

const pastWeek: WeekPlan = {
  ...sampleWeek,
  week: { ...sampleWeek.week, week_start_date: '2026-12-28', week_end_date: '2027-01-03', week_number: 1, label: 'Aerobic Base - Wk1 (Cycle 1)' },
  adherence: { ...sampleWeek.adherence, status: 'missed', callouts: ['Missed prehab: 0/2'] },
}

export const handlers = [
  http.post(`${API_BASE_URL}/client-errors`, () => new HttpResponse(null, { status: 204 })),
  http.get(`${API_BASE_URL}/me`, () => HttpResponse.json({ read_only: false })),
  http.get(`${API_BASE_URL}/session-types`, () => HttpResponse.json(DEFAULT_SESSION_TYPES)),
  http.get(`${API_BASE_URL}/sessions`, ({ request }) => {
    const drafts = new URL(request.url).searchParams.get('drafts') === 'true'
    return HttpResponse.json(drafts ? [sampleDraft] : [sampleSession])
  }),
  http.post(`${API_BASE_URL}/sessions`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>
    return HttpResponse.json({ ...sampleSession, ...body, session_id: 'session-new' }, { status: 201 })
  }),
  http.post(`${API_BASE_URL}/sessions/from-note`, async ({ request }) => {
    const body = (await request.json()) as { text: string }
    return HttpResponse.json({ ...sampleDraft, raw_input_text: body.text }, { status: 201 })
  }),
  http.get(`${API_BASE_URL}/sessions/:id/workout-entries`, () =>
    HttpResponse.json([
      {
        entry_id: 'e1',
        date: '2027-01-06',
        session_id: 'draft-1',
        exercise: 'limit boulder',
        metrics: { top_grade: 'V5', attempts: 4 },
        rpe: null,
        notes: null,
      },
    ]),
  ),
  http.post(`${API_BASE_URL}/sessions/:id/confirm`, () =>
    HttpResponse.json({ ...sampleDraft, ai_status: 'confirmed' }),
  ),
  http.delete(`${API_BASE_URL}/sessions/:id`, () => new HttpResponse(null, { status: 204 })),
  http.post(`${API_BASE_URL}/workout-entries`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>
    return HttpResponse.json({ entry_id: 'e-new', session_id: null, ...body }, { status: 201 })
  }),
  http.get(`${API_BASE_URL}/plan/week`, () => HttpResponse.json(sampleWeek)),
  http.get(`${API_BASE_URL}/plan/weeks`, () => HttpResponse.json([pastWeek, sampleWeek])),
  http.get(`${API_BASE_URL}/plan/upcoming`, () => HttpResponse.json(null)),
  http.get(`${API_BASE_URL}/plan/history`, () => HttpResponse.json([sampleWeek, pastWeek])),
  http.get(`${API_BASE_URL}/benchmarks/checkpoints`, () =>
    HttpResponse.json([
      { checkpoint_id: 'cp1', cycle_id: 'c', planned_date: '2020-01-01', checkpoint_label: 'Baseline', status: 'done' },
      { checkpoint_id: 'cp2', cycle_id: 'c', planned_date: '2099-01-31', checkpoint_label: 'End Base', status: 'planned' },
    ]),
  ),
  http.get(`${API_BASE_URL}/benchmarks/results`, () =>
    HttpResponse.json([
      {
        result_id: 'r1',
        checkpoint_id: 'cp1',
        test_name: 'Bodyweight',
        result: '152',
        unit: 'lb',
        notes: null,
        recorded_date: '2026-12-28',
      },
    ]),
  ),
  http.post(`${API_BASE_URL}/benchmarks/results`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>
    return HttpResponse.json({ result_id: 'r-new', notes: null, ...body }, { status: 201 })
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
