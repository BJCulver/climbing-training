import { useEffect, useState } from 'react'
import { setAuthToken } from './lib/api'
import {
  completeLogin,
  configFromEnv,
  getAccessToken,
  login,
  logout,
  type AuthConfig,
} from './lib/auth'
import { LogPage } from './pages/LogPage'

type AuthState = { status: 'loading' } | { status: 'signed-out'; error?: string } | { status: 'signed-in' }

export default function App({ config: configProp }: { config?: AuthConfig }) {
  // Resolved once: a fresh object per render would re-run the auth effect forever.
  const [config] = useState(() => configProp ?? configFromEnv())
  const [auth, setAuth] = useState<AuthState>({ status: 'loading' })

  useEffect(() => {
    let cancelled = false
    async function resolveAuth() {
      try {
        if (window.location.pathname === '/callback') {
          await completeLogin(config, window.location.href)
          window.history.replaceState(null, '', '/')
        }
        const token = await getAccessToken(config)
        setAuthToken(token)
        if (!cancelled) setAuth(token ? { status: 'signed-in' } : { status: 'signed-out' })
      } catch (error) {
        window.history.replaceState(null, '', '/')
        if (!cancelled) setAuth({ status: 'signed-out', error: (error as Error).message })
      }
    }
    resolveAuth()
    return () => {
      cancelled = true
    }
  }, [config])

  if (auth.status === 'loading') {
    return <p>Loading…</p>
  }

  if (auth.status === 'signed-out') {
    return (
      <main>
        <h1>Climbing Training</h1>
        {auth.error && <p role="alert">Sign-in failed: {auth.error}</p>}
        <button type="button" onClick={() => login(config)}>
          Sign in
        </button>
      </main>
    )
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setAuthToken(null)
          logout(config)
        }}
      >
        Sign out
      </button>
      <LogPage />
    </>
  )
}
