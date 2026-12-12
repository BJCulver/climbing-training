import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_BASE_URL, type WeekPlan } from '../lib/api'
import { sampleWeek } from '../test/msw-handlers'
import { server } from '../test/msw-server'
import { PlanPage } from './PlanPage'

// A week safely in the past, so it counts as started regardless of today's date.
const startedWeek: WeekPlan = {
  ...sampleWeek,
  week: { ...sampleWeek.week, week_start_date: '2020-01-06', week_end_date: '2020-01-12' },
  prescription: {
    ...sampleWeek.prescription,
    targets: [
      { session_type: 'prehab', count: 2, max_count: null, description: '' },
      { session_type: 'limit_boulder', count: 1, max_count: 2, description: '' },
    ],
  },
}

const deload = (start: string): WeekPlan => ({
  ...sampleWeek,
  block_name: 'Deload',
  week: { ...sampleWeek.week, week_start_date: start, label: `Deload ${start}`, block_template_id: 'tmpl-deload', week_number: 1 },
  prescription: {
    targets: [{ session_type: 'prehab', count: 2, max_count: null, description: '' }],
    progression_rule: '',
    notes: '',
  },
  adherence: { ...sampleWeek.adherence, targets: [], callouts: [], unplanned: {} },
})

function serveWeeks(weeks: WeekPlan[]) {
  server.use(http.get(`${API_BASE_URL}/plan/weeks`, () => HttpResponse.json(weeks)))
}

describe('PlanPage', () => {
  it('renders one row per week with targets and progress', async () => {
    serveWeeks([startedWeek, deload('2099-01-25')])
    render(<PlanPage />)
    expect(await screen.findByText('Base 2')).toBeInTheDocument() // short names fit a phone
    expect(screen.getByText('Deload 1')).toBeInTheDocument()
    expect(screen.getByText('0 / 2')).toBeInTheDocument() // started week: done / target
    expect(screen.getByText('1 / 1–2')).toBeInTheDocument()
  })

  it('keeps weeks in calendar order — clicking a header does not sort', async () => {
    serveWeeks([startedWeek, deload('2099-01-25')])
    render(<PlanPage />)
    await screen.findByText('Base 2')
    const order = () =>
      [...document.querySelectorAll('.ag-pinned-left-cols-container .ag-row')].map((r) => r.textContent)
    const before = order()
    const header = screen.getByRole('columnheader', { name: 'Week' })
    await userEvent.click(header)
    await userEvent.click(header)
    expect(order()).toEqual(before)
    expect(header).not.toHaveAttribute('aria-sort')
  })

  it('colors started cells by status', async () => {
    serveWeeks([startedWeek])
    render(<PlanPage />)
    const cell = await screen.findByText('0 / 2')
    expect(cell.closest('.plan-cell-at_risk')).not.toBeNull()
  })

  it('edits a target and reports that shared weeks change too', async () => {
    let put: { url: string; body: unknown } | null = null
    serveWeeks([deload('2099-01-25'), deload('2099-03-01')])
    server.use(
      http.put(`${API_BASE_URL}/plan/templates/:t/weeks/:n/targets/:type`, async ({ request }) => {
        put = { url: new URL(request.url).pathname, body: await request.json() }
        return HttpResponse.json({ targets: [], progression_rule: '', notes: '' })
      }),
    )
    const user = userEvent.setup()
    render(<PlanPage />)
    // Scoped to the grid: the legend above it also contains a literal "2".
    // Both deload rows share a template week, so both carry the ↻ marker.
    expect(await screen.findAllByText('Deload 1 ↻')).toHaveLength(2)
    const cells = await within(await screen.findByRole('grid')).findAllByText('2')
    await user.click(cells[0])
    const editor = await screen.findByRole('textbox')
    await user.clear(editor)
    await user.type(editor, '1-3{Enter}')

    await waitFor(() => expect(put).not.toBeNull())
    expect(put!.url).toBe('/plan/templates/tmpl-deload/weeks/1/targets/prehab')
    expect(put!.body).toEqual({ count: 1, max_count: 3 })
    expect(await screen.findByRole('status')).toHaveTextContent('also applies to 1 other Deload week')
  })

  it('rejects text that isn’t a target without saving', async () => {
    let saved = false
    serveWeeks([deload('2099-01-25')])
    server.use(
      http.put(`${API_BASE_URL}/plan/templates/:t/weeks/:n/targets/:type`, () => {
        saved = true
        return HttpResponse.json({})
      }),
    )
    const user = userEvent.setup()
    render(<PlanPage />)
    await user.click(await within(await screen.findByRole('grid')).findByText('2'))
    const editor = await screen.findByRole('textbox')
    await user.clear(editor)
    await user.type(editor, 'lots{Enter}')
    expect(await screen.findByRole('status')).toHaveTextContent(`"lots" isn't a target`)
    expect(saved).toBe(false)
  })

  it('shows save errors', async () => {
    serveWeeks([startedWeek])
    server.use(
      http.put(`${API_BASE_URL}/plan/templates/:t/weeks/:n/targets/:type`, () =>
        HttpResponse.json({}, { status: 422 }),
      ),
    )
    const user = userEvent.setup()
    render(<PlanPage />)
    await user.click(await screen.findByText('0 / 2'))
    const editor = await screen.findByRole('textbox')
    await user.clear(editor)
    await user.type(editor, '3{Enter}')
    expect(await screen.findByRole('status')).toHaveTextContent(/couldn't save.*422/i)
  })

  it('shows load errors', async () => {
    server.use(http.get(`${API_BASE_URL}/plan/weeks`, () => HttpResponse.json({}, { status: 500 })))
    render(<PlanPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/couldn't load the plan/i)
  })
})
