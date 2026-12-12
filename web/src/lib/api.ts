/**
 * Typed client for the FastAPI backend. No auth wiring yet — the API
 * itself still takes user_id as a query param (see api/README.md's
 * "Known gaps"); this client mirrors that until the Cognito JWT flow
 * replaces it, at which point only this file and the API's dependency
 * need to change, not every call site.
 */

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

export type SessionType =
  | 'aerobic_arc'
  | 'rope_day'
  | 'limit_boulder'
  | 'strength_board'
  | 'power_endurance'
  | 'fingerboard'
  | 'prehab'
  | 'rest'
  | 'other'

export interface SessionCreate {
  date: string
  session_type?: SessionType | null
  duration_min?: number | null
  effort?: number | null
  pain?: number | null
  notes?: string | null
}

export interface Session extends SessionCreate {
  session_id: string
  schedule_week_start: string | null
  ai_processed: boolean
  ai_status: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    throw new Error(`${init?.method ?? 'GET'} ${path} failed: ${response.status}`)
  }
  return response.json() as Promise<T>
}

export function createSession(userId: string, body: SessionCreate): Promise<Session> {
  return request<Session>(`/sessions?user_id=${userId}`, {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

export function listSessions(userId: string): Promise<Session[]> {
  return request<Session[]>(`/sessions?user_id=${userId}`)
}

export interface UploadUrlResponse {
  upload_url: string
  s3_key: string
}

export function presignUpload(
  userId: string,
  contentType: string,
): Promise<UploadUrlResponse> {
  return request<UploadUrlResponse>(`/uploads/presign?user_id=${userId}`, {
    method: 'POST',
    body: JSON.stringify({ content_type: contentType }),
  })
}

/** Uploads a recorded blob via the presigned URL. Returns the S3 key it landed at. */
export async function uploadAudio(userId: string, blob: Blob): Promise<string> {
  const { upload_url, s3_key } = await presignUpload(userId, blob.type || 'audio/webm')
  const putResponse = await fetch(upload_url, {
    method: 'PUT',
    headers: { 'Content-Type': blob.type || 'audio/webm' },
    body: blob,
  })
  if (!putResponse.ok) {
    throw new Error(`Audio upload failed: ${putResponse.status}`)
  }
  return s3_key
}
