/**
 * What happens to an error: the person gets a message that's true, and a bug
 * gets sent to CloudWatch (through the API's /client-errors), which emails.
 */

import { sendClientError } from './api'
import { ApiError, SignInRefusedError, UserFacingError } from './errors'

/** What to tell the person. */
export function describe(error: unknown): string {
  if (error instanceof UserFacingError || error instanceof SignInRefusedError) return error.message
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

type Report = Parameters<typeof sendClientError>[0]

// Reports need a sign-in, so one from before that (or while offline) waits here.
const UNSENT_KEY = 'climbing.unsent-errors'
const MAX_UNSENT = 5 // what API Gateway accepts at once

function loadUnsent(): Report[] {
  try {
    return JSON.parse(localStorage.getItem(UNSENT_KEY) ?? '[]') as Report[]
  } catch (error) {
    console.error("Couldn't read the saved error reports:", error)
    return []
  }
}

function deliver(report: Report): void {
  // Only the console from here on: reporting a failure to report would loop.
  sendClientError(report)
    .catch((error) => {
      console.error("Couldn't send an error report, so it's saved for later:", error)
      localStorage.setItem(UNSENT_KEY, JSON.stringify([...loadUnsent(), report].slice(0, MAX_UNSENT)))
    })
    .catch((error) => console.error("Couldn't save it either:", error))
}

/** Call once signed in. Any that fail again are saved again. */
export function sendSavedReports(): void {
  const unsent = loadUnsent()
  localStorage.removeItem(UNSENT_KEY)
  unsent.forEach(deliver)
}

export function reportError(where: string, error: unknown): void {
  if (isExpected(error)) return
  console.error(`${where}:`, error)

  const { message, stack } = error instanceof Error ? error : { message: String(error), stack: '' }
  const key = `${where}: ${message}`
  if (reported.has(key) || reported.size >= MAX_REPORTS) return
  reported.add(key)
  deliver({
    // The time too, since a saved one can arrive much later.
    where: `${where.slice(0, 70)} at ${new Date().toISOString()}`,
    message: message.slice(0, 500),
    stack: (stack ?? '').slice(0, 4000),
  })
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
