import { render, screen } from '@testing-library/react'
import { StrictMode } from 'react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { API_BASE_URL, setTokenSource } from './lib/api'
import type { AuthConfig } from './lib/auth'
import { installMediaMocks, reopenApp } from './test/media-mocks'
import { sampleWeek } from './test/msw-handlers'
import { server } from './test/msw-server'

const config: AuthConfig = {
  domain: 'https://example.auth.us-east-1.amazoncognito.com',
  clientId: 'client-123',
  redirectUri: 'http://localhost:3000/callback',
  logoutUri: 'http://localhost:3000/',
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  window.history.replaceState(null, '', '/')
})

function signIn(hours = 1) {
  localStorage.setItem(
    'climbing.auth.tokens',
    JSON.stringify({ accessToken: 'tok', refreshToken: 'r', expiresAt: Date.now() + hours * 3_600_000 }),
  )
}

describe('App', () => {
  it('shows a sign-in button when signed out, which redirects to Cognito', async () => {
    const assign = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign })
    render(<App config={config} />)

    await userEvent.click(await screen.findByRole('button', { name: /sign in/i }))
    await vi.waitFor(() =>
      expect(assign).toHaveBeenCalledWith(expect.stringContaining('/oauth2/authorize?')),
    )
    vi.unstubAllGlobals()
  })

  it('shows the log page and sends the token when signed in', async () => {
    let authHeader: string | null = null
    server.use(
      http.get(`${API_BASE_URL}/sessions`, ({ request }) => {
        authHeader = request.headers.get('Authorization')
        return HttpResponse.json([])
      }),
    )
    signIn()
    render(<App config={config} />)

    // Lands on This week; the Log tab shows the log page.
    expect(await screen.findByRole('heading', { name: /aerobic base · week 2/i })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Log' }))
    expect(await screen.findByRole('heading', { name: /log a session/i })).toBeInTheDocument()
    await vi.waitFor(() => expect(authHeader).toBe('Bearer tok'))
  })

  it('shows how many drafts are waiting and switches tabs', async () => {
    signIn()
    render(<App config={config} />)
    const review = await screen.findByRole('button', { name: 'Review (1)' })
    await userEvent.click(review)
    expect(await screen.findByRole('heading', { name: 'Review' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Plan' }))
    expect(await screen.findByRole('heading', { name: 'Plan' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Tests' }))
    expect(await screen.findByRole('heading', { name: /benchmark tests/i })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Settings' }))
    expect(await screen.findByRole('heading', { name: 'Settings' })).toBeInTheDocument()
  })

  it('completes a login callback, then lands on the log page at /', async () => {
    sessionStorage.setItem(
      'climbing.auth.pending',
      JSON.stringify({ verifier: 'v', state: 's1' }),
    )
    server.use(
      http.post(`${config.domain}/oauth2/token`, () =>
        HttpResponse.json({ access_token: 'fresh', refresh_token: 'r', expires_in: 3600 }),
      ),
    )
    window.history.replaceState(null, '', '/callback?code=abc&state=s1')

    render(<App config={config} />)

    expect(await screen.findByRole('heading', { name: /aerobic base/i })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/')
  })

  it('completes a login callback under StrictMode (effects run twice in dev)', async () => {
    let exchanges = 0
    sessionStorage.setItem('climbing.auth.pending', JSON.stringify({ verifier: 'v', state: 's2' }))
    server.use(
      http.post(`${config.domain}/oauth2/token`, () => {
        exchanges += 1
        return HttpResponse.json({ access_token: 'fresh', refresh_token: 'r', expires_in: 3600 })
      }),
    )
    window.history.replaceState(null, '', '/callback?code=strict&state=s2')

    render(
      <StrictMode>
        <App config={config} />
      </StrictMode>,
    )

    expect(await screen.findByRole('heading', { name: /aerobic base/i })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(exchanges).toBe(1)
  })

  it('shows an error and stays signed out on a bad callback', async () => {
    window.history.replaceState(null, '', '/callback?code=abc&state=forged')
    render(<App config={config} />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/sign-in failed/i)
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
  })

  it('sign out clears the session', async () => {
    signIn()
    const assign = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign, origin: 'http://localhost:3000' })
    render(<App config={config} />)

    await userEvent.click(await screen.findByRole('button', { name: /sign out/i }))
    expect(localStorage.getItem('climbing.auth.tokens')).toBeNull()
    expect(assign).toHaveBeenCalledWith(expect.stringContaining('/logout?'))
    vi.unstubAllGlobals()
  })

  it('renews an expired sign-in while the app stays open', async () => {
    const seen: (string | null)[] = []
    server.use(
      http.post(`${config.domain}/oauth2/token`, () =>
        HttpResponse.json({ access_token: 'renewed', expires_in: 3600 }),
      ),
      http.get(`${API_BASE_URL}/sessions`, ({ request }) => {
        seen.push(request.headers.get('Authorization'))
        return HttpResponse.json([])
      }),
    )
    signIn()
    render(<App config={config} />)
    await vi.waitFor(() => expect(seen).toContain('Bearer tok'))

    // An hour later, without a reload.
    localStorage.setItem(
      'climbing.auth.tokens',
      JSON.stringify({ accessToken: 'tok', refreshToken: 'r', expiresAt: Date.now() - 1 }),
    )
    seen.length = 0
    await userEvent.click(screen.getByRole('button', { name: 'Log' }))
    await vi.waitFor(() => expect(seen).toContain('Bearer renewed'))
    expect(seen).not.toContain('Bearer tok')
  })

  it('tells guests on a read-only account that changes are not saved', async () => {
    server.use(http.get(`${API_BASE_URL}/me`, () => HttpResponse.json({ read_only: true })))
    signIn()
    render(<App config={config} />)
    expect(await screen.findByRole('note')).toHaveTextContent(/changes aren't saved/i)
  })

  it('shows no such notice on a normal account', async () => {
    let asked = false
    server.use(
      http.get(`${API_BASE_URL}/me`, () => {
        asked = true
        return HttpResponse.json({ read_only: false })
      }),
    )
    signIn()
    render(<App config={config} />)
    await vi.waitFor(() => expect(asked).toBe(true))
    await screen.findByRole('button', { name: 'Review (1)' })
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
  })

  it('stays signed in when the sign-in service is unreachable, and can try again', async () => {
    localStorage.setItem(
      'climbing.auth.tokens',
      JSON.stringify({ accessToken: 'old', refreshToken: 'r', expiresAt: Date.now() - 1 }),
    )
    server.use(http.post(`${config.domain}/oauth2/token`, () => HttpResponse.error(), { once: true }))
    render(<App config={config} />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/still signed in.*connection/i)
    expect(screen.queryByText(/sign-in failed/i)).toBeNull()

    server.use(
      http.post(`${config.domain}/oauth2/token`, () =>
        HttpResponse.json({ access_token: 'new', expires_in: 3600 }),
      ),
    )
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('heading', { name: /aerobic base/i })).toBeInTheDocument()
  })

  it('asks for a new sign-in when the saved one is unreadable', async () => {
    localStorage.setItem('climbing.auth.tokens', '{oops')
    render(<App config={config} />)
    expect(await screen.findByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(localStorage.getItem('climbing.auth.tokens')).toBeNull()
  })

  it('keeps the other screens working, and reports it, when one breaks', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const sent: { where: string; message: string }[] = []
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json([{ date: '2027-01-06' }])),
      http.post(`${API_BASE_URL}/client-errors`, async ({ request }) => {
        sent.push((await request.json()) as (typeof sent)[number])
        return new HttpResponse(null, { status: 204 })
      }),
    )
    signIn()
    render(<App config={config} />)
    await userEvent.click(await screen.findByRole('button', { name: 'History' }))
    expect(await screen.findByText(/this screen couldn't be shown/i)).toBeInTheDocument()
    await vi.waitFor(() => expect(sent.map((e) => e.where)).toContainEqual(expect.stringMatching(/^drawing history/)))

    await userEvent.click(screen.getByRole('button', { name: 'Week' }))
    expect(await screen.findByRole('heading', { name: /aerobic base/i })).toBeInTheDocument()
    vi.restoreAllMocks()
  })

  it('reports a failed sign-in once a later one works', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const sent: { where: string; message: string }[] = []
    server.use(
      http.post(`${API_BASE_URL}/client-errors`, async ({ request }) => {
        if (!request.headers.get('Authorization')) return HttpResponse.json({}, { status: 401 })
        sent.push((await request.json()) as (typeof sent)[number])
        return new HttpResponse(null, { status: 204 })
      }),
    )
    setTokenSource(null)
    window.history.replaceState(null, '', '/callback?error=server_error&error_description=Pool+is+down')
    const { unmount } = render(<App config={config} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Sign-in failed. Pool is down')
    await vi.waitFor(() => expect(localStorage.getItem('climbing.unsent-errors')).toContain('Pool is down'))
    unmount()

    signIn()
    render(<App config={config} />)
    await vi.waitFor(() => expect(sent.map((e) => e.message)).toEqual(['Pool is down']))
    expect(sent[0].where).toMatch(/^finish signing in/)
    vi.restoreAllMocks()
  })

  it('keeps recording, and what was typed, while another tab is open', async () => {
    const microphoneOff = installMediaMocks()
    signIn()
    render(<App config={config} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Log' }))
    await userEvent.type(await screen.findByLabelText(/^note$/i), 'half a note')
    await userEvent.click(screen.getByRole('button', { name: /record a voice note/i }))
    await userEvent.click(await screen.findByRole('button', { name: 'Week' }))
    expect(screen.queryByRole('heading', { name: /log a session/i })).toBeNull() // hidden
    expect(microphoneOff).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Log (recording)' }))
    expect(screen.getByLabelText(/^note$/i)).toHaveValue('half a note')
    await userEvent.click(screen.getByRole('button', { name: 'Stop recording' }))
    expect(await screen.findByText(/^Uploaded/)).toBeInTheDocument()
    expect(microphoneOff).toHaveBeenCalled()
    vi.unstubAllGlobals()
  })

  it('turns the microphone off when the app goes away', async () => {
    const microphoneOff = installMediaMocks()
    signIn()
    const { unmount } = render(<App config={config} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Log' }))
    await userEvent.click(await screen.findByRole('button', { name: /record a voice note/i }))
    await screen.findByRole('button', { name: 'Stop recording' })
    unmount()
    expect(microphoneOff).toHaveBeenCalled()
    vi.unstubAllGlobals()
  })

  it('loads the new week when reopened on a later day', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2027, 0, 6, 12))
    const asked: (string | null)[] = []
    server.use(
      http.get(`${API_BASE_URL}/plan/week`, ({ request }) => {
        asked.push(new URL(request.url).searchParams.get('today'))
        return HttpResponse.json(sampleWeek)
      }),
    )
    signIn(72)
    render(<App config={config} />)
    await vi.waitFor(() => expect(asked).toEqual(['2027-01-06']))
    reopenApp()
    vi.setSystemTime(new Date(2027, 0, 8, 9))
    reopenApp()
    await vi.waitFor(() => expect(asked).toEqual(['2027-01-06', '2027-01-08']))
    vi.useRealTimers()
  })
})
