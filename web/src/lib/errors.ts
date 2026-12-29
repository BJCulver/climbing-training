/** Errors the app expects, told apart so each gets the right message (see report.ts). */

/** Its message is already written for the person using the app. */
export class UserFacingError extends Error {}

/** Cognito turned the sign-in down. Its message is fit to show, but worth hearing about too. */
export class SignInRefusedError extends Error {}

/** No answer at all: offline, or the server can't be reached. */
export class NetworkError extends UserFacingError {
  constructor(cause: unknown) {
    super("Couldn't reach the server. Check your connection and try again.", { cause })
  }
}

/** The API answered with a failure. `detail` is its own sentence for the user, if it sent one. */
export class ApiError extends Error {
  status: number
  detail: string | null

  constructor(message: string, status: number, detail: string | null) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

/** fetch, except that getting no answer is a NetworkError and not a bare TypeError. */
export async function reach(url: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init)
  } catch (cause) {
    throw new NetworkError(cause)
  }
}
