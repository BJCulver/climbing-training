import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { API_BASE_URL } from '../lib/api'
import { installMediaMocks } from '../test/media-mocks'
import { sampleSession } from '../test/msw-handlers'
import { server } from '../test/msw-server'
import { LogPage } from './LogPage'

beforeEach(() => {
  installMediaMocks()
})

describe('LogPage', () => {
  it('lists existing sessions on load', async () => {
    render(<LogPage />)
    expect(await screen.findByText(/2027-01-06/)).toBeInTheDocument()
  })

  it('submits the form with every field filled and resets afterward', async () => {
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)

    await user.selectOptions(screen.getByLabelText(/session type/i), 'limit_boulder')
    await user.type(screen.getByLabelText(/duration/i), '45')
    await user.type(screen.getByLabelText(/effort/i), '8')
    await user.type(screen.getByLabelText(/pain/i), '1')
    await user.type(screen.getByLabelText(/notes/i), 'felt strong')
    await user.click(screen.getByRole('button', { name: /log session/i }))

    // The form resets duration/effort/pain/notes after a successful submit
    // (date and session type intentionally carry over to the next entry).
    await waitFor(() => expect(screen.getByLabelText(/notes/i)).toHaveValue(''))
    expect(screen.getByLabelText(/duration/i)).toHaveValue(null)
    expect(screen.getByLabelText(/effort/i)).toHaveValue(null)
    expect(screen.getByLabelText(/pain/i)).toHaveValue(null)
  })

  it('changing the date field updates its value', async () => {
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)

    const dateInput = screen.getByLabelText(/^date$/i)
    await user.clear(dateInput)
    await user.type(dateInput, '2027-02-01')
    expect(dateInput).toHaveValue('2027-02-01')
  })

  it('records a voice note and shows the uploaded status', async () => {
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)

    const recordButton = screen.getByRole('button', { name: /record a voice note/i })
    await user.click(recordButton)
    expect(await screen.findByRole('button', { name: /stop recording/i })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /stop recording/i }))
    expect(await screen.findByText(/uploaded/i)).toBeInTheDocument()
  })

  it('keeps a recording whose upload failed, so it can be sent again', async () => {
    server.use(
      http.post(`${API_BASE_URL}/uploads/presign`, () => HttpResponse.json({}, { status: 500 }), {
        once: true,
      }),
    )

    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)

    await user.click(screen.getByRole('button', { name: /record a voice note/i }))
    await user.click(await screen.findByRole('button', { name: /stop recording/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Not uploaded. The server had a problem.')
    await user.click(screen.getByRole('button', { name: 'Upload it again' }))
    expect(await screen.findByText(/it'll appear in Review/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Upload it again' })).toBeNull()
  })

  it('sends "also did" types with the session', async () => {
    let sent: Record<string, unknown> | null = null
    server.use(
      http.post(`${API_BASE_URL}/sessions`, async ({ request }) => {
        sent = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...sent, session_id: 'x', extra_types: sent.extra_types }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)
    await user.selectOptions(screen.getByLabelText(/session type/i), 'limit_boulder')
    await user.click(screen.getByLabelText('Fingerboard'))
    await user.click(screen.getByLabelText('Prehab'))
    await user.click(screen.getByRole('button', { name: /log session/i }))
    await vi.waitFor(() => expect(sent).not.toBeNull())
    expect(sent!.session_type).toBe('limit_boulder')
    expect(sent!.extra_types).toEqual(['fingerboard', 'prehab'])
  })

  it('turns a pasted note into a draft and notifies the app', async () => {
    const onDraftCreated = vi.fn()
    const user = userEvent.setup()
    render(<LogPage onDraftCreated={onDraftCreated} />)
    await screen.findByText(/2027-01-06/)
    const button = screen.getByRole('button', { name: /turn into a draft/i })
    expect(button).toBeDisabled()
    await user.type(screen.getByLabelText(/^note$/i), '40 min ARC then prehab')
    await user.click(button)
    expect(await screen.findByText(/draft ready/i)).toBeInTheDocument()
    expect(onDraftCreated).toHaveBeenCalled()
    expect(screen.getByLabelText(/^note$/i)).toHaveValue('')
  })

  it('shows an error if the note fails', async () => {
    server.use(http.post(`${API_BASE_URL}/sessions/from-note`, () => HttpResponse.json({}, { status: 500 })))
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)
    await user.type(screen.getByLabelText(/^note$/i), 'x')
    await user.click(screen.getByRole('button', { name: /turn into a draft/i }))
    expect(await screen.findByText(/no draft made\. the server had a problem/i)).toBeInTheDocument()
  })

  it('lists sessions with friendly labels and also-did types', async () => {
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json([{ ...sampleSession, session_type: 'limit_boulder', extra_types: ['prehab'] }]),
      ),
    )
    render(<LogPage />)
    expect(await screen.findByText(/Limit boulder \+ Prehab/)).toBeInTheDocument()
  })

  it('says so when a session could not be saved, and keeps what was typed', async () => {
    server.use(http.post(`${API_BASE_URL}/sessions`, () => new HttpResponse(null, { status: 500 })))
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)
    await user.type(screen.getByLabelText(/notes/i), 'felt strong')
    await user.click(screen.getByRole('button', { name: /log session/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/not saved/i)
    expect(screen.getByLabelText(/notes/i)).toHaveValue('felt strong')

    server.use(
      http.post(`${API_BASE_URL}/sessions`, () => HttpResponse.json(sampleSession, { status: 201 })),
    )
    await user.click(screen.getByRole('button', { name: /log session/i }))
    expect(await screen.findByText('Session logged.')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('a saved session is not reported as failed when only the list refresh fails', async () => {
    const user = userEvent.setup()
    render(<LogPage />)
    await screen.findByText(/2027-01-06/)
    server.use(http.get(`${API_BASE_URL}/sessions`, () => new HttpResponse(null, { status: 500 })))
    await user.click(screen.getByRole('button', { name: /log session/i }))
    expect(await screen.findByText('Session logged.')).toBeInTheDocument()
    expect(await screen.findByText(/couldn't load recent sessions/i)).toBeInTheDocument()
  })

  it('explains when the microphone is blocked', async () => {
    vi.spyOn(navigator.mediaDevices, 'getUserMedia').mockRejectedValueOnce(
      new DOMException('denied', 'NotAllowedError'),
    )
    const user = userEvent.setup()
    render(<LogPage />)
    await user.click(screen.getByRole('button', { name: /record a voice note/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/allow it for this app/i)
  })

  it('explains when the account is read-only', async () => {
    const detail = 'This is a read-only demo account, so nothing was changed.'
    const refuse = () => HttpResponse.json({ detail }, { status: 403 })
    server.use(
      http.post(`${API_BASE_URL}/sessions`, refuse),
      http.post(`${API_BASE_URL}/sessions/from-note`, refuse),
      http.post(`${API_BASE_URL}/workout-entries`, refuse),
    )
    const user = userEvent.setup()
    render(<LogPage />)
    await user.click(screen.getByRole('button', { name: /log session/i }))
    await user.type(screen.getByLabelText(/^note$/i), 'easy day')
    await user.click(screen.getByRole('button', { name: /turn into a draft/i }))
    await user.click(screen.getByRole('button', { name: /save measurement/i }))
    await waitFor(() => expect(screen.getAllByText(/read-only demo account/)).toHaveLength(3))
  })

  it('blames the connection only when there was no answer', async () => {
    server.use(http.post(`${API_BASE_URL}/sessions`, () => HttpResponse.error()))
    const user = userEvent.setup()
    render(<LogPage />)
    await user.click(screen.getByRole('button', { name: /log session/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/check your connection/i)

    server.use(http.post(`${API_BASE_URL}/sessions`, () => HttpResponse.json({}, { status: 500 })))
    await user.click(screen.getByRole('button', { name: /log session/i }))
    expect(await screen.findByText(/server had a problem/i)).not.toHaveTextContent(/connection/i)
  })
})
