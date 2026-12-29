/**
 * What happens to an error: the person gets a message that's true, and a bug
 * gets sent to CloudWatch (through the API's /client-errors), which emails.
 */

import { sendClientError } from './api'
import { ApiError, UserFacingError } from './errors'

/** What to tell the person. */
export function describe(error: unknown): string {
  if (error instanceof UserFacingError) return error.message
  if (error instanceof ApiError && error.detail) return error.detail
  if (error instanceof ApiError && error.status >= 500) {
    return 'The server had a problem. Try again in a minute.'
  }
  return 'Something went wrong in the app. Reloading it may help.'
}

/** Not bugs in the web app: being offline, a refusal the API explained, a server error it logged. */
const isExpected = (error: unknown) =>
  error instanceof UserFacingError ||
  (error instanceof ApiError && (error.detail !== null || error.status >= 500))

// One broken render can fail over and over; a handful of reports is enough.
const MAX_REPORTS = 10
const reported = new Set<string>()

export function reportError(where: string, error: unknown): void {
  if (isExpected(error)) return
  console.error(`${where}:`, error)

  const { message, stack } = error instanceof Error ? error : { message: String(error), stack: '' }
  const key = `${where}: ${message}`
  if (reported.has(key) || reported.size >= MAX_REPORTS) return
  reported.add(key)
  sendClientError({
    where: where.slice(0, 100),
    message: message.slice(0, 500),
    stack: (stack ?? '').slice(0, 4000),
  }).catch((e) => console.error("Couldn't report that error:", e)) // reporting this would loop
}

/** For a catch block: reports the error if it's a bug, and returns what to tell the person. */
export function failure(where: string, error: unknown): string {
  reportError(where, error)
  return describe(error)
}

/** Catches what no catch block did. */
export function reportUncaughtErrors(): void {
  window.addEventListener('error', (e) => reportError('uncaught error', e.error ?? e.message))
  window.addEventListener('unhandledrejection', (e) => reportError('unhandled rejection', e.reason))
}
