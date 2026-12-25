import { expect, test as base, type Locator, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { basename, dirname, resolve, sep } from 'node:path'
import type { LiveSearchResponse, AssetMetadata } from '../../src/features/search/types'

interface Suite {
  schema_version: string
  origin: string
  asset_count: number
  candidate_limit: number
  reference_file: string
  reference_sha256: string
  query_image: string
  query_mime: string
  query_sha256: string
  preview_sha256: Record<string, string>
  text_versions: LiveSearchResponse['versions']
  image_versions: LiveSearchResponse['versions']
}
interface Reference { asset_id: string; name: string | null; [key: string]: unknown }

const inputPath = resolve(process.env.E2E_REAL_DEMO_INPUT!)
const input: Suite = JSON.parse(readFileSync(inputPath, 'utf8'))
function inputMember(name: string) {
  const path = resolve(dirname(inputPath), name)
  if (!path.startsWith(dirname(inputPath) + sep)) throw new Error('E2E member escaped input directory.')
  return path
}
const referenceRaw = readFileSync(inputMember(input.reference_file))
const hash = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex')
if (input.schema_version !== 'issue251-real-ui-v1' || input.asset_count !== 1000 || input.candidate_limit !== 200
  || input.reference_sha256 !== '7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73'
  || hash(referenceRaw) !== input.reference_sha256) throw new Error('Reference pin/count mismatch.')
const rows: Reference[] = JSON.parse(referenceRaw.toString('utf8'))
const reference = new Map(rows.map(row => [row.asset_id, row]))
if (rows.length !== 1000 || reference.size !== 1000) throw new Error('Reference IDs are not unique/complete.')
const queryBytes = readFileSync(inputMember(input.query_image))
if (hash(queryBytes) !== input.query_sha256) throw new Error('Query image hash mismatch.')

function expectedAsset(row: Reference) {
  return {
    ...Object.fromEntries(['asset_id', 'description', 'category', 'tags', 'formats', 'face_count',
      'source', 'author', 'license', 'source_url'].map(key => [key, row[key]])),
    name: row.name && row.name.trim() ? row.name : row.asset_id,
    thumbnail_url: input.origin + '/__demo/previews/' + encodeURIComponent(row.asset_id),
  }
}

const test = base.extend<{ evidence: void }>({
  evidence: [async ({ page }, use, testInfo) => {
    const observations: unknown[] = []
    const pending: Promise<void>[] = []
    const pageErrors: string[] = []
    const external: string[] = []
    page.on('pageerror', error => pageErrors.push(error.message))
    page.on('request', request => {
      const url = new URL(request.url())
      if (['http:', 'https:'].includes(url.protocol) && url.origin !== input.origin) external.push(request.url())
    })
    page.on('response', response => {
      const url = new URL(response.url())
      if (url.origin !== input.origin || !url.pathname.startsWith('/api/v1/')) return
      pending.push((async () => {
        observations.push({ path: url.pathname, status: response.status(), method: response.request().method(),
          body: await response.json().catch(() => null) })
      })())
    })
    await use()
    await Promise.all(pending)
    await testInfo.attach('real-demo-http', { body: JSON.stringify(observations), contentType: 'application/json' })
    expect(pageErrors, 'Browser page exceptions').toEqual([])
    expect(external, 'Page requests must use the local demo').toEqual([])
  }, { auto: true }],
})

function cards(page: Page, kind: 'text' | 'image') {
  return page.getByRole('list', { name: kind === 'text' ? 'Kết quả asset' : 'Kết quả ảnh', exact: true }).getByRole('listitem')
}

async function assertAssets(page: Page, list: Locator, assets: AssetMetadata[]) {
  await expect(list).toHaveCount(assets.length)
  for (const [index, asset] of assets.entries()) {
    const row = reference.get(asset.asset_id)
    expect(row).toBeDefined()
    expect(asset).toEqual(expectedAsset(row!))
    await expect(list.nth(index).getByRole('button', { name: 'Xem chi tiết ' + asset.name, exact: true })).toBeVisible()
    const image = list.nth(index).getByRole('img', { name: 'Ảnh xem trước ' + asset.name, exact: true })
    await image.scrollIntoViewIfNeeded()
    await expect(image).toHaveAttribute('src', asset.thumbnail_url!)
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).complete
      && (element as HTMLImageElement).naturalWidth > 0)).toBe(true)
    const response = await page.request.get(asset.thumbnail_url!)
    expect(response.status()).toBe(200)
    expect(hash(await response.body())).toBe(input.preview_sha256[asset.asset_id])
  }
}

