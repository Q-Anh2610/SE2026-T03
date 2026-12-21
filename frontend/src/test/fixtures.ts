import type { LiveSearchResponse, MockSearchResponse, SearchRequest, ThresholdState } from '../features/search/types'

export function makeRequest(query = 'ghế gỗ', limit = 12): SearchRequest {
  return { query, filters: {}, limit, page: 1 }
}

export function makeResponse(query = 'ghế gỗ'): MockSearchResponse {
  return {
    mock: true,
    pagination: { page: 1, limit: 12, total: 1, pages: 1, has_next: false },
    query_id: 'test-query-01',
    search_event_id: 'test-event-01',
    query,
    results: [{
      rank: 1,
      asset: {
        asset_id: 'test-chair-01',
        name: 'Ghế gỗ kiểm thử',
        description: 'Metadata tự tạo dành riêng cho kiểm thử.',
        category: 'Nội thất',
        tags: ['ghế', 'gỗ'],
        formats: ['glb'],
        face_count: null,
        thumbnail_url: null,
        source: 'fixture',
        source_url: null,
        author: null,
        license: null,
      },
      retrieval_sources: ['test_metadata'],
      explanation: 'Giải thích minh họa cho kiểm thử.',
      score: null,
    }],
    versions: { model_version: 'test-model', index_version: 'test-index', config_version: 'test-config' },
  }
}

/** Simulates the live response shape; still test data, never evidence of real retrieval. */
export function makeLiveResponse(query = 'ghế gỗ'): LiveSearchResponse {
  const response = makeResponse(query)
  return {
    ...response,
    mock: false,
    query_id: '00000000-0000-4000-8000-000000000054',
    search_event_id: '00000000-0000-4000-8000-000000000054',
    results: response.results.map((result) => ({
      ...result, score: 0.25, retrieval_sources: ['clip_text_to_preview'],
    })),
    versions: { ...response.versions, dataset_snapshot: 'test-dataset-snapshot' },
  }
}

/** RRF payload in the A3 shape (#215); test data, never evidence of real retrieval. */
export function makeRrfResponse(query = 'ghế gỗ'): LiveSearchResponse {
  const live = makeLiveResponse(query)
  return {
    ...live,
    results: live.results.map((result, index) => {
      const contributions = [
        { source: 'clip_text_to_preview', rank: index + 1, contribution: 1 / (20 + index + 1) },
        { source: 'e5_text_to_metadata', rank: index + 2, contribution: 1 / (20 + index + 2) },
      ]
      return {
        ...result, score_type: 'rrf' as const, contributions,
        score: contributions[0]!.contribution + contributions[1]!.contribution,
        retrieval_sources: contributions.map((item) => item.source),
        explanation: 'Hợp nhất thứ hạng CLIP và E5 bằng RRF; điểm không phải cosine hay phần trăm.',
      }
    }),
  }
}

export function deferred<Value>() {
  let resolve!: (value: Value) => void
  let reject!: (reason: unknown) => void
  const promise = new Promise<Value>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
}

/** Threshold decision in the A4 shape (#221); test data, never evidence of real retrieval. */
export function makeThresholdResponse(state: ThresholdState = 'accepted'): LiveSearchResponse {
  const live = makeLiveResponse()
  const noResults = state === 'rejected_by_threshold' || state === 'empty_before_threshold'
  const applied = state !== 'not_applied'
  const reasons: Record<ThresholdState, string> = {
    accepted: 'at_or_above_threshold', rejected_by_threshold: 'below_threshold',
    empty_before_threshold: 'no_candidates', not_applied: 'language_not_declared',
  }
  return {
    ...live,
    results: noResults ? [] : live.results,
    pagination: noResults
      ? { page: 1, limit: 12, total: 0, pages: 0, has_next: false }
      : live.pagination,
    threshold_decision: {
      state, reason: reasons[state], query_language: state === 'not_applied' ? 'und' : 'en',
      policy_version: applied ? 'issue209-c4-threshold-validation-v1' : null,
      signal_version: applied ? 'query-top1-full-precision-ge-v1' : null,
      threshold: applied ? 0.26 : null,
      top1_score: state === 'rejected_by_threshold' ? 0.2588 : state === 'accepted' ? 0.31 : null,
    },
  }
}
