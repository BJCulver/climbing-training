import { expect, test, type Page } from '@playwright/test'

/** The lowest WCAG contrast between each element's text and the solid background behind it. */
function lowestContrast(els: Element[]): number {
  const rgba = (color: string) => {
    const ctx = document.createElement('canvas').getContext('2d')!
    ctx.fillStyle = color
    ctx.fillRect(0, 0, 1, 1)
    return [...ctx.getImageData(0, 0, 1, 1).data]
  }
  const luminance = (color: number[]) => {
    const [r, g, b] = color.map((v) => {
      const c = v / 255
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const ratios = els.map((el) => {
    let behind: Element | null = el
    while (behind && rgba(getComputedStyle(behind).backgroundColor)[3] < 255) {
      behind = behind.parentElement
    }
    const text = luminance(rgba(getComputedStyle(el).color))
    const back = luminance(rgba(behind ? getComputedStyle(behind).backgroundColor : 'white'))
    return (Math.max(text, back) + 0.05) / (Math.min(text, back) + 0.05)
  })
  return Math.min(...ratios)
}

async function openTab(page: Page, name: string) {
  // Aerobic Base week 2, so the plan has missed and in-progress cells.
  await page.clock.setFixedTime(new Date('2027-01-06T12:00:00-05:00'))
  await page.addInitScript(() =>
    localStorage.setItem(
      'climbing.auth.tokens',
      JSON.stringify({ accessToken: 'e2e', refreshToken: 'e2e', expiresAt: 4e12 }),
    ),
  )
  await page.goto('/')
  await page.getByRole('navigation').getByRole('button', { name }).click()
}

async function expectReadable(page: Page, selectors: string[]) {
  for (const selector of selectors) {
    await expect(page.locator(selector).first()).toBeVisible()
    const lowest = await page.locator(selector).evaluateAll(lowestContrast)
    expect(lowest, selector).toBeGreaterThanOrEqual(4.5)
  }
}

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(`${colorScheme} mode`, () => {
    test.use({ colorScheme })

    test('plan statuses are readable', async ({ page }) => {
      await openTab(page, 'Plan')
      await expect(page.locator('.ag-cell.plan-cell-missed').first()).toBeVisible()
      await expectReadable(page, ['.plan-legend span', '.ag-cell', '.ag-header-cell-text'])
    })

    test('history colors are readable', async ({ page }) => {
      await openTab(page, 'History')
      // The scale shows every level in the same colors as the calendar.
      for (const metric of ['Pain', 'Effort']) {
        await page.locator('.segmented').getByText(metric, { exact: true }).click()
        await expect(page.locator('.cal-scale li')).toHaveCount(11)
        await expectReadable(page, ['.cal-scale li', '.segmented label', '.cal-none'])
      }
    })
  })
}