async function search(page: Page, kind: 'text' | 'image', action: () => Promise<unknown>) {
  const pending = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/search/' + kind
    && response.request().method() === 'POST')
  await action()
  const response = await pending
  expect(response.status()).toBe(200)
  const body: LiveSearchResponse = await response.json()
  expect(body.mock).toBe(false)
  expect(body.query_id).toBe(body.search_event_id)
  expect(body.versions).toEqual(kind === 'text' ? input.text_versions : input.image_versions)
  expect(body.pagination.total).toBe(200)
  expect(new Set(body.results.map(row => row.asset.asset_id)).size).toBe(body.results.length)
  expect(body.results.map(row => row.rank)).toEqual(body.results.map((_, index) => index + 1))
  for (const result of body.results) {
    expect(result.score_type).toBe('cosine')
    expect(Number.isFinite(result.score)).toBe(true)
    expect(result.score).toBeGreaterThanOrEqual(-1)
    expect(result.score).toBeLessThanOrEqual(1)
    expect(result.retrieval_sources).toEqual([kind === 'text' ? 'clip_text_to_preview' : 'clip_image_to_preview'])
  }
  await assertAssets(page, cards(page, kind), body.results.map(result => result.asset))
  return body
}

async function detailAndBack(page: Page, kind: 'text' | 'image', body: LiveSearchResponse) {
  const asset = body.results[0].asset
  const pending = page.waitForResponse(response =>
    new URL(response.url()).pathname === '/api/v1/assets/' + encodeURIComponent(asset.asset_id))
  await cards(page, kind).first().getByRole('button', { name: 'Xem chi tiết ' + asset.name, exact: true }).click()
  const response = await pending
  expect(response.status()).toBe(200)
  expect(await response.json()).toMatchObject({ mock: false, asset })
  await expect(page.getByRole('region', { name: 'Chi tiết asset' })).toBeVisible()
  await page.getByRole('button', { name: 'Quay lại danh sách', exact: true }).click()
  await expect(cards(page, kind)).toHaveCount(body.results.length)
}

test('real text search, local previews, detail and page two', async ({ page }, testInfo) => {
  await page.goto('/')
  await page.getByLabel('Bạn đang tìm asset nào?').fill('wooden chair')
  const first = await search(page, 'text', () => page.getByRole('button', { name: 'Tìm kiếm', exact: true }).click())
  expect(first.query).toBe('wooden chair')
  await detailAndBack(page, 'text', first)
  const second = await search(page, 'text', () => page.getByRole('button', { name: 'Trang sau', exact: true }).click())
  expect(second.pagination.page).toBe(2)
  expect(second.search_event_id).not.toBe(first.search_event_id)
  expect(second.results.every(row => !first.results.some(old => old.asset.asset_id === row.asset.asset_id))).toBe(true)
  await page.screenshot({ path: testInfo.outputPath('text-real.png'), fullPage: true, animations: 'disabled' })
})

test('real image upload, local previews, detail and page two', async ({ page }, testInfo) => {
  await page.goto('/#image-search')
  await page.getByLabel(/Chọn hoặc thay ảnh/).setInputFiles({
    name: basename(input.query_image), mimeType: input.query_mime, buffer: queryBytes,
  })
  const first = await search(page, 'image', () => page.getByRole('button', { name: 'Tìm bằng ảnh', exact: true }).click())
  expect(first.query).toBe('sha256:' + input.query_sha256)
  await detailAndBack(page, 'image', first)
  const second = await search(page, 'image', () => page.getByRole('button', { name: 'Trang sau', exact: true }).click())
  expect(second.pagination.page).toBe(2)
  expect(second.search_event_id).not.toBe(first.search_event_id)
  expect(second.results.every(row => !first.results.some(old => old.asset.asset_id === row.asset.asset_id))).toBe(true)
  await page.screenshot({ path: testInfo.outputPath('image-real.png'), fullPage: true, animations: 'disabled' })
})

test('real catalog reports 1000 assets with local previews', async ({ page }, testInfo) => {
  await page.goto('/')
  const pending = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/assets'
    && response.request().method() === 'GET')
  await page.getByRole('button', { name: 'Danh sách asset', exact: true }).click()
  const response = await pending
  expect(response.status()).toBe(200)
  const body: { mock: boolean; pagination: { total: number }; items: AssetMetadata[] } = await response.json()
  expect(body.mock).toBe(false)
  expect(body.pagination.total).toBe(1000)
  expect(body.items.length).toBeGreaterThan(0)
  await assertAssets(page, cards(page, 'text'), body.items)
  await page.screenshot({ path: testInfo.outputPath('catalog-real.png'), fullPage: true, animations: 'disabled' })
})
