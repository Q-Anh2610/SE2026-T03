import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AssetCard } from './AssetCard'
import { makeResponse, makeRrfResponse } from '../../test/fixtures'
import rrfBackendExample from '../../test/rrf-backend-example.json'
import rrfSmoke from '../../test/rrf-a3-smoke.json'
import type { SearchResult } from './types'

describe('asset result card', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('sends feedback with the result asset and search event IDs', async () => {
    const eventId = 'event-from-search-response'
    const result = makeResponse().results[0]!
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      void init
      return String(url).endsWith('/openapi.json')
        ? new Response(JSON.stringify({ paths: { '/api/v1/feedback': { post: { responses: { 201: { content: { 'application/json': { schema: { $ref: '#/components/schemas/FeedbackResponse' } } } } } } } } }))
        : new Response(JSON.stringify({ feedback_id: 'feedback-1', search_event_id: eventId, asset_id: result.asset.asset_id, relevance: true, created_at: '2026-11-10T00:00:00Z', mock: true, storage: 'memory' }), { status: 201 })
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<ul><AssetCard result={result} feedback={{ eventId, mock: true }} /></ul>)
    await userEvent.setup().click(screen.getByRole('button', { name: 'Phù hợp' }))
    expect(await screen.findByText('Đã gửi đánh giá minh họa (lưu tạm).')).toBeVisible()
    expect(JSON.parse(String(fetchMock.mock.calls[1]![1]!.body))).toEqual({ search_event_id: eventId, asset_id: result.asset.asset_id, relevance: true })
  })

  it('renders rank, metadata and explicit placeholders without fabricating missing data', () => {
    render(<ul><AssetCard result={makeResponse().results[0]!} /></ul>)
    expect(screen.getByRole('heading', { name: 'Ghế gỗ kiểm thử' })).toBeVisible()
    expect(screen.getByText('Hạng 1')).toBeVisible()
    expect(screen.getByText('GLB')).not.toBeVisible()
    expect(screen.getByText('Chưa có thông tin')).not.toBeVisible()
    expect(screen.getByText('Dữ liệu minh họa tự tạo')).not.toBeVisible()
    expect(screen.getByText('Chưa có ảnh xem trước')).toBeVisible()
    expect(screen.getByText('Nguồn truy xuất: test_metadata')).not.toBeVisible()
    fireEvent.click(screen.getByText('Thông số'))
    expect(screen.getByText('GLB')).toBeVisible()
    expect(screen.getByText('Chưa có thông tin')).toBeVisible()
    expect(screen.getByText('Dữ liệu minh họa tự tạo')).toBeVisible()
    expect(screen.getByText('Nguồn truy xuất: test_metadata')).toBeVisible()
    fireEvent.click(screen.getByText('Thông số'))
    expect(screen.getByText('GLB')).not.toBeVisible()
    expect(screen.getByText('Nguồn truy xuất: test_metadata')).not.toBeVisible()
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('labels the image fixture source, a blank explanation and a non-cosine score', () => {
    const result = makeResponse().results[0]!
    Object.assign(result, { score: 0.5, score_type: 'mock', explanation: '  ', retrieval_sources: ['mock_preview_fixture'] })
    render(<ul><AssetCard result={result} /></ul>)
    expect(screen.getByText('Ảnh xem trước · mock')).toBeInTheDocument()
    expect(screen.getByText('API chưa cung cấp giải thích cho kết quả này.')).toBeInTheDocument()
    expect(screen.getByText('Điểm API')).toBeVisible()
  })

  it('labels an RRF score, its sources and each source contribution without calling it cosine', () => {
    const result = makeRrfResponse().results[0]!
    render(<ul><AssetCard result={result} /></ul>)
    expect(screen.getByText('Điểm RRF')).toBeVisible()
    expect(screen.queryByText('Cosine CLIP')).not.toBeInTheDocument()
    expect(screen.getByText('Văn bản → ảnh xem trước')).toBeInTheDocument()
    expect(screen.getByText('Văn bản → metadata (E5)')).toBeInTheDocument()
    expect(screen.getByText(/CLIP.*hạng 1/)).toBeInTheDocument()
    expect(screen.getByText(/E5.*hạng 2/)).toBeInTheDocument()
  })

  it('renders the backend RRF example with both sources at rank 1', () => {
    render(<ul><AssetCard result={rrfBackendExample.results[0] as unknown as SearchResult} /></ul>)
    expect(screen.getByText('Điểm RRF')).toBeVisible()
    expect(screen.getByText(/CLIP.*hạng 1/)).toBeInTheDocument()
    expect(screen.getByText(/E5.*hạng 1/)).toBeInTheDocument()
  })

  it('renders every result of the real A3 smoke response with both source ranks', () => {
    const results = rrfSmoke.results as unknown as SearchResult[]
    render(<ul>{results.map((result) => <AssetCard key={result.asset.asset_id} result={result} />)}</ul>)
    expect(screen.getAllByText('Điểm RRF')).toHaveLength(results.length)
    expect(screen.getByText(/CLIP.*hạng 2/)).toBeInTheDocument()
    expect(screen.getByText(/E5.*hạng 3/)).toBeInTheDocument()
  })

  it('renders a provided image and an external source link with safe link attributes', () => {
    const result = makeResponse().results[0]!
    Object.assign(result.asset, {
      thumbnail_url: 'https://example.com/preview.png', source_url: 'https://example.com/asset',
      source: 'Test source', face_count: 1200, license: 'Test license',
    })
    render(<ul><AssetCard result={result} /></ul>)
    expect(screen.getByRole('img', { name: 'Ảnh xem trước Ghế gỗ kiểm thử' })).toHaveAttribute('src', result.asset.thumbnail_url)
    fireEvent.click(screen.getByText('Thông số'))
    expect(screen.getByText((1200).toLocaleString('vi-VN'))).toBeVisible()
    expect(screen.getByText('Test license')).toBeVisible()
    const source = screen.getByRole('link', { name: 'Test source' })
    expect(source).toHaveAttribute('href', result.asset.source_url)
    expect(source).toHaveAttribute('target', '_blank')
    expect(source).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.queryByText('Chưa có ảnh xem trước')).not.toBeInTheDocument()
  })

  it('replaces a broken thumbnail with the explicit placeholder', () => {
    const result = makeResponse().results[0]!
    result.asset.thumbnail_url = 'https://example.com/broken.png'
    render(<ul><AssetCard result={result} /></ul>)
    fireEvent.error(screen.getByRole('img'))
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
    expect(screen.getByText('Chưa có ảnh xem trước')).toBeVisible()
  })

  it('handles empty formats/retrieval sources and non-fixture source names', () => {
    const result = makeResponse().results[0]!
    result.asset.formats = []
    result.asset.source = 'Test source'
    result.retrieval_sources = []
    render(<ul><AssetCard result={result} /></ul>)
    expect(screen.getAllByText('Chưa có')).toHaveLength(2)
    expect(screen.getByText('Test source')).not.toBeVisible()
    fireEvent.click(screen.getByText('Thông số'))
    expect(screen.getByText('Test source')).toBeVisible()
    expect(screen.getByText('Nguồn truy xuất: Chưa có')).toBeVisible()
  })

  it('keeps explanation and metadata disclosures keyboard accessible', async () => {
    const user = userEvent.setup()
    const result = makeResponse().results[0]!
    render(<ul><AssetCard result={result} /></ul>)
    const summary = screen.getByText('Thông số')
    const explanationSummary = screen.getByText('Vì sao có kết quả?').closest('summary')!
    const details = summary.closest('details')!
    expect(details).not.toHaveAttribute('open')
    expect(screen.getByText(result.asset.description!)).not.toBeVisible()
    await user.tab()
    expect(explanationSummary).toHaveFocus()
    await user.tab()
    expect(summary).toHaveFocus()
    await user.click(summary)
    expect(details).toHaveAttribute('open')
    expect(screen.getByText(result.asset.description!)).toBeVisible()
    expect(screen.getByText(result.explanation)).not.toBeVisible()
    await user.click(explanationSummary)
    expect(screen.getByText(result.explanation)).toBeVisible()
    await user.click(explanationSummary)
    expect(screen.getByText(result.explanation)).not.toBeVisible()
    await user.click(summary)
    expect(details).not.toHaveAttribute('open')
    expect(screen.getByText(result.asset.description!)).not.toBeVisible()
    expect(screen.getByRole('heading', { name: result.asset.name })).toBeVisible()
    expect(screen.getByRole('listitem')).toHaveClass('asset-card')
  })

  it('keeps missing descriptions and categories explicit', () => {
    const result = makeResponse().results[0]!
    result.asset.category = null
    result.asset.description = null
    render(<ul><AssetCard result={result} /></ul>)
    const placeholders = screen.getAllByText('Chưa có thông tin')
    expect(placeholders).toHaveLength(3)
    expect(placeholders[0]).toBeVisible()
    expect(placeholders[1]).not.toBeVisible()
    fireEvent.click(screen.getByText('Thông số'))
    for (const placeholder of placeholders) expect(placeholder).toBeVisible()
  })

  it('renders a catalog asset without rank/retrieval fields and triggers onOpenDetail', async () => {
    const user = userEvent.setup()
    const onOpenDetail = vi.fn()
    const asset = makeResponse().results[0]!.asset
    render(<ul><AssetCard asset={asset} onOpenDetail={onOpenDetail} /></ul>)
    expect(screen.queryByText(/Hạng/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Nguồn truy xuất/)).not.toBeInTheDocument()
    const openBtn = screen.getByRole('button', { name: `Xem chi tiết ${asset.name}` })
    await user.click(openBtn)
    expect(onOpenDetail).toHaveBeenCalledWith(asset.asset_id)
  })
})
