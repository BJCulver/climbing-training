import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { getMe, listDrafts, setTokenSource } from './lib/api'
import {
  completeLogin,
  configFromEnv,
  getAccessToken,
  login,
  logout,
  type AuthConfig,
} from './lib/auth'
import { describe, failure, reportError, sendSavedReports } from './lib/report'
import { useOnReturn, useToday } from './lib/today'
import { ErrorBoundary } from './components/ErrorBoundary'
import { SessionTypesProvider } from './components/SessionTypesProvider'
import { LogPage } from './pages/LogPage'
import { ReviewPage } from './pages/ReviewPage'
import { HistoryPage } from './pages/HistoryPage'
import { SettingsPage } from './pages/SettingsPage'
import { TestsPage } from './pages/TestsPage'
import { ThisWeekPage } from './pages/ThisWeekPage'

type AuthState =
  | { status: 'loading' }
  | { status: 'signed-out'; error?: string }
  // Still signed in, but the sign-in service couldn't be reached to renew it.
  | { status: 'unconfirmed'; error: string }
  | { status: 'signed-in' }

export default function App({ config: configProp }: { config?: AuthConfig }) {
  // Resolved once: a fresh object per render would re-run the auth effect forever.
  const [config] = useState(() => configProp ?? configFromEnv())
  const [auth, setAuth] = useState<AuthState>({ status: 'loading' })

  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    async function resolveAuth() {
      if (window.location.pathname === '/callback') {
        try {
          await completeLogin(config, window.location.href)
        } catch (error) {
          reportError('finish signing in', error)
          if (!cancelled) setAuth({ status: 'signed-out', error: describe(error) })
          return
        } finally {
          window.history.replaceState(null, '', '/')
        }
      }
      try {
        const token = await getAccessToken(config)
        setTokenSource(() => getAccessToken(config))
        if (!cancelled) setAuth(token ? { status: 'signed-in' } : { status: 'signed-out' })
      } catch (error) {
        if (!cancelled) setAuth({ status: 'unconfirmed', error: failure('renew sign-in', error) })
      }
    }
    resolveAuth()
    return () => {
      cancelled = true
    }
  }, [config, attempt])

  function signIn() {
    login(config).catch((error) =>
      setAuth({ status: 'signed-out', error: failure('start signing in', error) }),
    )
  }

  if (auth.status === 'loading') {
    return <p>Loading…</p>
  }

  if (auth.status === 'unconfirmed') {
    return (
      <main>
        <h1>Climbing Training</h1>
        <p role="alert">You're still signed in, but the app couldn't start. {auth.error}</p>
        <button type="button" className="primary" onClick={() => setAttempt(attempt + 1)}>
          Try again
        </button>
      </main>
    )
  }

  if (auth.status === 'signed-out') {
    return (
      <main>
        <h1>Climbing Training</h1>
        {auth.error && <p role="alert">Sign-in failed. {auth.error}</p>}
        <button type="button" className="primary" onClick={signIn}>
          Sign in
        </button>
      </main>
    )
  }

  return (
    <SessionTypesProvider>
      <SignedInApp
        onSignOut={() => {
          setTokenSource(null)
          logout(config)
        }}
      />
    </SessionTypesProvider>
  )
}

// The grid library is large; only load it when the Plan tab is opened.
const PlanPage = lazy(() => import('./pages/PlanPage').then((m) => ({ default: m.PlanPage })))

type Tab = 'week' | 'history' | 'plan' | 'log' | 'review' | 'tests' | 'settings'

/** These only show data, so they start afresh when the app is reopened on a new day. */
const DAILY: Tab[] = ['week', 'history', 'plan']

function SignedInApp({ onSignOut }: { onSignOut: () => void }) {
  const [tab, setTab] = useState<Tab>('week')
  const [draftCount, setDraftCount] = useState(0)
  const [readOnly, setReadOnly] = useState(false)
  const [recording, setRecording] = useState(false)
  const [logOpened, setLogOpened] = useState(false)
  const today = useToday()

  const refreshDraftCount = useCallback(() => {
    listDrafts()
      .then((d) => setDraftCount(d.length))
      .catch((e) => reportError('count drafts', e)) // only a badge; Review shows its own error
  }, [])
  // A voice note becomes a draft a little after it's uploaded, so look again on each tab.
  useEffect(refreshDraftCount, [refreshDraftCount, tab])
  useOnReturn(refreshDraftCount)
  useEffect(sendSavedReports, [])
  useEffect(() => {
    // Only a heads-up: the API is what refuses changes.
    getMe()
      .then((me) => setReadOnly(me.read_only))
      .catch((e) => reportError('check account', e))
  }, [])

  function open(next: Tab) {
    if (next === 'log') setLogOpened(true)
    setTab(next)
  }

  const tabs: [Tab, string, number?][] = [
    ['week', 'Week'],
    ['history', 'History'],
    ['plan', 'Plan'],
    ['log', 'Log'],
    ['review', 'Review', draftCount],
    ['tests', 'Tests'],
  ]

  return (
    <>
      <header className="app-header">
        <strong>Climbing Training</strong>
        {/* Not a seventh tab: six already fill the bar on a small phone. */}
        <div>
          <button type="button" aria-current={tab === 'settings'} onClick={() => open('settings')}>
            Settings
          </button>
          <button type="button" onClick={onSignOut}>
            Sign out
          </button>
        </div>
      </header>
      {readOnly && (
        <p className="read-only-banner" role="note">
          Demo account: look around, but changes aren't saved.
        </p>
      )}
      <nav aria-label="Sections">
        {tabs.map(([key, label, count]) => (
          <button
            key={key}
            type="button"
            aria-current={tab === key}
            aria-label={
              count ? `${label} (${count})` : key === 'log' && recording ? 'Log (recording)' : undefined
            }
            onClick={() => open(key)}
          >
            {label}
            {!!count && (
              <span className="badge" aria-hidden="true">
                {count}
              </span>
            )}
            {key === 'log' && recording && (
              <span className="badge" aria-hidden="true">
                ●
              </span>
            )}
          </button>
        ))}
      </nav>
      {/* Keyed by tab, so a broken screen doesn't take the others with it. */}
      <ErrorBoundary key={DAILY.includes(tab) ? `${tab} ${today}` : tab} name={tab}>
        {tab === 'week' && <ThisWeekPage />}
        {tab === 'history' && <HistoryPage />}
        {tab === 'plan' && (
          <Suspense fallback={<p>Loading plan…</p>}>
            <PlanPage />
          </Suspense>
        )}
        {tab === 'review' && <ReviewPage onChange={refreshDraftCount} />}
        {tab === 'tests' && <TestsPage />}
        {tab === 'settings' && <SettingsPage />}
      </ErrorBoundary>
      {/* Hidden rather than closed: a recording or a half-typed note has to survive a look at another tab. */}
      {logOpened && (
        <div hidden={tab !== 'log'}>
          <ErrorBoundary name="log">
            <LogPage
              active={tab === 'log'}
              onDraftCreated={refreshDraftCount}
              onRecordingChange={setRecording}
            />
          </ErrorBoundary>
        </div>
      )}
    </>
  )
}
