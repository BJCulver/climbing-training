import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { server } from '../test/msw-server'
import {
  completeLogin,
  configFromEnv,
  getAccessToken,
  login,
  logout,
  pkceChallenge,
  type AuthConfig,
} from './auth'

const config: AuthConfig = {
  domain: 'https://example.auth.us-east-1.amazoncognito.com',
  clientId: 'client-123',
  redirectUri: 'http://localhost:5173/callback',
  logoutUri: 'http://localhost:5173/',
}
const TOKEN_URL = `${config.domain}/oauth2/token`

let tokenRequests: URLSearchParams[] = []

function mockTokenEndpoint(response: Record<string, unknown>, status = 200) {
  server.use(
    http.post(TOKEN_URL, async ({ request }) => {
      tokenRequests.push(new URLSearchParams(await request.text()))
      return HttpResponse.json(response, { status })
    }),
  )
}

async function startLogin(): Promise<URL> {
  let target = ''
  await login(config, (url) => (target = url))
  return new URL(target)
}

beforeEach(() => {
  tokenRequests = []
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => vi.useRealTimers())

describe('pkceChallenge', () => {
  it('matches the RFC 7636 appendix B test vector', async () => {
    expect(await pkceChallenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk')).toBe(
      'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM',
    )
  })
})

describe('login', () => {
  it('redirects to the hosted UI with a PKCE challenge and fresh state', async () => {
    const url = await startLogin()
    expect(url.origin + url.pathname).toBe(`${config.domain}/oauth2/authorize`)
    expect(url.searchParams.get('client_id')).toBe('client-123')
    expect(url.searchParams.get('response_type')).toBe('code')
    expect(url.searchParams.get('code_challenge_method')).toBe('S256')
    expect(url.searchParams.get('redirect_uri')).toBe(config.redirectUri)

    const pending = JSON.parse(sessionStorage.getItem('climbing.auth.pending')!)
    expect(url.searchParams.get('state')).toBe(pending.state)
    expect(url.searchParams.get('code_challenge')).toBe(await pkceChallenge(pending.verifier))
  })

  it('uses a different verifier and state each time', async () => {
    const first = (await startLogin()).searchParams.get('state')
    const second = (await startLogin()).searchParams.get('state')
    expect(first).not.toBe(second)
  })
})

describe('completeLogin', () => {
  it('exchanges the code with the stored verifier and stores tokens', async () => {
    const authorizeUrl = await startLogin()
    const { verifier, state } = JSON.parse(sessionStorage.getItem('climbing.auth.pending')!)
    expect(authorizeUrl.searchParams.get('state')).toBe(state)
    mockTokenEndpoint({ access_token: 'access-1', refresh_token: 'refresh-1', expires_in: 3600 })

    await completeLogin(config, `${config.redirectUri}?code=the-code&state=${state}`)

    const sent = tokenRequests[0]
    expect(sent.get('grant_type')).toBe('authorization_code')
    expect(sent.get('code')).toBe('the-code')
    expect(sent.get('code_verifier')).toBe(verifier)
    expect(sent.get('client_id')).toBe('client-123')
    expect(await getAccessToken(config)).toBe('access-1')
    expect(sessionStorage.getItem('climbing.auth.pending')).toBeNull()
  })

  it('rejects a state mismatch without calling the token endpoint', async () => {
    await startLogin()
    mockTokenEndpoint({ access_token: 'x', expires_in: 3600 })

    await expect(
      completeLogin(config, `${config.redirectUri}?code=c&state=forged`),
    ).rejects.toThrow('This sign-in was started somewhere else')
    expect(tokenRequests).toHaveLength(0)
  })

  it('exchanges the code only once when the callback is handled twice (React StrictMode)', async () => {
    await startLogin()
    const { state } = JSON.parse(sessionStorage.getItem('climbing.auth.pending')!)
    mockTokenEndpoint({ access_token: 'access-1', refresh_token: 'r', expires_in: 3600 })
    const url = `${config.redirectUri}?code=once&state=${state}`

    await Promise.all([completeLogin(config, url), completeLogin(config, url)])

    expect(tokenRequests).toHaveLength(1)
    expect(await getAccessToken(config)).toBe('access-1')
  })

  it('surfaces an error Cognito sends back instead of a code', async () => {
    await expect(
      completeLogin(config, `${config.redirectUri}?error=access_denied&error_description=User+cancelled`),
    ).rejects.toThrow('User cancelled')
  })

  it('rejects a callback with no pending login', async () => {
    await expect(completeLogin(config, `${config.redirectUri}?code=c&state=s`)).rejects.toThrow(
      'This sign-in link is no longer valid',
    )
  })

  it('surfaces a failed token exchange', async () => {
    await startLogin()
    const { state } = JSON.parse(sessionStorage.getItem('climbing.auth.pending')!)
    mockTokenEndpoint({ error: 'invalid_grant' }, 400)
    await expect(completeLogin(config, `${config.redirectUri}?code=c&state=${state}`)).rejects.toThrow(
      '400',
    )
  })
})

describe('getAccessToken', () => {
  function storeTokens(expiresInMs: number, refreshToken?: string) {
    localStorage.setItem(
      'climbing.auth.tokens',
      JSON.stringify({ accessToken: 'old', refreshToken, expiresAt: Date.now() + expiresInMs }),
    )
  }

  it('returns null when signed out', async () => {
    expect(await getAccessToken(config)).toBeNull()
  })

  it('returns the stored token while it is comfortably valid', async () => {
    storeTokens(10 * 60_000, 'r')
    expect(await getAccessToken(config)).toBe('old')
    expect(tokenRequests).toHaveLength(0)
  })

  it('refreshes near expiry and keeps the existing refresh token', async () => {
    storeTokens(30_000, 'refresh-1')
    mockTokenEndpoint({ access_token: 'new', expires_in: 3600 })

    expect(await getAccessToken(config)).toBe('new')
    expect(tokenRequests[0].get('grant_type')).toBe('refresh_token')
    expect(tokenRequests[0].get('refresh_token')).toBe('refresh-1')
    expect(JSON.parse(localStorage.getItem('climbing.auth.tokens')!).refreshToken).toBe('refresh-1')
  })

  it('signs out when the refresh is rejected', async () => {
    storeTokens(0, 'revoked')
    mockTokenEndpoint({ error: 'invalid_grant' }, 400)
    expect(await getAccessToken(config)).toBeNull()
    expect(localStorage.getItem('climbing.auth.tokens')).toBeNull()
  })

  it('stays signed in when the refresh fails for want of a connection', async () => {
    storeTokens(0, 'refresh-1')
    server.use(http.post(`${config.domain}/oauth2/token`, () => HttpResponse.error()))
    await expect(getAccessToken(config)).rejects.toThrow()

    mockTokenEndpoint({ access_token: 'new', expires_in: 3600 })
    expect(await getAccessToken(config)).toBe('new')
  })

  it('shares one refresh between calls made together', async () => {
    storeTokens(0, 'refresh-1')
    mockTokenEndpoint({ access_token: 'new', expires_in: 3600 })
    expect(await Promise.all([getAccessToken(config), getAccessToken(config)])).toEqual([
      'new',
      'new',
    ])
    expect(tokenRequests).toHaveLength(1)
  })

  it('signs out when expired with no refresh token', async () => {
    storeTokens(0)
    expect(await getAccessToken(config)).toBeNull()
  })
})

describe('logout', () => {
  it('clears tokens and redirects to the hosted UI logout', () => {
    localStorage.setItem('climbing.auth.tokens', '{}')
    let target = ''
    logout(config, (url) => (target = url))

    expect(localStorage.getItem('climbing.auth.tokens')).toBeNull()
    const url = new URL(target)
    expect(url.origin + url.pathname).toBe(`${config.domain}/logout`)
    expect(url.searchParams.get('logout_uri')).toBe(config.logoutUri)
  })
})

describe('configFromEnv', () => {
  it('derives redirect URIs from the current origin', () => {
    const c = configFromEnv()
    expect(c.redirectUri).toBe(`${window.location.origin}/callback`)
    expect(c.logoutUri).toBe(`${window.location.origin}/`)
  })
})
