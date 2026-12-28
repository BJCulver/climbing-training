import { expect, test, type Page } from '@playwright/test'

const problems: string[] = []

test.beforeEach(async ({ page }) => {
  problems.length = 0
  page.on('pageerror', (e) => problems.push(e.message))
  // Wednesday of Aerobic Base week 2, so the seeded plan always covers "today".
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
const openSettings = (page: Page) =>
  page.getByRole('button', { name: 'Settings', exact: true }).click()

async function addType(page: Page, name: string) {
  const form = page.getByRole('form', { name: 'Add a type' })
  await form.getByLabel('Name').fill(name)
  await form.getByRole('button', { name: 'Add type' }).click()
}

async function expectFitsPhone(page: Page) {
  const overflow = () =>
    page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  await expect.poll(overflow).toBeLessThanOrEqual(0)
}

test('a new session type works everywhere, from logging to hiding it', async ({ page }) => {
  await test.step('add it in Settings', async () => {
    await openSettings(page)
    await expect(page.getByText('Board / strength')).toBeVisible()
    await addType(page, 'Campus board')
    await expect(page.getByRole('status')).toHaveText('Added Campus board.')
    await expectFitsPhone(page)
  })

  await test.step('a duplicate name is refused', async () => {
    await addType(page, 'campus BOARD')
    const alert = page.getByRole('alert')
    await expect(alert).toHaveText('You already have a type called "Campus board"')
    await expect(alert).toBeInViewport()
  })

  await test.step('log a session with it', async () => {
    await openTab(page, 'Log')
    await page.getByLabel('Session type').selectOption('Campus board')
    await page.getByLabel('Effort (1-10)').fill('7')
    await page.getByRole('button', { name: 'Log session' }).click()
    await expect(page.getByText('Campus board — effort 7/10')).toBeVisible()
  })

  await test.step('History and Week show it', async () => {
    await openTab(page, 'History')
    await expect(page.getByRole('button', { name: /Campus board, effort 7/ })).toHaveText('CB')
    await expectFitsPhone(page)
    await openTab(page, 'Week')
    await expect(page.getByText('1 unplanned campus board session')).toBeVisible()
  })

  await test.step('give it a target in the plan', async () => {
    await openTab(page, 'Plan')
    await expect(page.getByRole('columnheader', { name: 'Campus board' })).toBeAttached()
    await expectFitsPhone(page)
    // The current week's row has the only progress so far for this type.
    await page.locator('[role="gridcell"][col-id="campus_board"]', { hasText: 'unplanned' }).click()
    await page.getByRole('textbox').fill('1-2')
    await page.keyboard.press('Enter')
    await expect(page.getByRole('status')).toContainText('Saved')
    await openTab(page, 'Week')
    await expect(page.getByRole('list', { name: 'Targets', exact: true })).toContainText(
      'Campus board 1 / 1–2 (done)',
    )
  })

  await test.step("it can't be deleted while in use", async () => {
    await openSettings(page)
    await page.getByRole('button', { name: 'Edit Campus board' }).click()
    await page.getByRole('button', { name: 'Delete' }).click()
    const alert = page.getByRole('alert')
    await expect(alert).toHaveText('Used in sessions and your plan — hide it instead')
    await expect(alert).toBeInViewport()
  })

  await test.step('renaming it renames past sessions', async () => {
    await page.getByRole('form', { name: 'Edit Campus board' }).getByLabel('Name').fill('Campusing')
    await page.getByRole('button', { name: 'Save' }).click()
    await expect(page.getByRole('status')).toHaveText('Saved Campusing.')
    await openTab(page, 'History')
    await expect(page.getByRole('button', { name: /Campusing, effort 7/ })).toBeVisible()
  })

  await test.step('hiding it removes it from Log but not from History, even after a reload', async () => {
    await openSettings(page)
    await page.getByRole('button', { name: 'Edit Campusing' }).click()
    await page.getByRole('button', { name: 'Hide' }).click()
    await expect(page.getByRole('button', { name: 'Show Campusing' })).toBeVisible()
    await page.reload()
    await openTab(page, 'History')
    await expect(page.getByRole('button', { name: /Campusing, effort 7/ })).toBeVisible()
    await openTab(page, 'Log')
    const options = page.getByLabel('Session type').locator('option')
    await expect(options).toHaveCount(9)
    await expect(options.filter({ hasText: 'Campusing' })).toHaveCount(0)
  })
})

test('a type that was never used can be deleted', async ({ page }) => {
  await openSettings(page)
  await addType(page, 'Yoga')
  await page.getByRole('button', { name: 'Edit Yoga' }).click()
  await page.getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByRole('status')).toHaveText('Deleted Yoga.')
  await expect(page.getByRole('button', { name: 'Edit Yoga' })).toHaveCount(0)
})
