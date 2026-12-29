/**
 * Cognito Hosted UI login via OAuth2 Authorization Code + PKCE — the
 * standard flow for a public client (no client secret in the browser).
 *
 * login() stashes a random verifier + state and redirects to Cognito.
 * Cognito redirects back to /callback?code=...&state=..., and
 * completeLogin() checks state and trades the code + verifier for tokens.
 * getAccessToken() refreshes transparently when the token is near expiry.
 *
 * Tokens live in localStorage so the PWA stays signed in between visits.
 * That's the usual SPA tradeoff: readable by any script on the page, so
 * it relies on the app not having an XSS hole.
 */

import { reach, SignInRefusedError, UserFacingError } from './errors'

export interface AuthConfig {
  domain: string // e.g. https://climbing-app-dev-bjculver.auth.us-east-1.amazoncognito.com
  clientId: string
  redirectUri: string
  logoutUri: string
}

interface StoredTokens {
  accessToken: string
  refreshToken?: string
  expiresAt: number // epoch ms
}

const TOKENS_KEY = 'climbing.auth.tokens'
const PENDING_KEY = 'climbing.auth.pending'
const REFRESH_MARGIN_MS = 60_000

export function configFromEnv(): AuthConfig {
  const origin = window.location.origin
  return {
    domain: import.meta.env.VITE_COGNITO_DOMAIN ?? '',
    clientId: import.meta.env.VITE_COGNITO_CLIENT_ID ?? '',
    redirectUri: `${origin}/callback`,
    logoutUri: `${origin}/`,
  }
}

function base64Url(bytes: Uint8Array): string {
  let binary = ''
  bytes.forEach((b) => (binary += String.fromCharCode(b)))
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function randomString(byteLength = 32): string {
  return base64Url(crypto.getRandomValues(new Uint8Array(byteLength)))
}

export async function pkceChallenge(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier))
  return base64Url(new Uint8Array(digest))
}

export async function login(
  config: AuthConfig,
  navigate: (url: string) => void = (url) => window.location.assign(url),
): Promise<void> {
  const verifier = randomString()
  const state = randomString(16)
  sessionStorage.setItem(PENDING_KEY, JSON.stringify({ verifier, state }))

  const params = new URLSearchParams({
    response_type: 'code',
    client_id: config.clientId,
    redirect_uri: config.redirectUri,
    scope: 'openid email profile',
    state,
    code_challenge: await pkceChallenge(verifier),
    code_challenge_method: 'S256',
  })
  navigate(`${config.domain}/oauth2/authorize?${params}`)
}

/** Cognito answered and said no, as opposed to being unreachable. */
class TokenRejectedError extends Error {}

async function tokenRequest(config: AuthConfig, body: Record<string, string>): Promise<StoredTokens> {
  const response = await reach(`${config.domain}/oauth2/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ client_id: config.clientId, ...body }),
  })
  if (!response.ok) {
    const message = `Token request failed: ${response.status}`
    const rejected = response.status === 400 || response.status === 401
    throw rejected ? new TokenRejectedError(message) : new Error(message)
  }
  const json = (await response.json()) as {
    access_token: string
    refresh_token?: string
    expires_in: number
  }
  return {
    accessToken: json.access_token,
    refreshToken: json.refresh_token,
    expiresAt: Date.now() + json.expires_in * 1000,
  }
}

function saveTokens(tokens: StoredTokens): void {
  localStorage.setItem(TOKENS_KEY, JSON.stringify(tokens))
}

function loadTokens(): StoredTokens | null {
  const raw = localStorage.getItem(TOKENS_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw) as StoredTokens
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error
    // Unreadable, so signing in again is the only way out.
    localStorage.removeItem(TOKENS_KEY)
    return null
  }
}

// One exchange per callback URL. React StrictMode (dev) runs effects twice;
// without this the second run finds the one-time state already consumed and
// reports a bogus failure even though the first run signed you in.
const inFlightLogins = new Map<string, Promise<void>>()

/** Handles Cognito's redirect back. Throws on a state mismatch or a failed exchange. */
export function completeLogin(config: AuthConfig, callbackUrl: string): Promise<void> {
  let pending = inFlightLogins.get(callbackUrl)
  if (!pending) {
    pending = exchangeCallback(config, callbackUrl)
    inFlightLogins.set(callbackUrl, pending)
  }
  return pending
}

async function exchangeCallback(config: AuthConfig, callbackUrl: string): Promise<void> {
  const url = new URL(callbackUrl)
  const cognitoError = url.searchParams.get('error')
  if (cognitoError) {
    throw new SignInRefusedError(url.searchParams.get('error_description') ?? cognitoError)
  }
  const code = url.searchParams.get('code')
  const state = url.searchParams.get('state')
  const pendingRaw = sessionStorage.getItem(PENDING_KEY)
  sessionStorage.removeItem(PENDING_KEY)

  if (!code || !state || !pendingRaw) {
    throw new UserFacingError('This sign-in link is no longer valid. Sign in again.')
  }
  const pending = JSON.parse(pendingRaw) as { verifier: string; state: string }
  if (pending.state !== state) {
    throw new UserFacingError('This sign-in was started somewhere else. Sign in again.')
  }

  saveTokens(
    await tokenRequest(config, {
      grant_type: 'authorization_code',
      code,
      redirect_uri: config.redirectUri,
      code_verifier: pending.verifier,
    }),
  )
}

// Several API calls often start together; they share one renewal.
let renewal: Promise<string | null> | null = null

/**
 * A valid access token, refreshing if it's within a minute of expiry; null if
 * signed out. Throws, still signed in, if Cognito can't be reached to renew it.
 */
export async function getAccessToken(config: AuthConfig): Promise<string | null> {
  const tokens = loadTokens()
  if (!tokens) return null
  if (tokens.expiresAt - Date.now() > REFRESH_MARGIN_MS) return tokens.accessToken
  if (!tokens.refreshToken) {
    localStorage.removeItem(TOKENS_KEY)
    return null
  }
  renewal ??= renew(config, tokens.refreshToken).finally(() => (renewal = null))
  return renewal
}

async function renew(config: AuthConfig, refreshToken: string): Promise<string | null> {
  try {
    const refreshed = await tokenRequest(config, {
      grant_type: 'refresh_token',
      refresh_token: refreshToken,
    })
    // Signed out while this was in flight: don't sign back in.
    if (!loadTokens()) return null
    // Cognito doesn't return a new refresh token on refresh; keep the old one.
    saveTokens({ ...refreshed, refreshToken: refreshed.refreshToken ?? refreshToken })
    return refreshed.accessToken
  } catch (error) {
    if (!(error instanceof TokenRejectedError)) throw error
    localStorage.removeItem(TOKENS_KEY)
    return null
  }
}

export function logout(
  config: AuthConfig,
  navigate: (url: string) => void = (url) => window.location.assign(url),
): void {
  localStorage.removeItem(TOKENS_KEY)
  const params = new URLSearchParams({ client_id: config.clientId, logout_uri: config.logoutUri })
  navigate(`${config.domain}/logout?${params}`)
}
