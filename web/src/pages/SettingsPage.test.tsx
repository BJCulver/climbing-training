import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vitest'
import { SessionTypesProvider } from '../components/SessionTypesProvider'
import { API_BASE_URL, type SessionTypeDef } from '../lib/api'
import { DEFAULT_SESSION_TYPES } from '../lib/sessionTypes'
import { sampleDraft, sampleSession } from '../test/msw-handlers'
import { server } from '../test/msw-server'
import { HistoryPage } from './HistoryPage'
import { LogPage } from './LogPage'
import { ReviewPage } from './ReviewPage'
import { SettingsPage } from './SettingsPage'

const URL = `${API_BASE_URL}/session-types`

const yoga: SessionTypeDef = { key: 'yoga', label: 'Yoga', abbr: 'YOG', tracked: false, archived: false }

/** A tiny in-memory /session-types, recording what the page sends. */
function serveTypes(initial: SessionTypeDef[]) {
  let types = initial
  const sent: { method: string; key?: string; body?: unknown }[] = []
  server.use(
    http.get(URL, () => HttpResponse.json(types)),
    http.post(URL, async ({ request }) => {
      const body = (await request.json()) as Pick<SessionTypeDef, 'label' | 'abbr' | 'tracked'>
      sent.push({ method: 'POST', body })
      const created = { ...body, key: body.label.toLowerCase(), archived: false }
      types = [...types, created]
      return HttpResponse.json(created, { status: 201 })
    }),
    http.patch(`${URL}/:key`, async ({ request, params }) => {
      const body = (await request.json()) as Partial<SessionTypeDef>
      sent.push({ method: 'PATCH', key: String(params.key), body })
      types = types.map((t) => (t.key === params.key ? { ...t, ...body } : t))
      return HttpResponse.json(types.find((t) => t.key === params.key))
    }),
    http.delete(`${URL}/:key`, ({ params }) => {
      sent.push({ method: 'DELETE', key: String(params.key) })
      types = types.filter((t) => t.key !== params.key)
      return new HttpResponse(null, { status: 204 })
    }),
  )
  return sent
}

const show = (page = <SettingsPage />) => render(<SessionTypesProvider>{page}</SessionTypesProvider>)
const list = () => within(screen.getByRole('region', { name: 'Session types' }))

