// What a visitor with the guest login does. AWS runs this on a schedule
// (index.mjs); `npm run check:live` in web/ runs the same steps from a computer.
//
// The login is public: it's in the README.
const EMAIL = 'guest@example.com'
const PASSWORD = 'Climb-Guest-2027'

/** `step(name, fn)` runs each part and fails the check if it throws. */
export async function check(page, step, url) {
  page.setDefaultTimeout(20_000)
  const tab = (name) => page.getByRole('navigation').getByRole('button', { name })

  await step('sign-in', async () => {
    await page.goto(url)
    await page.getByRole('button', { name: /sign in/i }).click()
    // Cognito's page has a hidden second copy of its form, and may ask for the password separately.
    const password = page.locator('input[name=password]:visible')
    await page.locator('input[name=username]:visible').fill(EMAIL)
    if (!(await password.count())) {
      await page.locator('button[type=submit]:visible, input[type=submit]:visible').first().click()
    }
    await password.fill(PASSWORD)
    await password.press('Enter')
    await page.getByRole('note').waitFor() // the read-only banner
  })

  // Not this week's plan: the guest's plan runs out, but its history stays.
  await step('read-history', async () => {
    await tab('History').click()
    await page.getByRole('grid').getByRole('button').first().waitFor()
  })

  await step('refuse-changes', async () => {
    await tab('Log').click()
    const [answer] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith('/sessions')),
      page.getByRole('button', { name: 'Log session' }).click(),
    ])
    if (answer.status() !== 403) {
      throw new Error(`The guest account should be read-only, but saving answered ${answer.status()}`)
    }
  })
}
