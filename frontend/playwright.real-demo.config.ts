import { defineConfig } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'

const file = process.env.E2E_REAL_DEMO_INPUT
if (!file) throw new Error('Prepare #251 suite-input.json and set E2E_REAL_DEMO_INPUT.')
const inputPath = resolve(file)
const input = JSON.parse(readFileSync(inputPath, 'utf8'))
const url = new URL(input.origin)
if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username || url.password
  || url.pathname !== '/' || url.search || url.hash || !url.port) {
  throw new Error('Only an explicit loopback demo origin is supported.')
}
const evidence = dirname(inputPath)

export default defineConfig({
  testDir: './tests/real-demo',
  outputDir: resolve(evidence, 'playwright-artifacts'),
  fullyParallel: false,
  workers: 1,
  retries: 0,
  maxFailures: 1,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [
    ['list'],
    ['json', { outputFile: resolve(evidence, 'playwright-results.json') }],
    ['junit', { outputFile: resolve(evidence, 'playwright-results.xml') }],
  ],
  use: {
    baseURL: input.origin,
    browserName: 'chromium',
    channel: process.env.PLAYWRIGHT_BROWSER_CHANNEL || 'chrome',
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'real-demo-desktop', use: { viewport: { width: 1280, height: 900 } } },
    { name: 'real-demo-mobile', use: { viewport: { width: 390, height: 844 } } },
  ],
})
