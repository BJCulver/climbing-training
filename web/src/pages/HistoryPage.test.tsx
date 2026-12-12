import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { API_BASE_URL, type Session } from '../lib/api'
import { sampleSession } from '../test/msw-handlers'
import { server } from '../test/msw-server'
import { HistoryPage } from './HistoryPage'

const s = (id: string, over: Partial<Session>): Session => ({ ...sampleSession, session_id: id, ...over })

const sessions = [
  s('a', { date: '2027-01-06', session_type: 'limit_boulder', extra_types: ['fingerboard'], effort: 8, pain: 1 }),
  s('b', { date: '2027-01-06', session_type: 'prehab', extra_types: [], effort: 2, pain: 6 }),
  s('c', { date: '2027-01-05', session_type: 'aerobic_arc', extra_types: [], effort: 3, pain: null }),
]

function serve(list: Session[]) {
  server.use(http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json(list)))
}

const segment = (name: RegExp) => screen.getByRole('button', { name })

describe('HistoryPage', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2027, 0, 7, 12)) // Thursday Jan 7, local time
  })
  afterEach(() => vi.useRealTimers())

  it('shows each session as its type abbreviation in its day box, splitting shared days', async () => {
    serve(sessions)
    render(<HistoryPage />)
    const jan6 = await screen.findByRole('gridcell', { name: 'Jan 6' })
    const segs = within(jan6).getAllByRole('button')
    expect(segs.map((b) => b.textContent)).toEqual(['LB+FB', 'PH'])
    expect(within(screen.getByRole('gridcell', { name: 'Jan 5' })).getByRole('button')).toHaveTextContent('ARC')
    expect(within(screen.getByRole('gridcell', { name: 'Jan 4' })).queryByRole('button')).toBeNull()
  })

  it('colors by pain by default and switches to effort', async () => {
    serve(sessions)
    render(<HistoryPage />)
    await screen.findByRole('gridcell', { name: 'Jan 6' })
    expect(screen.getByRole('radio', { name: 'Pain' })).toBeChecked()
    expect(screen.getByRole('grid')).toHaveAttribute('data-metric', 'pain')
    expect(segment(/Limit boulder/)).toHaveAttribute('data-level', '1') // pain 1
    expect(segment(/Prehab, /)).toHaveAttribute('data-level', '6') // pain 6
    expect(segment(/ARC/)).toHaveAttribute('data-level', 'none') // pain not logged

    await userEvent.click(screen.getByRole('radio', { name: 'Effort' }))
    expect(screen.getByRole('grid')).toHaveAttribute('data-metric', 'effort')
    expect(segment(/Limit boulder/)).toHaveAttribute('data-level', '2') // effort 8 -> near green
    expect(segment(/Prehab, /)).toHaveAttribute('data-level', '8') // effort 2 -> near red
    expect(segment(/ARC/)).toHaveAttribute('data-level', '7') // effort 3
    expect(screen.getByRole('heading', { name: 'Effort' })).toBeInTheDocument() // legend follows
    const scale = screen.getByRole('list', { name: 'effort 0 to 10' })
    expect(within(scale).getByText('10')).toHaveAttribute('data-level', '0') // legend flips too
    expect(within(scale).getByText('0')).toHaveAttribute('data-level', '10')
  })

  it('tapping a session shows its details; tapping again hides them', async () => {
    serve(sessions)
    render(<HistoryPage />)
    await screen.findByRole('gridcell', { name: 'Jan 6' })
    await userEvent.click(segment(/Limit boulder/))
    expect(screen.getByRole('status')).toHaveTextContent(
      'Jan 6 — Limit boulder + Fingerboard, 30 min, effort 8, pain 1',
    )
    await userEvent.click(segment(/Limit boulder/))
    expect(screen.queryByRole('status')).toBeNull()
  })

  it('marks today and dims days still to come', async () => {
    serve(sessions)
    render(<HistoryPage />)
    expect(await screen.findByRole('gridcell', { name: 'Jan 7' })).toHaveAttribute('data-today')
    expect(screen.getByRole('gridcell', { name: 'Jan 8' })).toHaveAttribute('data-future')
    expect(screen.getAllByRole('rowheader').map((r) => r.textContent)).toEqual(['Jan 4'])
  })

  it('explains an empty history', async () => {
    serve([])
    render(<HistoryPage />)
    expect(await screen.findByText(/No sessions logged yet/)).toBeInTheDocument()
  })

  it('reports a load failure', async () => {
    server.use(http.get(`${API_BASE_URL}/sessions`, () => new HttpResponse(null, { status: 500 })))
    render(<HistoryPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't load sessions")
  })
})
