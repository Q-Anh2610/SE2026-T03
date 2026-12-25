import { expect, test } from '@playwright/test'

test('sends a Vietnamese query through the proxy to real C5 search', async ({ page }, testInfo) => {
  const query = 'ghế gỗ hiện đại'
  await page.goto('/')
  await page.locator('#query-language').selectOption('vi')
  const input = page.locator('#asset-query')
  await input.fill(query)

  const [response] = await Promise.all([
    page.waitForResponse(candidate => candidate.url().endsWith('/api/v1/search/text') &&
      candidate.request().method() === 'POST'),
    input.press('Enter'),
  ])
  expect(response.request().postDataJSON()).toMatchObject({ query, query_language: 'vi' })
  expect(response.status()).toBe(200)
  const body = await response.json()
  expect(body).toMatchObject({
    query,
    mock: false,
    versions: {
      dataset_snapshot: 'home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73',
      index_version: 'issue218-home-interior-1000-v1-clip-v1',
    },
    query_processing: {
      mode: 'translated',
      original_query: query,
      input_language: 'vi',
      translator_revision: 'c8d2853e77f5fae31124d993e0b35176b1c8914e',
    },
  })
  expect(body.results.length).toBeGreaterThan(0)
  await expect(page.getByText(body.results[0].asset.name, { exact: true }).first()).toBeVisible()
  const requestId = response.headers()['x-request-id']
  expect(requestId).toBeTruthy()
  await testInfo.attach('search-request', { body: JSON.stringify({ requestId, status: 200 }), contentType: 'application/json' })
})
