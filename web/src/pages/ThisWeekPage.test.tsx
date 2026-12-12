import { render, screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_BASE_URL } from '../lib/api'
import { server } from '../test/msw-server'
import { ThisWeekPage } from './ThisWeekPage'

describe('ThisWeekPage', () => {
  it('shows the block, status, and deviation callouts', async () => {
    render(<ThisWeekPage />)
    expect(await screen.findByRole('heading', { name: 'Aerobic Base · week 2' })).toBeInTheDocument()
    expect(screen.getByText('Behind')).toBeInTheDocument()
    const deviations = screen.getByRole('list', { name: 'Deviations' })
    expect(within(deviations).getByText('2 more prehab needed, only 1 day left')).toBeInTheDocument()
  })

  it('shows each target with progress, including a range when there is a cap', async () => {
    render(<ThisWeekPage />)
    const targets = await screen.findByRole('list', { name: 'Targets' })
    expect(within(targets).getByText(/0\/2/)).toBeInTheDocument()
    expect(within(targets).getByText(/1\/1–2/)).toBeInTheDocument()
    expect(within(targets).getByText('(behind)')).toBeInTheDocument()
  })

  it('lists past weeks with their outcome, excluding the current week', async () => {
    render(<ThisWeekPage />)
    const past = await screen.findByRole('region', { name: 'Past weeks' })
    expect(within(past).getByText('Aerobic Base - Wk1 (Cycle 1)')).toBeInTheDocument()
    expect(within(past).queryByText('Aerobic Base - Wk2 (Cycle 1)')).toBeNull()
    expect(within(past).getByText('Missed prehab: 0/2')).toBeInTheDocument()
  })

  it('sends the local date so "this week" matches the user’s timezone', async () => {
    let todayParam: string | null = null
    server.use(
      http.get(`${API_BASE_URL}/plan/week`, ({ request }) => {
        todayParam = new URL(request.url).searchParams.get('today')
        return HttpResponse.json(null)
      }),
    )
    render(<ThisWeekPage />)
    expect(await screen.findByText(/no plan scheduled/i)).toBeInTheDocument()
    expect(todayParam).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })

  it('shows an error if the plan fails to load', async () => {
    server.use(http.get(`${API_BASE_URL}/plan/week`, () => HttpResponse.json({}, { status: 500 })))
    render(<ThisWeekPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/couldn't load your plan/i)
  })
})
