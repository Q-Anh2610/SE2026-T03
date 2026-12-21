import type {
  AssetDetailResponse,
  AssetFilters,
  AssetListQuery,
  AssetListResponse,
  AssetMetadata,
  Pagination,
  SearchRequest,
  SearchResponse,
} from './types'

export interface FilterFormValues {
  category: string
  format: string
  license: string
  face_count_min: string
  face_count_max: string
}

export const EMPTY_FILTER_FORM: FilterFormValues = {
  category: '',
  format: '',
  license: '',
  face_count_min: '',
  face_count_max: '',
}

function parseNonNegativeInt(raw: string): number {
  const trimmed = raw.trim()
  if (!/^\d+$/.test(trimmed)) return Number.NaN
  return Number(trimmed)
}

export function buildFilterDraft(values: FilterFormValues): AssetFilters {
  const draft: Record<string, unknown> = {}
  for (const key of ['category', 'format', 'license'] as const) {
    const trimmed = values[key].trim()
    if (trimmed !== '') draft[key] = trimmed
  }
  for (const key of ['face_count_min', 'face_count_max'] as const) {
    if (values[key].trim() !== '') draft[key] = parseNonNegativeInt(values[key])
  }
  return draft as AssetFilters
}

function normalizePaginationAndFilters(input: { page?: number; limit: number; filters: AssetFilters }): {
  page: number
  limit: number
  filters: AssetFilters
} {
  if (!Number.isInteger(input.limit) || input.limit < 1 || input.limit > 50) {
    throw new Error('Số kết quả phải là số nguyên từ 1 đến 50.')
  }
  const page = input.page === undefined ? 1 : input.page
  if (!Number.isSafeInteger(page) || page < 1) throw new Error('Trang phải là số nguyên từ 1.')
  validateFilters(input.filters)
  const filters = Object.fromEntries(
    Object.entries(input.filters)
      .filter(([, value]) => value !== undefined)
      .map(([key, value]) => [key, typeof value === 'string' ? value.trim() : value]),
  ) as AssetFilters
  return { page, limit: input.limit, filters }
}

export function validateRequest(request: SearchRequest): SearchRequest {
  const query = request.query.trim()
  if (Array.from(query).length < 1 || Array.from(query).length > 500) {
    throw new Error('Nhập mô tả từ 1 đến 500 ký tự để tìm kiếm.')
  }
  const { page, limit, filters } = normalizePaginationAndFilters(request)
  return { ...request, query, page, limit, filters }
}

export function validateListQuery(query: AssetListQuery): { page: number; limit: number; filters: AssetFilters } {
  const normalized = normalizePaginationAndFilters(query)
  const filters = Object.fromEntries(
    Object.entries(normalized.filters).filter(([, value]) => value !== null),
  ) as AssetFilters
  return { ...normalized, filters }
}

export function validateAssetId(assetId: string): string {
  const normalized = assetId.trim()
  if (!normalized || normalized.includes('/') || normalized === '.' || normalized === '..') {
    throw new Error('Mã asset không hợp lệ.')
  }
  return normalized
}

export function validateFilters(filters: SearchRequest['filters']): void {
  const invalid = () => new Error('Bộ lọc không hợp lệ. Kiểm tra danh mục, định dạng, license và khoảng số mặt.')
  if (!isRecord(filters)) throw invalid()
  for (const [key, value] of Object.entries(filters)) {
    if (!['category', 'license', 'format', 'face_count_min', 'face_count_max'].includes(key)) throw invalid()
    if (value === null || value === undefined) continue
    if (['category', 'license', 'format'].includes(key)) {
      if (typeof value !== 'string' || !value.trim()) throw invalid()
    } else if (!Number.isSafeInteger(value) || (value as number) < 0) throw invalid()
  }
  if (filters.face_count_min != null && filters.face_count_max != null
    && filters.face_count_min > filters.face_count_max) throw invalid()
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === 'string'
}

export function isHttpUrl(value: unknown): value is string {
  if (typeof value !== 'string') return false
  try {
    const parsed = new URL(value)
    return ['http:', 'https:'].includes(parsed.protocol) && !parsed.username && !parsed.password
  } catch {
    return false
  }
}

export function isAsset(value: unknown): value is AssetMetadata {
  if (!isRecord(value)) return false
  return ['asset_id', 'name', 'source'].every(
    (key) => typeof value[key] === 'string',
  ) && value.asset_id !== '' && value.name !== ''
    && isNullableString(value.description) && isNullableString(value.category)
    && isStringArray(value.tags) && isStringArray(value.formats)
    && (value.face_count === null || (typeof value.face_count === 'number'
      && Number.isInteger(value.face_count) && value.face_count >= 0))
    && isNullableString(value.author) && isNullableString(value.license)
    && (value.thumbnail_url === null || isHttpUrl(value.thumbnail_url))
    && (value.source_url === null || isHttpUrl(value.source_url))
}

function isValidPagination(pagination: unknown, page: number, limit: number, itemCount: number): pagination is Pagination {
  if (!isRecord(pagination) || pagination.page !== page || pagination.limit !== limit
    || !Number.isSafeInteger(pagination.total) || (pagination.total as number) < 0) {
    return false
  }
  const total = pagination.total as number
  const pages = Math.ceil(total / limit)
  const expectedCount = Math.min(limit, Math.max(0, total - (page - 1) * limit))
  return pagination.pages === pages && pagination.has_next === (page < pages) && itemCount === expectedCount
}

