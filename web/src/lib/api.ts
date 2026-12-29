/**
 * Typed client for the FastAPI backend. The API identifies the caller
 * from the Cognito token (API Gateway verifies it), so no call here
 * passes a user id. setTokenSource() is how the login flow provides the
 * token, asked for on every call so an expired one gets renewed; locally the API can run with DEV_AUTH_USER_SUB instead.
 */

import { ApiError, reach } from './errors'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

/** A key into the user's own list of session types (see lib/sessionTypes.ts). */
export type SessionType = string

export interface SessionTypeDef {
  key: SessionType
  label: string
  abbr: string
  tracked: boolean // plan column, and called out when done unplanned
  archived: boolean // hidden from pickers; past sessions still show it
}

export interface SessionCreate {
  date: string
  session_type?: SessionType | null
  extra_types?: SessionType[]
  duration_min?: number | null
  effort?: number | null
  pain?: number | null
  notes?: string | null
}

export type AiStatus = 'none' | 'transcribing' | 'ready_for_review' | 'confirmed' | 'extraction_failed'

export interface Session extends SessionCreate {
  session_id: string
  schedule_week_start: string | null
  extra_types: SessionType[]
  raw_input_text: string | null
  ai_processed: boolean
  ai_status: AiStatus
}

export interface WorkoutEntryInput {
  exercise: string
  metrics: Record<string, number | string>
  rpe?: number | null
  notes?: string | null
}

export interface WorkoutEntry extends WorkoutEntryInput {
  entry_id: string
  date: string
  session_id: string | null
}

export type TargetStatus = 'met' | 'on_track' | 'at_risk' | 'missed' | 'over'
export type WeekStatus = 'met' | 'on_track' | 'behind' | 'missed' | 'over'

export interface PlanTarget {
  session_type: SessionType
  count: number
  max_count: number | null
  description: string
}

export interface TargetProgress {
  session_type: SessionType
  label: string
  target: number
  max_count: number | null
  done: number
  status: TargetStatus
  description: string
}

export interface WeekPlan {
  week: {
    week_start_date: string
    week_end_date: string
    block_template_id: string
    week_number: number
    label: string
    notes: string | null
  }
  block_name: string
  prescription: { targets: PlanTarget[]; progression_rule: string; notes: string }
  adherence: {
    days_left: number
    complete: boolean
    status: WeekStatus
    targets: TargetProgress[]
    unplanned: Partial<Record<SessionType, number>>
    callouts: string[]
  }
}

export interface TestCheckpoint {
  checkpoint_id: string
  planned_date: string
  checkpoint_label: string
  status: 'planned' | 'done'
}

export interface TestResult {
  result_id: string
  checkpoint_id: string
  test_name: string
  result: string | null
  unit: string | null
  notes: string | null
  recorded_date: string | null
}

type TokenSource = () => Promise<string | null>
let getToken: TokenSource = async () => null

export function setTokenSource(source: TokenSource | null): void {
  getToken = source ?? (async () => null)
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init)
  return response.json() as Promise<T>
}

/** The API's reason: a sentence, or for invalid input (422) a list of fields and problems. */
function explanation(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  const first = (Array.isArray(detail) ? detail[0] : null) as { loc?: unknown[]; msg?: string } | null
  const field = first?.loc?.findLast((part) => typeof part === 'string' && part !== 'body')
  if (typeof field !== 'string' || !first?.msg) return null
  return `Check ${field.replaceAll('_', ' ')}: ${first.msg.replace(/^Value error, /, '')}.`
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  const token = await getToken()
  const response = await reach(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  })
  if (response.status === 401) {
    throw new ApiError(
      `${path} failed: 401`,
      401,
      'Your sign-in has expired. Reload the app to sign in again.',
    )
  }
  if (!response.ok) {
    // API Gateway's own errors may not be JSON.
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
    throw new ApiError(
      `${init?.method ?? 'GET'} ${path} failed: ${response.status}`,
      response.status,
      response.status === 429
        ? 'Too many requests just now. Wait a few seconds and try again.'
        : explanation(body?.detail),
    )
  }
  return response
}

const post = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) })

export function getMe(): Promise<{ read_only: boolean }> {
  return request('/me')
}

/** Use reportError() in report.ts, which decides what's worth sending. */
export async function sendClientError(body: {
  where: string
  message: string
  stack: string
}): Promise<void> {
  await send('/client-errors', post(body))
}

