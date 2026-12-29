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

  const openEditor = async () => {
    await userEvent.click(await screen.findByRole('button', { name: /Limit boulder/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Edit session' }))
    return screen.getByRole('form', { name: 'Edit session' })
  }

  it('corrects a logged session, and shows it on its new day', async () => {
    let sent: Record<string, unknown> = {}
    serve(sessions)
    server.use(
      http.put(`${API_BASE_URL}/sessions/a`, async ({ request }) => {
        sent = (await request.json()) as Record<string, unknown>
        serve([{ ...sessions[0], ...sent }, ...sessions.slice(1)])
        return HttpResponse.json(sessions[0])
      }),
    )
    render(<HistoryPage />)
    const form = await openEditor()
    const date = within(form).getByLabelText('Date')
    await userEvent.clear(date)
    await userEvent.type(date, '2027-01-04')
    await userEvent.click(within(form).getByRole('button', { name: 'Save changes' }))

    const jan4 = screen.getByRole('gridcell', { name: 'Jan 4' })
    expect(await within(jan4).findByRole('button', { name: /Limit boulder/ })).toBeInTheDocument()
    expect(sent).toMatchObject({ date: '2027-01-04', extra_types: ['fingerboard'], effort: 8 })
    expect(screen.queryByRole('form', { name: 'Edit session' })).toBeNull()
  })

  it('deletes a session, but only after asking', async () => {
    let deletes = 0
    serve(sessions)
    server.use(
      http.delete(`${API_BASE_URL}/sessions/a`, () => {
        deletes++
        serve(sessions.slice(1))
        return new HttpResponse(null, { status: 204 })
      }),
    )
    render(<HistoryPage />)
    await openEditor()
    await userEvent.click(screen.getByRole('button', { name: 'Delete session' }))
    await userEvent.click(screen.getByRole('button', { name: 'Keep it' }))
    expect(deletes).toBe(0)
    await userEvent.click(screen.getByRole('button', { name: 'Delete session' }))
    await userEvent.click(screen.getByRole('button', { name: 'Delete for good' }))
    await vi.waitFor(() => expect(screen.queryByRole('button', { name: /Limit boulder/ })).toBeNull())
    expect(deletes).toBe(1)
  })

  it('says why a correction was refused, and keeps it', async () => {
    const detail = 'This session changed or was deleted. Reload to see it.'
    serve(sessions)
    server.use(http.put(`${API_BASE_URL}/sessions/a`, () => HttpResponse.json({ detail }, { status: 409 })))
    render(<HistoryPage />)
    const form = await openEditor()
    await userEvent.type(within(form).getByLabelText('Notes'), 'typed')
    await userEvent.click(within(form).getByRole('button', { name: 'Save changes' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent(`Not saved. ${detail}`)
    expect(within(form).getByLabelText('Notes')).toHaveValue('typed')
    await userEvent.click(within(form).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('form', { name: 'Edit session' })).toBeNull()
  })
})