/** score_type/score/contributions phải khớp nhau; RRF chỉ hợp lệ ở response live (contract A3). */
function isConsistentScore(result: Record<string, unknown>, mock: boolean): boolean {
  const { score, score_type: scoreType, contributions } = result
  if (scoreType === undefined) return contributions === undefined
  if (mock || typeof score !== 'number') return false
  if (scoreType === 'cosine') return contributions === undefined && score >= -1 && score <= 1
  if (scoreType !== 'rrf' || score <= 0 || !Array.isArray(contributions) || contributions.length === 0) return false
  let total = 0
  for (const item of contributions) {
    if (!isRecord(item) || typeof item.source !== 'string' || !item.source
      || !Number.isInteger(item.rank) || (item.rank as number) < 1
      || typeof item.contribution !== 'number' || !(item.contribution > 0)) return false
    total += item.contribution
  }
  return Math.abs(total - score) < 1e-6
}

const THRESHOLD_REASONS: Record<string, readonly string[]> = {
  accepted: ['at_or_above_threshold'],
  rejected_by_threshold: ['below_threshold'],
  empty_before_threshold: ['no_candidates'],
  not_applied: ['disabled', 'language_not_declared', 'language_outside_scope', 'filters_outside_scope', 'identity_unverified', 'identity_outside_scope'],
}

const isNonEmptyString = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const isFiniteNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)

/** A4 #221: each state has a fixed reason and null/non-null policy fields; never inferred from scores. */
function isThresholdDecision(value: unknown, resultCount: number): boolean {
  if (!isRecord(value) || typeof value.state !== 'string' || !Object.hasOwn(THRESHOLD_REASONS, value.state)
    || !THRESHOLD_REASONS[value.state]!.includes(value.reason as string)
    || !['en', 'vi', 'und'].includes(value.query_language as string)) return false
  const policy = [value.policy_version, value.signal_version, value.threshold, value.top1_score]
  if (value.state === 'not_applied') return policy.every((field) => field === null)
  if (!isNonEmptyString(value.policy_version) || !isNonEmptyString(value.signal_version) || !isFiniteNumber(value.threshold)) return false
  if (value.state === 'empty_before_threshold' ? value.top1_score !== null : !isFiniteNumber(value.top1_score)) return false
  return value.state === 'accepted' || resultCount === 0
}

export function parseResponse(value: unknown, request: SearchRequest): SearchResponse {
  const invalid = () => new Error('Dữ liệu trả về không đúng contract nháp. Hãy thử lại hoặc kiểm tra API.')
  if (!isRecord(value) || typeof value.mock !== 'boolean'
    || typeof value.query_id !== 'string' || !value.query_id
    || typeof value.search_event_id !== 'string' || !value.search_event_id
    || value.query !== request.query || !isRecord(value.versions)
    || !['model_version', 'index_version', 'config_version'].every(
      (key) => typeof value.versions === 'object' && value.versions !== null
        && typeof (value.versions as Record<string, unknown>)[key] === 'string',
    ) || !Array.isArray(value.results) || value.results.length > request.limit
    || !isValidPagination(value.pagination, request.page ?? 1, request.limit, value.results.length)) {
    throw invalid()
  }
  if (value.mock === false) {
    if (value.query_id !== value.search_event_id || value.pagination.total > 200
      || !['model_version', 'index_version', 'config_version', 'dataset_snapshot'].every((key) => {
        const version = (value.versions as Record<string, unknown>)[key]
        return typeof version === 'string' && version.trim().length > 0
          && !version.trim().toLowerCase().startsWith('mock-')
      })) {
      throw invalid()
    }
  }
  const identifiers = new Set<string>()
  for (const [position, result] of value.results.entries()) {
    if (!isRecord(result) || result.rank !== position + 1 || !isAsset(result.asset)
      || !isStringArray(result.retrieval_sources) || typeof result.explanation !== 'string'
      || (result.score !== null && (typeof result.score !== 'number' || !Number.isFinite(result.score)))
      || !isConsistentScore(result, value.mock)
      || identifiers.has(result.asset.asset_id)) {
      throw invalid()
    }
    identifiers.add(result.asset.asset_id)
  }
  if ('threshold_decision' in value && (value.mock !== false || !isThresholdDecision(value.threshold_decision, value.results.length))) {
    throw invalid()
  }
  return value as unknown as SearchResponse
}

export function parseAssetListResponse(value: unknown, query: AssetListQuery): AssetListResponse {
  const invalid = () => new Error('Dữ liệu danh sách asset không đúng contract. Hãy thử lại hoặc kiểm tra API.')
  const page = query.page ?? 1
  if (!isRecord(value) || !Array.isArray(value.items) || value.items.length > query.limit
    || (value.mock !== undefined && typeof value.mock !== 'boolean')
    || !isValidPagination(value.pagination, page, query.limit, value.items.length)) {
    throw invalid()
  }
  const identifiers = new Set<string>()
  for (const item of value.items) {
    if (!isAsset(item) || identifiers.has(item.asset_id)) throw invalid()
    identifiers.add(item.asset_id)
  }
  return value as unknown as AssetListResponse
}

export function parseAssetDetailResponse(value: unknown, expectedAssetId: string): AssetDetailResponse {
  const invalid = () => new Error('Dữ liệu chi tiết asset không đúng contract. Hãy thử lại hoặc kiểm tra API.')
  if (!isRecord(value) || !isAsset(value.asset) || value.asset.asset_id !== expectedAssetId
    || (value.mock !== undefined && typeof value.mock !== 'boolean')) {
    throw invalid()
  }
  return value as unknown as AssetDetailResponse
}