export function createSession(body: SessionCreate): Promise<Session> {
  return request<Session>('/sessions', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

export function listSessions(): Promise<Session[]> {
  return request<Session[]>('/sessions')
}

export interface UploadUrlResponse {
  upload_url: string
  s3_key: string
}

export function presignUpload(contentType: string, sessionDate: string): Promise<UploadUrlResponse> {
  return request<UploadUrlResponse>(
    '/uploads/presign',
    post({ content_type: contentType, session_date: sessionDate }),
  )
}

/** Uploads a recorded blob via the presigned URL. Returns the S3 key it landed at. */
export async function uploadAudio(blob: Blob, sessionDate: string): Promise<string> {
  const { upload_url, s3_key } = await presignUpload(blob.type || 'audio/webm', sessionDate)
  const putResponse = await reach(upload_url, {
    method: 'PUT',
    headers: { 'Content-Type': blob.type || 'audio/webm' },
    body: blob,
  })
  if (!putResponse.ok) {
    throw new Error(`Audio upload failed: ${putResponse.status}`)
  }
  return s3_key
}

export const listDrafts = () => request<Session[]>('/sessions?drafts=true')

export const getSessionEntries = (sessionId: string) =>
  request<WorkoutEntry[]>(`/sessions/${sessionId}/workout-entries`)

export interface SessionConfirm {
  session_type: SessionType | null
  extra_types: SessionType[]
  duration_min: number | null
  effort: number | null
  pain: number | null
  notes: string | null
  workout_entries: WorkoutEntryInput[]
}

export const confirmDraft = (sessionId: string, body: SessionConfirm) =>
  request<Session>(`/sessions/${sessionId}/confirm`, post(body))

export async function deleteSession(sessionId: string): Promise<void> {
  await send(`/sessions/${sessionId}`, { method: 'DELETE' })
}

export const updateSession = (sessionId: string, body: SessionCreate) =>
  request<Session>(`/sessions/${sessionId}`, { method: 'PUT', body: JSON.stringify(body) })

/** The API refuses longer ones (MAX_NOTE_LENGTH in api/app/schemas.py). */
export const MAX_NOTE_LENGTH = 20_000

export const createFromNote = (date: string, text: string) =>
  request<Session>('/sessions/from-note', post({ date, text }))

export const createWorkoutEntry = (body: WorkoutEntryInput & { date: string }) =>
  request<WorkoutEntry>('/workout-entries', post(body))

export const listSessionTypes = () => request<SessionTypeDef[]>('/session-types')

export const createSessionType = (body: Pick<SessionTypeDef, 'label' | 'abbr' | 'tracked'>) =>
  request<SessionTypeDef>('/session-types', post(body))

export const updateSessionType = (key: SessionType, changes: Partial<Omit<SessionTypeDef, 'key'>>) =>
  request<SessionTypeDef>(`/session-types/${key}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })

export async function deleteSessionType(key: SessionType): Promise<void> {
  await send(`/session-types/${key}`, { method: 'DELETE' })
}

export const getWeekPlan = (today: string) => request<WeekPlan | null>(`/plan/week?today=${today}`)

export const getUpcomingWeek = (today: string) =>
  request<WeekPlan | null>(`/plan/upcoming?today=${today}`)

export const getAllWeeks = (today: string) => request<WeekPlan[]>(`/plan/weeks?today=${today}`)

export const updateTarget = (
  templateId: string,
  weekNumber: number,
  sessionType: SessionType,
  value: { count: number; max_count: number | null },
) =>
  request<WeekPlan['prescription']>(
    `/plan/templates/${templateId}/weeks/${weekNumber}/targets/${sessionType}`,
    { method: 'PUT', body: JSON.stringify(value) },
  )

export const getPlanHistory = (today: string) =>
  request<WeekPlan[]>(`/plan/history?today=${today}`)

export const listCheckpoints = () => request<TestCheckpoint[]>('/benchmarks/checkpoints')

export const listResults = () => request<TestResult[]>('/benchmarks/results')

export const recordResult = (body: {
  checkpoint_id: string
  test_name: string
  result: string
  unit: string
  recorded_date: string
  notes?: string | null
}) => request<TestResult>('/benchmarks/results', post(body))
