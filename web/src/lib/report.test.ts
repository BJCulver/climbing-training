import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { server } from '../test/msw-server'
import { API_BASE_URL } from './api'

let sent: { where: string; message: string; stack: string }[]
let report: typeof import('./report')

beforeEach(async () => {
  localStorage.clear()
  sent = []
  server.use(
    http.post(`${API_BASE_URL}/client-errors`, async ({ request }) => {
      sent.push((await request.json()) as (typeof sent)[number])
      return new HttpResponse(null, { status: 204 })
    }),
  )
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.resetModules() // a fresh count of what's been reported
  report = await import('./report')
})
afterEach(() => vi.restoreAllMocks())

const settle = () => new Promise((resolve) => setTimeout(resolve, 50))

describe('failure', () => {
  it('reports a bug and admits it', async () => {
    expect(report.failure('save session', new TypeError('x is undefined'))).toMatch(/went wrong in the app/)
    await vi.waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({ where: expect.stringMatching(/^save session at 2/), message: 'x is undefined' })
    expect(sent[0].stack).toContain('report.test')
  })

  it('reports a request the API rejected without explaining', async () => {
    const { ApiError } = await import('./errors')
    report.reportError('save', new ApiError('POST /x failed: 422', 422, null))
    await vi.waitFor(() => expect(sent).toHaveLength(1))
  })

  it("doesn't report what isn't a bug in the app", async () => {
    const errors = await import('./errors')
    expect(report.failure('a', new errors.NetworkError(null))).toMatch(/connection/)
    expect(report.failure('b', new errors.ApiError('', 409, 'In use'))).toBe('In use')
    expect(report.failure('c', new errors.ApiError('', 503, null))).toMatch(/server had a problem/)
    await settle()
    expect(sent).toEqual([])
  })

  it('sends each error once, trims it, and stops after ten', async () => {
    report.reportError('loop', new Error('same'))
    report.reportError('loop', new Error('same'))
    for (let i = 0; i < 20; i++) report.reportError('loop', `${i}${'x'.repeat(900)}`)
    await settle()
    expect(sent).toHaveLength(10)
    expect(sent[1].message).toHaveLength(500)
  })

  it("saves a report it can't send, without retrying in a loop, and sends it later", async () => {
    let calls = 0
    server.use(
      http.post(
        `${API_BASE_URL}/client-errors`,
        () => {
          calls++
          return HttpResponse.json({ message: 'Unauthorized' }, { status: 401 })
        },
        { once: true },
      ),
    )
    report.reportError('start signing in', new Error('boom'))
    await vi.waitFor(() => expect(localStorage.getItem('climbing.unsent-errors')).toContain('boom'))
    await settle()
    expect(calls).toBe(1)
    expect(sent).toEqual([])

    report.sendSavedReports()
    await vi.waitFor(() => expect(sent.map((e) => e.message)).toEqual(['boom']))
    expect(localStorage.getItem('climbing.unsent-errors')).toBeNull()
  })

  it('keeps only a few, and copes with saved reports it cannot read', async () => {
    server.use(http.post(`${API_BASE_URL}/client-errors`, () => HttpResponse.error()))
    for (let i = 0; i < 8; i++) report.reportError('x', new Error(`e${i}`))
    await settle()
    expect(JSON.parse(localStorage.getItem('climbing.unsent-errors')!)).toHaveLength(5)

    localStorage.setItem('climbing.unsent-errors', '{oops')
    report.sendSavedReports()
    expect(localStorage.getItem('climbing.unsent-errors')).toBeNull()
  })

  it('catches errors nothing else did', async () => {
    report.reportUncaughtErrors()
    window.dispatchEvent(new ErrorEvent('error', { error: new Error('stray') }))
    window.dispatchEvent(Object.assign(new Event('unhandledrejection'), { reason: new Error('lost') }))
    await vi.waitFor(() => expect(sent.map((e) => e.message).sort()).toEqual(['lost', 'stray']))
  })
})
