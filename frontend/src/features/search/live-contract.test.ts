import { describe, expect, it } from 'vitest'
import { parseResponse } from './contract'
import { makeLiveResponse, makeRequest, makeResponse, makeRrfResponse, makeThresholdResponse } from '../../test/fixtures'
import rrfBackendExample from '../../test/rrf-backend-example.json'
import rrfSmoke from '../../test/rrf-a3-smoke.json'
import thresholdSmoke from '../../test/threshold-a4-smoke.json'
import type { LiveSearchResponse, SearchResponse } from './types'

describe('live text search W3 response invariants (#63)', () => {
  it('preserves mock:false, dataset snapshot and IDs from the API', () => {
    const response = makeLiveResponse()
    expect(parseResponse(response, makeRequest())).toBe(response)
    expect(response.mock).toBe(false)
    expect(response.query_id).toBe(response.search_event_id)
  })

  it.each([-1, 0, 1])('accepts an explicit cosine score of %s', (score) => {
    const response = makeLiveResponse()
    Object.assign(response.results[0], { score_type: 'cosine', score })
    expect(parseResponse(response, makeRequest()).results[0]).toMatchObject({ score_type: 'cosine', score })
  })

  it.each([
    ['cosine', null], ['cosine', -1.01], ['cosine', 1.01], ['rrf', 0.25], [null, 0.25], ['mock', 0.25],
  ])('rejects inconsistent score metadata %s, %s', (scoreType, score) => {
    const response = makeLiveResponse()
    Object.assign(response.results[0], { score_type: scoreType, score })
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it('accepts the real A3 HTTP response recorded in the #215 smoke evidence', () => {
    const response = parseResponse(rrfSmoke, makeRequest(rrfSmoke.query, rrfSmoke.pagination.limit))
    expect(response.results.map((result) => result.score_type)).toEqual(['rrf', 'rrf', 'rrf'])
  })

  it('accepts RRF results with per-source contributions that sum to the score', () => {
    const response = makeRrfResponse()
    expect(parseResponse(response, makeRequest()).results[0]).toMatchObject({ score_type: 'rrf' })
  })

  it.each([
    ['no contributions', (r: Record<string, unknown>) => { delete r.contributions }],
    ['empty contributions', (r: Record<string, unknown>) => { r.contributions = [] }],
    ['a non-positive score', (r: Record<string, unknown>) => { r.score = 0 }],
    ['a null score', (r: Record<string, unknown>) => { r.score = null }],
    ['a score that is not the contribution sum', (r: Record<string, unknown>) => { r.score = 0.5 }],
    ['a malformed contribution', (r: Record<string, unknown>) => { r.contributions = [{ source: 'clip_text_to_preview', rank: 0, contribution: 0.05 }] }],
  ])('rejects an RRF result with %s', (_name, mutate) => {
    const response = makeRrfResponse()
    mutate(response.results[0] as unknown as Record<string, unknown>)
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it('rejects contributions on a result that is not RRF', () => {
    const response = makeLiveResponse()
    Object.assign(response.results[0]!, { score_type: 'cosine', score: 0.2, contributions: [{ source: 'clip_text_to_preview', rank: 1, contribution: 0.2 }] })
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it('rejects an RRF score in a mock payload', () => {
    const response = makeResponse()
    const rrf = makeRrfResponse().results[0]!
    Object.assign(response.results[0]!, { score_type: rrf.score_type, score: rrf.score, contributions: rrf.contributions })
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it('rejects a cosine score in a mock payload', () => {
    const response = makeResponse()
    Object.assign(response.results[0], { score_type: 'cosine', score: 0.25 })
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it.each([undefined, null, 'false', 0])('rejects a missing or non-boolean mock flag %s', (mock) => {
    expect(() => parseResponse({ ...makeLiveResponse(), mock }, makeRequest())).toThrow('không đúng contract')
  })

  it.each(['model_version', 'index_version', 'config_version', 'dataset_snapshot'])('requires real, nonempty %s', (key) => {
    for (const value of [undefined, null, 1, '', '   ', 'mock-v1', ' MOCK-v1 ']) {
      const response = makeLiveResponse()
      Reflect.set(response.versions, key, value)
      expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
    }
  })

  it('rejects mismatched event IDs', () => {
    const response = { ...makeLiveResponse(), query_id: 'different-query-id' }
    expect(() => parseResponse(response, makeRequest())).toThrow('không đúng contract')
  })

  it.each([0, 200])('accepts a bounded candidate total %s and an out-of-range empty page', (total) => {
    const response = makeLiveResponse()
    response.results = []
    response.pagination = { page: 101, limit: 2, total, pages: Math.ceil(total / 2), has_next: false }
    expect(parseResponse(response, { ...makeRequest(undefined, 2), page: 101 })).toBe(response)
  })

  it('rejects total above 200 even when pagination and result count are consistent', () => {
    const response = makeLiveResponse()
    response.results = []
    response.pagination = { page: 102, limit: 2, total: 201, pages: 101, has_next: false }
    expect(() => parseResponse(response, { ...makeRequest(undefined, 2), page: 102 })).toThrow('không đúng contract')
  })

  it('keeps page-relative ranks at one on later live pages', () => {
    const response = makeLiveResponse()
    response.pagination = { page: 2, limit: 2, total: 3, pages: 2, has_next: false }
    const request = { ...makeRequest(undefined, 2), page: 2 }
    expect(parseResponse(response, request).results[0].rank).toBe(1)
    response.results[0].rank = 3
    expect(() => parseResponse(response, request)).toThrow('không đúng contract')
  })

  it('keeps explicitly marked legacy mock responses separate without fabricating snapshot or equal IDs', () => {
    const response = makeResponse()
    expect(parseResponse(response, makeRequest())).toBe(response)
    expect(response.mock).toBe(true)
    expect(response.versions).not.toHaveProperty('dataset_snapshot')
    expect(response.query_id).not.toBe(response.search_event_id)
  })
})

describe('RRF payload exported from the A3 backend example (#220)', () => {
  it('parses the real response shape without changing result order or score', () => {
    const response = rrfBackendExample as unknown as SearchResponse
    const parsed = parseResponse(response, makeRequest('wooden chair'))
    const [first] = parsed.results
    expect(parsed.mock).toBe(false)
    expect(first).toMatchObject({ score_type: 'rrf', rank: 1, retrieval_sources: ['clip_text_to_preview', 'e5_text_to_metadata'] })
    expect(first?.contributions?.map((c) => c.source)).toEqual(['clip_text_to_preview', 'e5_text_to_metadata'])
    expect(first?.score).toBeCloseTo(2 / 21)
  })
})

describe('CLIP threshold decision (A4 #221, D3 #232)', () => {
  it.each(['accepted', 'rejected_by_threshold', 'empty_before_threshold', 'not_applied'] as const)(
    'accepts a %s decision', (state) => {
      const response = makeThresholdResponse(state)
      expect((parseResponse(response, makeRequest()) as LiveSearchResponse).threshold_decision?.state).toBe(state)
    })

  it('still accepts a live response without a decision', () => {
    expect(parseResponse(makeLiveResponse(), makeRequest())).toHaveProperty('mock', false)
  })

  it.each<[string, (response: ReturnType<typeof makeThresholdResponse>) => void]>([
    ['an unknown state', (r) => { Object.assign(r.threshold_decision!, { state: 'maybe' }) }],
    ['a reason that belongs to another state', (r) => { r.threshold_decision!.reason = 'disabled' }],
    ['results on a rejected decision', (r) => { r.results = makeLiveResponse().results }],
    ['a non-object decision', (r) => { Object.assign(r, { threshold_decision: 'rejected' }) }],
    ['an unknown query language', (r) => { Object.assign(r.threshold_decision!, { query_language: 'fr' }) }],
    ['policy fields on a not_applied decision', (r) => { r.threshold_decision = { ...makeThresholdResponse('accepted').threshold_decision!, state: 'not_applied', reason: 'disabled' } }],
  ])('rejects %s', (_name, mutate) => {
    const state = _name.includes('rejected') && _name.startsWith('results') ? 'rejected_by_threshold'
      : _name.includes('not_applied') ? 'not_applied' : 'accepted'
    const response = makeThresholdResponse(state)
    mutate(response)
    expect(() => parseResponse(response, makeRequest())).toThrow()
  })

  it('rejects a decision on a mock response', () => {
    const response = { ...makeResponse(), threshold_decision: makeThresholdResponse().threshold_decision }
    expect(() => parseResponse(response, makeRequest())).toThrow()
  })
})

describe('raw A4 responses from the #221 HTTP smoke', () => {
  it('parses the accepted response', () => {
    const parsed = parseResponse(thresholdSmoke.accepted_example, { query: 'wooden chair', filters: {}, limit: 1, page: 1 })
    expect((parsed as LiveSearchResponse).threshold_decision).toMatchObject({ state: 'accepted', threshold: 0.26 })
  })

  it('parses the rejected response with no results', () => {
    const parsed = parseResponse(thresholdSmoke.rejected_example, makeRequest('quantum particle collision detector'))
    expect(parsed.results).toEqual([])
    expect((parsed as LiveSearchResponse).threshold_decision).toMatchObject({ state: 'rejected_by_threshold', reason: 'below_threshold' })
  })
})
