import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_BASE_URL } from '../lib/api'
import { server } from '../test/msw-server'
import { TestsPage } from './TestsPage'

describe('TestsPage', () => {
  it('defaults to the next upcoming checkpoint and shows existing results', async () => {
    render(<TestsPage />)
    await waitFor(() => expect(screen.getByLabelText('Checkpoint')).toHaveValue('cp2'))
    const results = screen.getByRole('region', { name: 'Results so far' })
    expect(within(results).getByText(/152 lb/)).toBeInTheDocument()
  })

  it('records a result with the test’s unit', async () => {
    let sent: Record<string, string> | null = null
    server.use(
      http.post(`${API_BASE_URL}/benchmarks/results`, async ({ request }) => {
        sent = (await request.json()) as Record<string, string>
        return HttpResponse.json({ result_id: 'r2', notes: null, ...sent }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    render(<TestsPage />)
    await waitFor(() => expect(screen.getByLabelText('Checkpoint')).toHaveValue('cp2'))

    await user.selectOptions(screen.getByLabelText('Test'), '3 Rep Max Deadlift')
    await user.type(screen.getByLabelText(/result \(lb\)/i), '275')
    await user.click(screen.getByRole('button', { name: 'Save result' }))

    await waitFor(() => expect(sent).not.toBeNull())
    expect(sent).toMatchObject({ checkpoint_id: 'cp2', test_name: '3 Rep Max Deadlift', result: '275', unit: 'lb' })
    expect(await screen.findByText(/275 lb/)).toBeInTheDocument()
  })

  it('surfaces save errors', async () => {
    server.use(http.post(`${API_BASE_URL}/benchmarks/results`, () => HttpResponse.json({}, { status: 422 })))
    const user = userEvent.setup()
    render(<TestsPage />)
    await waitFor(() => expect(screen.getByLabelText('Checkpoint')).toHaveValue('cp2'))
    await user.type(screen.getByLabelText(/^result \(/i), '1')
    await user.click(screen.getByRole('button', { name: 'Save result' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not saved. Something went wrong in the app.')
  })

  it('surfaces load errors', async () => {
    server.use(http.get(`${API_BASE_URL}/benchmarks/checkpoints`, () => HttpResponse.json({}, { status: 500 })))
    render(<TestsPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't load your tests. The server had a problem.")
    expect(screen.queryByText('No results yet.')).toBeNull()
  })

  it('saves a result once when double-tapped', async () => {
    let saves = 0
    server.use(
      http.post(`${API_BASE_URL}/benchmarks/results`, () => {
        saves++
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const user = userEvent.setup()
    render(<TestsPage />)
    await waitFor(() => expect(screen.getByLabelText('Checkpoint')).toHaveValue('cp2'))
    await user.type(screen.getByLabelText(/^result \(/i), '1')
    await user.dblClick(screen.getByRole('button', { name: 'Save result' }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(saves).toBe(1)
  })
})
