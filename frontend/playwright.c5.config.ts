import { defineConfig, devices } from '@playwright/test'

const frontend = 'http://127.0.0.1:18716'

export default defineConfig({
  testDir: './tests/c5',
  workers: 1,
  timeout: 90_000,
  outputDir: 'test-results/c5/artifacts',
  reporter: [['list'], ['json', { outputFile: 'test-results/c5/report.json' }]],
  use: {
    baseURL: frontend,
    browserName: 'chromium',
    channel: process.env.PLAYWRIGHT_BROWSER_CHANNEL || undefined,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1280, height: 900 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
  webServer: {
    command: 'node ./node_modules/vite/bin/vite.js --config vite.c5.config.ts --host 127.0.0.1 --port 18716 --strictPort',
    url: frontend,
    reuseExistingServer: false,
    env: { VITE_QUERY_LANGUAGE: 'true', VITE_SEARCH_MODE: 'api', VITE_API_BASE_URL: '' },
  },
})