describe('SettingsPage', () => {
  it('lists types with their codes and marks the ones outside the plan', async () => {
    serveTypes([DEFAULT_SESSION_TYPES[1], yoga])
    show()
    expect(await screen.findByText('YOG')).toBeInTheDocument()
    expect(list().getByText('RD')).toBeInTheDocument()
    expect(list().getAllByText('Not in the plan')).toHaveLength(1)
    expect(screen.queryByRole('region', { name: 'Hidden types' })).toBeNull()
  })

  it('adds a type, suggesting a short code', async () => {
    const sent = serveTypes(DEFAULT_SESSION_TYPES)
    show()
    const form = within(screen.getByRole('form', { name: 'Add a type' }))
    expect(form.getByRole('button', { name: 'Add type' })).toBeDisabled()
    await userEvent.type(form.getByLabelText('Name'), ' Campus ')
    expect(form.getByLabelText('Short code')).toHaveAttribute('placeholder', 'CAM')
    await userEvent.click(form.getByRole('button', { name: 'Add type' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Added Campus.')
    expect(sent).toEqual([{ method: 'POST', body: { label: 'Campus', abbr: 'CAM', tracked: true } }])
    expect(list().getByText('Campus')).toBeInTheDocument()
    expect(form.getByLabelText('Name')).toHaveValue('')
  })

  it('edits name, code and plan setting', async () => {
    const sent = serveTypes([yoga])
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit Yoga' }))
    const form = within(screen.getByRole('form', { name: 'Edit Yoga' }))
    await userEvent.clear(form.getByLabelText('Name'))
    await userEvent.type(form.getByLabelText('Name'), 'Stretching')
    await userEvent.clear(form.getByLabelText('Short code'))
    await userEvent.type(form.getByLabelText('Short code'), 'ST')
    await userEvent.click(form.getByRole('checkbox', { name: 'Counts toward the plan' }))
    await userEvent.click(form.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Saved Stretching.')
    expect(sent).toEqual([
      { method: 'PATCH', key: 'yoga', body: { label: 'Stretching', abbr: 'ST', tracked: true } },
    ])
    expect(list().getByText('Stretching')).toBeInTheDocument()
  })

  it('cancelling an edit sends nothing', async () => {
    const sent = serveTypes([yoga])
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit Yoga' }))
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(list().getByText('Yoga')).toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it('hides a type and brings it back', async () => {
    const sent = serveTypes([yoga])
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit Yoga' }))
    await userEvent.click(screen.getByRole('button', { name: 'Hide' }))
    const show_ = await screen.findByRole('button', { name: 'Show Yoga' })
    expect(list().queryByText('Yoga')).toBeNull()
    await userEvent.click(show_)
    expect(await screen.findByRole('button', { name: 'Edit Yoga' })).toBeInTheDocument()
    expect(sent.map((s) => s.body)).toEqual([{ archived: true }, { archived: false }])
  })

  it('deletes an unused type', async () => {
    const sent = serveTypes([DEFAULT_SESSION_TYPES[0], yoga])
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit Yoga' }))
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Deleted Yoga.')
    expect(list().queryByText('Yoga')).toBeNull()
    expect(sent).toEqual([{ method: 'DELETE', key: 'yoga' }])
  })

  it("shows the API's reason when it refuses, and keeps the form open", async () => {
    serveTypes([yoga])
    server.use(
      http.delete(`${URL}/:key`, () =>
        HttpResponse.json({ detail: 'Used in sessions — hide it instead' }, { status: 409 }),
      ),
    )
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit Yoga' }))
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Used in sessions — hide it instead')
    expect(screen.getByRole('form', { name: 'Edit Yoga' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('reports other failures and a list that would not load', async () => {
    server.use(
      http.get(URL, () => new HttpResponse(null, { status: 500 })),
      http.post(URL, () => new HttpResponse(null, { status: 500 })),
    )
    show()
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't load your session types")
    await userEvent.type(screen.getByLabelText('Name'), 'Campus')
    await userEvent.click(screen.getByRole('button', { name: 'Add type' }))
    expect(await screen.findByText('The server had a problem. Try again in a minute.')).toBeInTheDocument()
  })
})

describe('other pages use the same list', () => {
  const hiddenPrehab = { ...DEFAULT_SESSION_TYPES[6], archived: true }

  it('Log offers visible types, starting on the first', async () => {
    serveTypes([yoga, DEFAULT_SESSION_TYPES[1], hiddenPrehab])
    show(<LogPage />)
    const select = await screen.findByRole('combobox', { name: 'Session type' })
    await screen.findByRole('option', { name: 'Yoga' })
    expect(select).toHaveValue('yoga')
    expect(within(select).getAllByRole('option').map((o) => o.textContent)).toEqual(['Yoga', 'Rope day'])
    expect(screen.queryByRole('checkbox', { name: 'Prehab' })).toBeNull()
  })

  it('Review still offers a hidden type the draft already has', async () => {
    serveTypes([yoga, hiddenPrehab])
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json([{ ...sampleDraft, session_type: 'prehab' }]),
      ),
    )
    show(<ReviewPage />)
    await screen.findByRole('option', { name: 'Yoga' })
    expect(screen.getByRole('combobox', { name: 'Session type' })).toHaveValue('prehab')
  })

  it('History names and explains a hidden type that is still on the calendar', async () => {
    serveTypes([yoga, hiddenPrehab, { ...DEFAULT_SESSION_TYPES[5], archived: true }])
    server.use(
      http.get(`${API_BASE_URL}/sessions`, () =>
        HttpResponse.json([{ ...sampleSession, session_type: 'prehab' }]),
      ),
    )
    show(<HistoryPage />)
    await screen.findByText('Yoga')
    expect(screen.getByRole('button', { name: /Prehab/ })).toHaveTextContent('PH')
    expect(screen.getByText('Prehab')).toBeInTheDocument() // legend
    expect(screen.queryByText('Fingerboard')).toBeNull()
  })
})
