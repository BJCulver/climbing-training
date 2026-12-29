// Runs the scheduled guest check (infra/modules/guest-check) from this computer.
import { chromium } from '@playwright/test'
import { check } from '../../infra/modules/guest-check/canary/check.mjs'

const url = process.env.WEB_URL ?? 'https://climbing-training.culver-climbs.workers.dev'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage()
  await check(page, async (name, run) => {
    await run()
    console.log(`ok: ${name}`)
  }, url)
} finally {
  await browser.close()
}
