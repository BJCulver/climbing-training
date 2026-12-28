import { defineConfig } from '@playwright/test'

/**
 * End-to-end tests: the real app in a phone-sized Chrome, talking to the real
 * API backed by in-memory AWS (api/scripts/e2e_server.py). Own ports, so they
 * don't touch a dev server you have running.
 */
const API = 'http://localhost:8010'
const WEB = 'http://localhost:5183'

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  outputDir: './e2e/results',
  workers: 1, // the tests share one API and one user
  forbidOnly: !!process.env.CI,
  timeout: 30_000,
  expect: { timeout: 8_000 },
  use: {
    baseURL: WEB,
    channel: 'chrome', // the installed Chrome (GitHub's runners have it too)
    viewport: { width: 360, height: 740 },
    timezoneId: 'America/New_York',
    actionTimeout: 8_000,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: '.venv/bin/python -m scripts.e2e_server 8010',
      cwd: '../api',
      url: `${API}/health`,
      reuseExistingServer: false, // a fresh database every run
    },
    {
      command: 'npx vite --port 5183 --strictPort',
      url: WEB,
      // Overrides any .env.local, which may point at the live API.
      env: { VITE_API_BASE_URL: API, VITE_COGNITO_DOMAIN: '', VITE_COGNITO_CLIENT_ID: '' },
      reuseExistingServer: false,
    },
  ],
})
