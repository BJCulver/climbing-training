import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { API_BASE_URL, type Session, type SessionConfirm } from '../lib/api'
import { reopenApp } from '../test/media-mocks'
import { sampleDraft } from '../test/msw-handlers'
import { server } from '../test/msw-server'
import { metricsToText, textToMetrics } from '../lib/metricsText'
import { ReviewPage } from './ReviewPage'

describe('metrics text round trip', () => {
  it('parses numbers as numbers and keeps text', () => {
    expect(textToMetrics('top_grade=V6\nattempts=4\n\nbad line\nweight_lb=152.5')).toEqual({
      top_grade: 'V6',
      attempts: 4,
      weight_lb: 152.5,
    })
    expect(textToMetrics(metricsToText({ a: 1, b: 'x' }))).toEqual({ a: 1, b: 'x' })
  })
})

describe('ReviewPage', () => {
  it('shows the draft with its transcript and extracted fields', async () => {
    render(<ReviewPage />)
    expect(await screen.findByText(sampleDraft.raw_input_text!)).toBeInTheDocument()
    expect(screen.getByLabelText(/session type/i)).toHaveValue('limit_boulder')
    expect(screen.getByLabelText(/effort/i)).toHaveValue(8)
    expect(await screen.findByDisplayValue('limit boulder')).toBeInTheDocument()
  })

  it('confirms with the user’s edits and replaces the measurements', async () => {
    let sent: SessionConfirm | null = null
    server.use(
      http.post(`${API_BASE_URL}/sessions/:id/confirm`, async ({ request }) => {
        sent = (await request.json()) as SessionConfirm
        return HttpResponse.json({ ...sampleDraft, ai_status: 'confirmed' })
      }),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await screen.findByDisplayValue('limit boulder')

    const effort = screen.getByLabelText(/effort/i)
    await user.clear(effort)
    await user.type(effort, '7')
    await user.click(screen.getByLabelText('Prehab'))
    const metrics = screen.getByLabelText(/metrics/i)
    await user.clear(metrics)
    await user.type(metrics, 'top_grade=V6')

    await user.click(screen.getByRole('button', { name: 'Confirm' }))
    await waitFor(() => expect(sent).not.toBeNull())
    expect(sent!.effort).toBe(7)
    expect(sent!.extra_types).toEqual(['prehab'])
    expect(sent!.workout_entries).toMatchObject([
      { exercise: 'limit boulder', metrics: { top_grade: 'V6' } },
    ])
  })

  it('can add and remove measurements', async () => {
    const user = userEvent.setup()
    render(<ReviewPage />)
    await screen.findByDisplayValue('limit boulder')
    await user.click(screen.getByRole('button', { name: 'Add measurement' }))
    expect(screen.getAllByRole('group', { name: /measurement \d/i })).toHaveLength(2)
    await user.click(screen.getAllByRole('button', { name: 'Remove measurement' })[0])
    expect(screen.getAllByRole('group', { name: /measurement \d/i })).toHaveLength(1)
  })

  it('discards a draft and refreshes the list', async () => {
    let deleted = ''
    server.use(
      http.delete(`${API_BASE_URL}/sessions/:id`, ({ params }) => {
        deleted = params.id as string
        server.use(http.get(`${API_BASE_URL}/sessions`, () => HttpResponse.json([])))
        return new HttpResponse(null, { status: 204 })
      }),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.click(await screen.findByRole('button', { name: 'Discard' }))
    expect(await screen.findByText('Nothing to review.')).toBeInTheDocument()
    expect(deleted).toBe('draft-1')
  })

  const serveDrafts = (...drafts: Partial<Session>[]) =>
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json(drafts.map((d) => ({ ...sampleDraft, ...d }))),
      ),
    )
  const TRANSCRIBING = { ai_status: 'transcribing', raw_input_text: null, effort: null } as const

  it('shows a transcribed draft by itself once it is ready', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    serveDrafts(TRANSCRIBING)
    render(<ReviewPage />)
    expect(await screen.findByText(/still transcribing/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm' })).toBeNull()

    serveDrafts({})
    vi.advanceTimersByTime(10_000)
    expect(await screen.findByLabelText(/effort/i)).toHaveValue(8)
    expect(screen.queryByText(/still transcribing/i)).toBeNull()
    vi.useRealTimers()
  })

  it('lets a stuck draft be filled in by hand, and keeps what was typed', async () => {
    serveDrafts(TRANSCRIBING)
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.click(await screen.findByRole('button', { name: 'Fill it in myself' }))
    await user.type(screen.getByLabelText(/effort/i), '5')

    serveDrafts({}) // the transcript turns up after all
    reopenApp()
    await waitFor(() => expect(screen.queryByText(/still transcribing/i)).toBeNull())
    expect(screen.getByLabelText(/effort/i)).toHaveValue(5)
    expect(screen.getByRole('button', { name: 'Confirm' })).toBeEnabled()
  })

  it('keeps an edit when a background update fails', async () => {
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.type(await screen.findByLabelText(/^notes$/i), 'typed')
    let asked = false
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () => {
        asked = true
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    reopenApp()
    await waitFor(() => expect(asked).toBe(true))
    expect(screen.getByLabelText(/^notes$/i)).toHaveValue('typed')
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('confirms once when double-tapped, and not with an impossible effort', async () => {
    let confirms = 0
    server.use(
      http.post(`${API_BASE_URL}/sessions/:id/confirm`, () => {
        confirms++
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await screen.findByDisplayValue('limit boulder')
    const effort = screen.getByLabelText(/effort/i)
    await user.clear(effort)
    await user.type(effort, '11')
    await user.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(confirms).toBe(0)

    await user.clear(effort)
    await user.type(effort, '10')
    await user.dblClick(screen.getByRole('button', { name: 'Confirm' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not saved.')
    expect(confirms).toBe(1)
  })

  it('explains a failed extraction', async () => {
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json([{ ...sampleDraft, ai_status: 'extraction_failed', session_type: null }]),
      ),
    )
    render(<ReviewPage />)
    expect(await screen.findByRole('status')).toHaveTextContent(/fill it in below/i)
  })

  it('shows confirm errors', async () => {
    server.use(
      http.post(`${API_BASE_URL}/sessions/:id/confirm`, () => HttpResponse.json({}, { status: 409 })),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.click(await screen.findByRole('button', { name: 'Confirm' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not saved.')
  })

  it('shows discard errors', async () => {
    server.use(
      http.delete(`${API_BASE_URL}/sessions/:id`, () => HttpResponse.json({}, { status: 500 })),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.click(await screen.findByRole('button', { name: 'Discard' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not discarded. The server had a problem.')
  })

  describe('never loses extracted measurements', () => {
    const entry = {
      entry_id: 'e1',
      date: sampleDraft.date,
      session_id: sampleDraft.session_id,
      exercise: 'Weighted Pull-up',
      metrics: { reps: 3 },
      rpe: 9,
      notes: 'left elbow clicked',
    }
    const entriesUrl = `${API_BASE_URL}/sessions/:id/workout-entries`

    it('keeps the effort and comment the AI found for each one', async () => {
      let sent: SessionConfirm | null = null
      server.use(
        http.get(entriesUrl, () => HttpResponse.json([entry])),
        http.post(`${API_BASE_URL}/sessions/:id/confirm`, async ({ request }) => {
          sent = (await request.json()) as SessionConfirm
          return HttpResponse.json({ ...sampleDraft, ai_status: 'confirmed' })
        }),
      )
      const user = userEvent.setup()
      render(<ReviewPage />)
      expect(await screen.findByDisplayValue('left elbow clicked')).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Confirm' }))
      await waitFor(() => expect(sent).not.toBeNull())
      expect(sent!.workout_entries).toEqual([
        { exercise: 'Weighted Pull-up', metrics: { reps: 3 }, rpe: 9, notes: 'left elbow clicked' },
      ])
    })

    it('cannot be confirmed until they load, and offers a retry if they do not', async () => {
      server.use(http.get(entriesUrl, () => new HttpResponse(null, { status: 500 })))
      const user = userEvent.setup()
      render(<ReviewPage />)
      expect(await screen.findByRole('alert')).toHaveTextContent(/couldn't load the measurements/i)
      expect(screen.getByRole('button', { name: 'Confirm' })).toBeDisabled()

      server.use(http.get(entriesUrl, () => HttpResponse.json([entry])))
      await user.click(screen.getByRole('button', { name: 'Try again' }))
      expect(await screen.findByDisplayValue('Weighted Pull-up')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Confirm' })).toBeEnabled()
    })
  })

  it('says so when the drafts could not be loaded', async () => {
    server.use(http.get(`${API_BASE_URL}/sessions`, () => new HttpResponse(null, { status: 500 })))
    render(<ReviewPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/couldn't load/i)
  })

  it("points out measurements it can't read instead of dropping them", async () => {
    let confirmed = false
    server.use(
      http.post(`${API_BASE_URL}/sessions/:id/confirm`, () => {
        confirmed = true
        return HttpResponse.json(sampleDraft)
      }),
    )
    const user = userEvent.setup()
    render(<ReviewPage />)
    await user.type(await screen.findByLabelText(/metrics/i), '\n3 sets of 5')
    await user.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't read: 3 sets of 5")

    await user.clear(screen.getByLabelText(/metrics/i))
    await user.type(screen.getByLabelText(/metrics/i), 'reps=5')
    await user.clear(screen.getByLabelText('Exercise'))
    await user.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(await screen.findByText(/needs an exercise name/)).toBeInTheDocument()
    expect(confirmed).toBe(false)
  })
})
