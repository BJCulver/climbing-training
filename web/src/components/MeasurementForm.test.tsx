import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_BASE_URL } from '../lib/api'
import { server } from '../test/msw-server'
import { MeasurementForm } from './MeasurementForm'

function captureEntries() {
  const sent: Record<string, unknown>[] = []
  server.use(
    http.post(`${API_BASE_URL}/workout-entries`, async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>
      sent.push(body)
      return HttpResponse.json({ entry_id: 'e', session_id: null, ...body }, { status: 201 })
    }),
  )
  return sent
}

describe('MeasurementForm', () => {
  it('saves numeric metrics under the preset keys, skipping blanks', async () => {
    const sent = captureEntries()
    const user = userEvent.setup()
    render(<MeasurementForm />)

    await user.type(screen.getByLabelText(/added weight/i), '25')
    await user.type(screen.getByLabelText(/hang \(sec\)/i), '10')
    await user.type(screen.getByLabelText(/rpe/i), '8')
    await user.click(screen.getByRole('button', { name: /save measurement/i }))

    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({
      exercise: 'Max Hang - Half Crimp 20mm',
      metrics: { added_weight_lb: 25, hang_duration_sec: 10 },
      rpe: 8,
    })
    expect(await screen.findByText('Saved.')).toBeInTheDocument()
    expect(screen.getByLabelText(/added weight/i)).toHaveValue(null)
  })

  it('switches fields with the exercise and keeps text metrics as text', async () => {
    const sent = captureEntries()
    const user = userEvent.setup()
    render(<MeasurementForm />)

    await user.selectOptions(screen.getByLabelText('Exercise'), 'Limit Boulder')
    expect(screen.queryByLabelText(/added weight/i)).toBeNull()
    await user.type(screen.getByLabelText(/top grade/i), 'V6')
    await user.click(screen.getByRole('button', { name: /save measurement/i }))

    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0].metrics).toEqual({ top_grade: 'V6' })
  })

  it('shows an error when saving fails', async () => {
    server.use(http.post(`${API_BASE_URL}/workout-entries`, () => HttpResponse.json({}, { status: 500 })))
    const user = userEvent.setup()
    render(<MeasurementForm />)
    await user.click(screen.getByRole('button', { name: /save measurement/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not saved. The server had a problem.')
  })

  it('lets the measurement date be changed', async () => {
    const sent = captureEntries()
    const user = userEvent.setup()
    render(<MeasurementForm />)
    const date = screen.getByLabelText(/measurement date/i)
    await user.clear(date)
    await user.type(date, '2027-02-01')
    await user.click(screen.getByRole('button', { name: /save measurement/i }))
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0].date).toBe('2027-02-01')
  })
})
