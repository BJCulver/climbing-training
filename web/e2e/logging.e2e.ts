import { expect, test, type Page } from '@playwright/test'

const problems: string[] = []

test.use({ permissions: ['microphone'], launchOptions: { args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] } })

test.beforeEach(async ({ page }) => {
  problems.length = 0
  page.on('pageerror', (e) => problems.push(e.message))
  await page.clock.setFixedTime(new Date('2027-01-06T12:00:00-05:00'))
  await page.addInitScript(() =>
    localStorage.setItem(
      'climbing.auth.tokens',
      JSON.stringify({ accessToken: 'e2e', refreshToken: 'e2e', expiresAt: 4e12 }),
    ),
  )
  await page.goto('/')
})
test.afterEach(() => expect(problems).toEqual([]))

const openTab = (page: Page, name: string) =>
  page.getByRole('navigation').getByRole('button', { name }).click()

test('a logged session can be corrected, moved and deleted', async ({ page }) => {
  await openTab(page, 'Log')
  const form = page.getByRole('form', { name: 'Log a session' })
  await form.getByLabel('Session type').selectOption('Rope day')
  await form.getByLabel('Effort').fill('9')
  await form.getByRole('button', { name: 'Log session' }).click()
  await expect(page.getByText('Session logged.')).toBeVisible()

  await openTab(page, 'History')
  await page.getByRole('button', { name: /Jan 6: Rope day.*effort 9/ }).click()
  await page.getByRole('button', { name: 'Edit session' }).click()
  const editor = page.getByRole('form', { name: 'Edit session' })
  await editor.getByLabel('Effort').fill('4')
  await editor.getByLabel('Date').fill('2027-01-05')
  await editor.getByRole('button', { name: 'Save changes' }).click()

  const moved = page.getByRole('button', { name: /Jan 5: Rope day.*effort 4/ })
  await expect(moved).toBeVisible()
  await expect(page.getByRole('button', { name: /Jan 6: Rope day/ })).toHaveCount(0)
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)

  await page.getByRole('button', { name: 'Edit session' }).click()
  await page.getByRole('button', { name: 'Delete session' }).click()
  await page.getByRole('button', { name: 'Delete for good' }).click()
  await expect(moved).toHaveCount(0)
})

test('a recording carries on while looking at another tab', async ({ page }) => {
  await openTab(page, 'Log')
  await page.getByRole('button', { name: 'Record a voice note' }).click()
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible()
  await openTab(page, 'Week')
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeHidden()
  await openTab(page, 'Log (recording)')

  let uploaded = 0
  await page.route('**/uploads/presign', (route) =>
    route.fulfill({ json: { upload_url: 'http://localhost:5183/fake-upload', s3_key: 'k' }, headers: { 'access-control-allow-origin': '*' } }),
  )
  await page.route('**/fake-upload', (route) => {
    uploaded = route.request().postDataBuffer()?.length ?? 0
    return route.fulfill({ status: 200 })
  })
  await page.getByRole('button', { name: 'Stop recording' }).click()
  await expect(page.getByText(/^Uploaded/)).toBeVisible()
  expect(uploaded).toBeGreaterThan(0)
})
