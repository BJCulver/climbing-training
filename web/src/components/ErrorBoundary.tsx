import { Component, type ReactNode } from 'react'
import { reportError } from '../lib/report'

/** Without this, an error while drawing one screen blanks the whole app. */
export class ErrorBoundary extends Component<
  { name: string; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error: Error) {
    reportError(`drawing ${this.props.name}`, error)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main>
        <p role="alert">This screen couldn't be shown. Reloading usually fixes it.</p>
        <button type="button" onClick={() => window.location.reload()}>
          Reload
        </button>
      </main>
    )
  }
}
