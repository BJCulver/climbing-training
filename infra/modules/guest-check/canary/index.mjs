import { synthetics } from '@aws/synthetics-playwright' // comes with the runtime
import { check } from './check.mjs'

export const handler = async () => {
  try {
    const browser = await synthetics.launch()
    const page = await synthetics.newPage(browser)
    await check(page, (name, run) => synthetics.executeStep(name, run), process.env.WEB_URL)
  } finally {
    await synthetics.close()
  }
}
